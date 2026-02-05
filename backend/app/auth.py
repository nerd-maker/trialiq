"""
Authentication utilities for TrialIQ API
JWT-based authentication with bcrypt password hashing
"""
import os
from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from dotenv import load_dotenv
import logging

from database import db

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
SECRET_KEY = os.getenv('JWT_SECRET_KEY', 'your-secret-key-minimum-32-characters-long')
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_HOURS = 24

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """
    Hash a password using bcrypt
    
    Args:
        password: Plain text password
    
    Returns:
        Hashed password
    """
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify a password against its hash
    
    Args:
        plain_password: Plain text password
        hashed_password: Hashed password from database
    
    Returns:
        True if password matches, False otherwise
    """
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """
    Create JWT access token
    
    Args:
        data: Data to encode in token (e.g., {"user_id": 1, "email": "user@example.com"})
        expires_delta: Token expiration time (default: 24 hours)
    
    Returns:
        JWT token string
    """
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(hours=ACCESS_TOKEN_EXPIRE_HOURS)
    
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    
    return encoded_jwt


def verify_token(token: str) -> Optional[dict]:
    """
    Verify and decode JWT token
    
    Args:
        token: JWT token string
    
    Returns:
        Decoded token data or None if invalid
    """
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError as e:
        logger.error(f"Token verification failed: {e}")
        return None


def create_user(email: str, password: str, company_name: Optional[str] = None) -> Optional[int]:
    """
    Create a new user account
    
    Args:
        email: User email
        password: Plain text password
        company_name: Optional company name
    
    Returns:
        User ID if successful, None otherwise
    """
    try:
        hashed_password = hash_password(password)
        
        with db.get_cursor() as cursor:
            cursor.execute("""
                INSERT INTO users (email, hashed_password, company_name)
                VALUES (%s, %s, %s)
                RETURNING id
            """, (email, hashed_password, company_name))
            
            result = cursor.fetchone()
            user_id = result['id']
            
            logger.info(f"Created user: {email} (ID: {user_id})")
            return user_id
    
    except Exception as e:
        logger.error(f"Error creating user: {e}")
        return None


def authenticate_user(email: str, password: str) -> Optional[dict]:
    """
    Authenticate user with email and password
    
    Args:
        email: User email
        password: Plain text password
    
    Returns:
        User data dict if authenticated, None otherwise
    """
    try:
        with db.get_cursor() as cursor:
            cursor.execute("""
                SELECT id, email, hashed_password, company_name, subscription_tier
                FROM users
                WHERE email = %s
            """, (email,))
            
            user = cursor.fetchone()
            
            if not user:
                logger.warning(f"User not found: {email}")
                return None
            
            if not verify_password(password, user['hashed_password']):
                logger.warning(f"Invalid password for user: {email}")
                return None
            
            # Return user data (without password)
            return {
                'id': user['id'],
                'email': user['email'],
                'company_name': user['company_name'],
                'subscription_tier': user['subscription_tier']
            }
    
    except Exception as e:
        logger.error(f"Error authenticating user: {e}")
        return None


def get_user_by_id(user_id: int) -> Optional[dict]:
    """
    Get user data by ID
    
    Args:
        user_id: User ID
    
    Returns:
        User data dict or None if not found
    """
    try:
        with db.get_cursor() as cursor:
            cursor.execute("""
                SELECT id, email, company_name, subscription_tier, created_at
                FROM users
                WHERE id = %s
            """, (user_id,))
            
            user = cursor.fetchone()
            return user
    
    except Exception as e:
        logger.error(f"Error fetching user: {e}")
        return None


if __name__ == "__main__":
    # Test authentication
    
    # Create test user
    user_id = create_user("test@trialiq.com", "testpassword123", "TrialIQ Inc")
    
    if user_id:
        # Authenticate
        user = authenticate_user("test@trialiq.com", "testpassword123")
        
        if user:
            print(f"✓ Authentication successful: {user}")
            
            # Create token
            token = create_access_token({"user_id": user['id'], "email": user['email']})
            print(f"✓ Token created: {token[:50]}...")
            
            # Verify token
            payload = verify_token(token)
            print(f"✓ Token verified: {payload}")
        else:
            print("✗ Authentication failed")
