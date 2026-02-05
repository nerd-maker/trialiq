"""
Integrated Trial Prediction Pipeline
Orchestrates feature extraction, ML prediction, and recommendation generation
"""
import pandas as pd
import numpy as np
from typing import Dict, List, Optional
import logging

from features.trial_features import TrialFeatureExtractor
from models.trial_predictor import TrialSuccessPredictor
from database.connection import db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TrialIQPredictor:
    """Integrated prediction pipeline for clinical trials"""
    
    def __init__(self, model_path: str = "models/trial_predictor.pkl"):
        """
        Initialize predictor
        
        Args:
            model_path: Path to trained model file
        """
        self.feature_extractor = TrialFeatureExtractor()
        self.predictor = TrialSuccessPredictor()
        self.model_loaded = False
        
        # Load pre-trained model
        try:
            self.predictor.load_model(model_path)
            self.model_loaded = True
            logger.info("Model loaded successfully")
        except FileNotFoundError:
            logger.warning(f"Model not found. Using fallback predictions.")
    
    def predict(self, trial_params: Dict) -> Dict:
        """
        Make prediction for a trial
        
        Args:
            trial_params: Dictionary with trial parameters
                - molecule_smiles (optional)
                - indication
                - phase
                - enrollment
                - primary_outcome
                - duration_months (optional)
        
        Returns:
            Prediction results dictionary
        """
        # Check if model is loaded
        if not self.model_loaded:
            return {
                'success_probability': 0.50,
                'confidence_interval': [0.40, 0.60],
                'similar_trials': [],
                'risk_factors': [{
                    'type': 'no_model',
                    'severity': 'high',
                    'description': 'Model not trained yet. Run scripts/setup.py to train the model.'
                }],
                'recommendations': [{
                    'action': 'train_model',
                    'description': 'Run scripts/setup.py to scrape data and train the model',
                    'impact': 'Enables accurate predictions based on historical trial data'
                }],
                'model_version': 'fallback'
            }
        # Extract features from input
        features = self._extract_features_from_params(trial_params)
        
        # Convert to DataFrame
        X = pd.DataFrame([features])
        
        # Make prediction
        probability = self.predictor.predict(X)[0]
        
        # Calculate confidence interval (±10%)
        confidence_interval = [
            max(0.0, probability - 0.10),
            min(1.0, probability + 0.10)
        ]
        
        # Find similar trials
        similar_trials = self._find_similar_trials(trial_params)
        
        # Identify risk factors
        risk_factors = self._identify_risk_factors(trial_params, probability, features)
        
        # Generate recommendations
        recommendations = self._generate_recommendations(trial_params, probability, features)
        
        return {
            'success_probability': round(probability, 2),
            'confidence_interval': [round(ci, 2) for ci in confidence_interval],
            'similar_trials': similar_trials[:10],  # Top 10
            'risk_factors': risk_factors,
            'recommendations': recommendations,
            'model_version': '1.0'
        }
    
    def _extract_features_from_params(self, params: Dict) -> Dict:
        """Extract features from trial parameters"""
        import json
        
        # Create a trial-like dictionary for feature extraction
        trial_data = {
            'phase': f"PHASE{params['phase']}",
            'enrollment': params['enrollment'],
            'start_date': None,  # Will use defaults
            'completion_date': None,
            'conditions': json.dumps([params['indication']]),
            'interventions': json.dumps([]),
            'primary_outcome': params['primary_outcome']
        }
        
        features = self.feature_extractor.extract_features(trial_data)
        
        # Override duration if provided
        if params.get('duration_months'):
            features['duration_months'] = params['duration_months']
            features['duration_days'] = params['duration_months'] * 30
        
        return features
    
    def _find_similar_trials(self, params: Dict, limit: int = 10) -> List[Dict]:
        """Find similar trials from database"""
        
        try:
            with db.get_cursor() as cursor:
                cursor.execute("""
                    SELECT DISTINCT
                        t.nct_id,
                        t.title,
                        t.phase,
                        t.success
                    FROM trials t
                    WHERE t.conditions::text ILIKE %s
                        AND t.phase = %s
                        AND t.success IS NOT NULL
                    ORDER BY t.completion_date DESC NULLS LAST
                    LIMIT %s
                """, (f"%{params['indication']}%", f"PHASE{params['phase']}", limit))
                
                trials = cursor.fetchall()
                
                return [
                    {
                        'nct_id': t['nct_id'],
                        'title': t['title'],
                        'phase': t['phase'],
                        'success': t['success'],
                        'molecule_similarity': None  # TODO: Add molecule similarity
                    }
                    for t in trials
                ]
        
        except Exception as e:
            logger.error(f"Error finding similar trials: {e}")
            return []
    
    def _identify_risk_factors(
        self,
        params: Dict,
        probability: float,
        features: Dict
    ) -> List[Dict]:
        """Identify risk factors for the trial"""
        
        risk_factors = []
        
        # Low historical success rate
        historical_rate = features.get('historical_success_rate', 0.5)
        if historical_rate < 0.5:
            risk_factors.append({
                'type': 'low_historical_success',
                'severity': 'high',
                'description': f'Only {historical_rate:.0%} of similar trials succeeded'
            })
        
        # Small enrollment
        if params['enrollment'] < 100:
            risk_factors.append({
                'type': 'small_enrollment',
                'severity': 'medium',
                'description': f'Enrollment of {params["enrollment"]} may be underpowered'
            })
        
        # Short duration
        if features.get('duration_months', 0) < 3:
            risk_factors.append({
                'type': 'short_duration',
                'severity': 'medium',
                'description': 'Trial duration may be too short to show efficacy'
            })
        
        # Overall low probability
        if probability < 0.4:
            risk_factors.append({
                'type': 'low_predicted_probability',
                'severity': 'high',
                'description': f'Model predicts only {probability:.0%} chance of success'
            })
        
        return risk_factors
    
    def _generate_recommendations(
        self,
        params: Dict,
        probability: float,
        features: Dict
    ) -> List[Dict]:
        """Generate actionable recommendations"""
        
        recommendations = []
        
        # Increase enrollment if small
        if params['enrollment'] < 200:
            recommendations.append({
                'action': 'increase_enrollment',
                'description': f'Consider increasing enrollment from {params["enrollment"]} to 300+ patients',
                'impact': 'Improves statistical power by ~15%'
            })
        
        # Extend duration if short
        if features.get('duration_months', 0) < 6:
            recommendations.append({
                'action': 'extend_duration',
                'description': 'Consider extending trial duration to 6-12 months',
                'impact': 'Allows more time for treatment effect to manifest'
            })
        
        # Use biomarker endpoints
        if not features.get('endpoint_is_biomarker'):
            recommendations.append({
                'action': 'add_biomarker_endpoint',
                'description': 'Consider adding biomarker endpoints (e.g., HbA1c, LDL)',
                'impact': 'Provides objective, quantifiable outcomes'
            })
        
        # Consider phase adjustment
        if params['phase'] == 2 and probability < 0.5:
            recommendations.append({
                'action': 'additional_phase2_study',
                'description': 'Consider additional Phase 2 study to optimize dose/duration',
                'impact': 'Reduces risk of Phase 3 failure'
            })
        
        return recommendations


if __name__ == "__main__":
    # Example usage
    predictor = TrialIQPredictor()
    
    # Example trial
    trial_params = {
        'indication': 'Type 2 Diabetes',
        'phase': 2,
        'enrollment': 240,
        'primary_outcome': 'HbA1c reduction ≥0.5%',
        'duration_months': 6
    }
    
    result = predictor.predict(trial_params)
    
    print("\nPrediction Results:")
    print(f"Success Probability: {result['success_probability']:.0%}")
    print(f"Confidence Interval: {result['confidence_interval']}")
    print(f"\nRisk Factors: {len(result['risk_factors'])}")
    for rf in result['risk_factors']:
        print(f"  - {rf['description']}")
    print(f"\nRecommendations: {len(result['recommendations'])}")
    for rec in result['recommendations']:
        print(f"  - {rec['description']}")
