"""
TrialIQ FastAPI Application
Main API server with authentication and prediction endpoints
"""
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from typing import Optional, List
import os
from dotenv import load_dotenv
import logging

from app.auth import (
    create_user, authenticate_user, create_access_token,
    verify_token, get_user_by_id
)
from database.connection import db

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="TrialIQ API",
    description="AI-powered clinical trial success prediction platform",
    version="1.0.0"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv('CORS_ORIGINS', 'http://localhost:3000').split(','),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Security
security = HTTPBearer()


# Pydantic models
class UserRegister(BaseModel):
    email: str = Field(..., example="user@example.com")
    password: str = Field(..., min_length=8, example="securepassword123")
    company_name: Optional[str] = Field(None, example="Pharma Corp")


class UserLogin(BaseModel):
    email: str = Field(..., example="user@example.com")
    password: str = Field(..., example="securepassword123")


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict


class TrialPredictionRequest(BaseModel):
    molecule_smiles: Optional[str] = Field(None, example="CN(C)C(=N)NC(=N)N")
    indication: str = Field(..., example="Type 2 Diabetes")
    phase: int = Field(..., ge=1, le=3, example=2)
    enrollment: int = Field(..., gt=0, example=240)
    primary_outcome: str = Field(..., example="HbA1c reduction ≥0.5%")
    duration_months: Optional[int] = Field(None, example=6)


class SimilarTrial(BaseModel):
    nct_id: str
    title: str
    phase: str
    success: bool
    molecule_similarity: Optional[float] = None


class RiskFactor(BaseModel):
    type: str
    severity: str
    description: str


class Recommendation(BaseModel):
    action: str
    description: str
    impact: str


class TrialPredictionResponse(BaseModel):
    model_config = {"protected_namespaces": ()}  # Allow model_ prefix
    
    success_probability: float
    confidence_interval: List[float]
    similar_trials: List[SimilarTrial]
    risk_factors: List[RiskFactor]
    recommendations: List[Recommendation]
    model_version: str


# Dependency: Get current user from token
async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """
    Verify JWT token and return current user
    
    Args:
        credentials: HTTP Bearer token
    
    Returns:
        User data dict
    
    Raises:
        HTTPException: If token is invalid
    """
    token = credentials.credentials
    payload = verify_token(token)
    
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    user_id = payload.get('user_id')
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload"
        )
    
    user = get_user_by_id(user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )
    
    return user


# Routes

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Welcome to TrialIQ API",
        "version": "1.0.0",
        "docs": "/docs"
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}


@app.post("/auth/register", response_model=TokenResponse)
async def register(user_data: UserRegister):
    """
    Register a new user account
    
    Args:
        user_data: User registration data
    
    Returns:
        Access token and user data
    """
    # Check if user already exists
    with db.get_cursor() as cursor:
        cursor.execute("SELECT id FROM users WHERE email = %s", (user_data.email,))
        if cursor.fetchone():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User with this email already exists"
            )
    
    # Create user
    user_id = create_user(
        email=user_data.email,
        password=user_data.password,
        company_name=user_data.company_name
    )
    
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create user"
        )
    
    # Get user data
    user = get_user_by_id(user_id)
    
    # Create token
    token = create_access_token({
        "user_id": user['id'],
        "email": user['email']
    })
    
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user['id'],
            "email": user['email'],
            "company_name": user['company_name']
        }
    }


@app.post("/auth/login", response_model=TokenResponse)
async def login(credentials: UserLogin):
    """
    Login with email and password
    
    Args:
        credentials: User login credentials
    
    Returns:
        Access token and user data
    """
    user = authenticate_user(credentials.email, credentials.password)
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
    
    # Create token
    token = create_access_token({
        "user_id": user['id'],
        "email": user['email']
    })
    
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": user
    }


@app.post("/predict", response_model=TrialPredictionResponse)
async def predict_trial_success(
    request: TrialPredictionRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Predict clinical trial success probability
    
    Args:
        request: Trial parameters
        current_user: Authenticated user (from token)
    
    Returns:
        Prediction results with probability, similar trials, risks, and recommendations
    """
    from api.predictor_api import TrialIQPredictor
    import json
    
    logger.info(f"Prediction requested by user {current_user['email']}")
    
    # Convert request to dict
    trial_params = {
        'molecule_smiles': request.molecule_smiles,
        'indication': request.indication,
        'phase': request.phase,
        'enrollment': request.enrollment,
        'primary_outcome': request.primary_outcome,
        'duration_months': request.duration_months
    }
    
    try:
        # Make prediction
        predictor = TrialIQPredictor()
        result = predictor.predict(trial_params)
        
        # Log prediction to database
        with db.get_cursor() as cursor:
            cursor.execute("""
                INSERT INTO predictions (
                    user_id, input_data, predicted_probability,
                    confidence_interval, similar_trials, risk_factors,
                    recommendations, model_version
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                current_user['id'],
                json.dumps(trial_params),
                result['success_probability'],
                result['confidence_interval'],
                json.dumps(result['similar_trials']),
                json.dumps(result['risk_factors']),
                json.dumps(result['recommendations']),
                result['model_version']
            ))
        
        return result
        
    except Exception as e:
        logger.error(f"Prediction error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Prediction failed: {str(e)}"
        )


@app.get("/me")
async def get_current_user_info(current_user: dict = Depends(get_current_user)):
    """
    Get current user information
    
    Args:
        current_user: Authenticated user (from token)
    
    Returns:
        User data
    """
    return current_user


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
