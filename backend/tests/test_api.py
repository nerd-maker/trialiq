"""
Unit tests for TrialIQ API
"""
import pytest
from fastapi.testclient import TestClient
import json

from app.main import app

client = TestClient(app)


class TestHealthEndpoint:
    """Test health check endpoint"""
    
    def test_health_check(self):
        """Test /health endpoint"""
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "healthy"}


class TestAuthEndpoints:
    """Test authentication endpoints"""
    
    def test_register_user(self):
        """Test user registration"""
        response = client.post(
            "/auth/register",
            json={
                "email": f"test_{pytest.test_id}@example.com",
                "password": "testpassword123",
                "company_name": "Test Company"
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert "user" in data
    
    def test_login_user(self):
        """Test user login"""
        # First register
        email = f"test_login_{pytest.test_id}@example.com"
        password = "testpassword123"
        
        client.post(
            "/auth/register",
            json={
                "email": email,
                "password": password,
                "company_name": "Test Company"
            }
        )
        
        # Then login
        response = client.post(
            "/auth/login",
            json={
                "email": email,
                "password": password
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
    
    def test_login_invalid_credentials(self):
        """Test login with invalid credentials"""
        response = client.post(
            "/auth/login",
            json={
                "email": "nonexistent@example.com",
                "password": "wrongpassword"
            }
        )
        
        assert response.status_code == 401


class TestPredictionEndpoint:
    """Test prediction endpoint"""
    
    @pytest.fixture
    def auth_token(self):
        """Get authentication token"""
        response = client.post(
            "/auth/register",
            json={
                "email": f"test_predict_{pytest.test_id}@example.com",
                "password": "testpassword123",
                "company_name": "Test Company"
            }
        )
        return response.json()["access_token"]
    
    def test_predict_success(self, auth_token):
        """Test successful prediction"""
        response = client.post(
            "/predict",
            json={
                "indication": "Type 2 Diabetes",
                "phase": 2,
                "enrollment": 240,
                "primary_outcome": "HbA1c reduction ≥0.5%",
                "duration_months": 6
            },
            headers={"Authorization": f"Bearer {auth_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        # Check response structure
        assert "success_probability" in data
        assert "confidence_interval" in data
        assert "similar_trials" in data
        assert "risk_factors" in data
        assert "recommendations" in data
        assert "model_version" in data
        
        # Check data types
        assert isinstance(data["success_probability"], float)
        assert 0 <= data["success_probability"] <= 1
        assert isinstance(data["confidence_interval"], list)
        assert len(data["confidence_interval"]) == 2
    
    def test_predict_without_auth(self):
        """Test prediction without authentication"""
        response = client.post(
            "/predict",
            json={
                "indication": "Type 2 Diabetes",
                "phase": 2,
                "enrollment": 240,
                "primary_outcome": "HbA1c reduction"
            }
        )
        
        assert response.status_code == 403  # Forbidden
    
    def test_predict_invalid_input(self, auth_token):
        """Test prediction with invalid input"""
        response = client.post(
            "/predict",
            json={
                "indication": "Type 2 Diabetes",
                "phase": 5,  # Invalid phase
                "enrollment": -100,  # Invalid enrollment
                "primary_outcome": "HbA1c reduction"
            },
            headers={"Authorization": f"Bearer {auth_token}"}
        )
        
        assert response.status_code == 422  # Validation error


class TestScrapers:
    """Test scraper functionality"""
    
    def test_clinicaltrials_scraper_init(self):
        """Test ClinicalTrials.gov scraper initialization"""
        from scrapers import ClinicalTrialsScraper
        
        scraper = ClinicalTrialsScraper()
        assert scraper is not None
        assert hasattr(scraper, 'search_trials')
        assert hasattr(scraper, 'fetch_trial_details')


class TestClassifiers:
    """Test classifier functionality"""
    
    def test_outcome_classifier_init(self):
        """Test outcome classifier initialization"""
        from classifiers import OutcomeClassifier
        
        # Should raise error without API key
        import os
        old_key = os.environ.get('ANTHROPIC_API_KEY')
        if 'ANTHROPIC_API_KEY' in os.environ:
            del os.environ['ANTHROPIC_API_KEY']
        
        with pytest.raises(ValueError):
            classifier = OutcomeClassifier()
        
        # Restore key
        if old_key:
            os.environ['ANTHROPIC_API_KEY'] = old_key


class TestFeatureExtraction:
    """Test feature extraction"""
    
    def test_feature_extractor_init(self):
        """Test feature extractor initialization"""
        from features import TrialFeatureExtractor
        
        extractor = TrialFeatureExtractor()
        assert extractor is not None
    
    def test_extract_features(self):
        """Test feature extraction from trial data"""
        from features import TrialFeatureExtractor
        
        extractor = TrialFeatureExtractor()
        
        trial_data = {
            'phase': 'PHASE2',
            'enrollment': 240,
            'start_date': None,
            'completion_date': None,
            'conditions': ['Type 2 Diabetes'],
            'interventions': ['Metformin'],
            'primary_outcomes': ['HbA1c reduction']
        }
        
        features = extractor.extract_features(trial_data)
        
        assert isinstance(features, dict)
        assert 'phase' in features
        assert 'enrollment' in features
        assert features['phase'] == 2


class TestMLModel:
    """Test ML model"""
    
    def test_predictor_init(self):
        """Test predictor initialization"""
        from models import TrialSuccessPredictor
        
        predictor = TrialSuccessPredictor()
        assert predictor is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
