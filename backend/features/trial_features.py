"""
Trial Feature Extractor
Converts raw trial data into ML features for prediction
"""
import numpy as np
import pandas as pd
from datetime import datetime
from typing import Dict, Tuple, Optional
import logging

from database.connection import db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TrialFeatureExtractor:
    """Extracts ML features from clinical trial data"""
    
    # Oncology keywords
    ONCOLOGY_KEYWORDS = [
        'cancer', 'tumor', 'carcinoma', 'melanoma', 'leukemia',
        'lymphoma', 'sarcoma', 'oncology', 'malignant', 'neoplasm'
    ]
    
    # Metabolic keywords
    METABOLIC_KEYWORDS = [
        'diabetes', 'obesity', 'metabolic syndrome', 'insulin resistance',
        'hyperglycemia', 'hyperlipidemia', 'dyslipidemia'
    ]
    
    # Cardiovascular keywords
    CARDIOVASCULAR_KEYWORDS = [
        'heart', 'cardiac', 'cardiovascular', 'hypertension', 'stroke',
        'myocardial', 'coronary', 'atherosclerosis', 'arrhythmia'
    ]
    
    # Biomarker endpoints
    BIOMARKER_KEYWORDS = [
        'hba1c', 'ldl', 'hdl', 'cholesterol', 'glucose', 'triglyceride',
        'blood pressure', 'creatinine', 'egfr', 'biomarker'
    ]
    
    # Survival endpoints
    SURVIVAL_KEYWORDS = [
        'survival', 'mortality', 'death', 'overall survival', 'progression-free survival',
        'time to death', 'os', 'pfs'
    ]
    
    # Composite endpoints
    COMPOSITE_KEYWORDS = [
        'composite', 'mace', 'major adverse', 'combined endpoint'
    ]
    
    def __init__(self):
        """Initialize feature extractor"""
        pass
    
    def extract_features(self, trial_row: dict) -> dict:
        """
        Convert trial row to feature dictionary
        
        Args:
            trial_row: Dictionary with trial data from database
        
        Returns:
            Dictionary of features
        """
        import json
        features = {}
        
        # 1. Trial characteristics
        features['phase'] = self._encode_phase(trial_row.get('phase'))
        features['enrollment'] = trial_row.get('enrollment', 0) or 0
        features['enrollment_log'] = np.log1p(features['enrollment'])
        
        # Duration features
        start_date = trial_row.get('start_date')
        completion_date = trial_row.get('completion_date')
        if start_date and completion_date:
            duration = (completion_date - start_date).days
            features['duration_days'] = max(0, duration)
            features['duration_months'] = features['duration_days'] / 30.0
        else:
            features['duration_days'] = 0
            features['duration_months'] = 0
        
        # 2. Condition features
        conditions = trial_row.get('conditions', []) or []
        
        # Handle both list and JSON string
        if isinstance(conditions, str):
            try:
                conditions = json.loads(conditions)
            except:
                conditions = [conditions]
        
        conditions_text = ' '.join(str(c) for c in conditions).lower()
        
        features['num_conditions'] = len(conditions)
        features['is_oncology'] = int(any(kw in conditions_text for kw in self.ONCOLOGY_KEYWORDS))
        features['is_metabolic'] = int(any(kw in conditions_text for kw in self.METABOLIC_KEYWORDS))
        features['is_cardiovascular'] = int(any(kw in conditions_text for kw in self.CARDIOVASCULAR_KEYWORDS))
        
        # 3. Intervention features
        interventions = trial_row.get('interventions', []) or []
        
        # Handle both list and JSON string
        if isinstance(interventions, str):
            try:
                interventions = json.loads(interventions)
            except:
                interventions = [interventions]
        
        features['num_interventions'] = len(interventions)
        
        # Check for placebo
        intervention_names = ' '.join([str(i) for i in interventions]).lower()
        features['has_placebo'] = int('placebo' in intervention_names)
        
        # 4. Endpoint features
        primary_outcomes = trial_row.get('primary_outcomes', []) or []
        if not primary_outcomes:
            # Fallback to singular form
            po = trial_row.get('primary_outcome')
            primary_outcomes = [po] if po else []
        
        outcomes_text = ' '.join([str(o) for o in primary_outcomes]).lower()
        
        features['endpoint_is_biomarker'] = int(any(kw in outcomes_text for kw in self.BIOMARKER_KEYWORDS))
        features['endpoint_is_survival'] = int(any(kw in outcomes_text for kw in self.SURVIVAL_KEYWORDS))
        features['endpoint_is_composite'] = int(any(kw in outcomes_text for kw in self.COMPOSITE_KEYWORDS))
        
        # 5. Temporal features
        if start_date:
            features['start_year'] = start_date.year
            features['trial_age'] = (datetime.now().date() - start_date).days / 365.0
        else:
            features['start_year'] = 2020
            features['trial_age'] = 0
        
        # 6. Historical success rate
        primary_condition = conditions[0] if conditions else None
        phase = trial_row.get('phase')
        
        if primary_condition and phase:
            success_rate = self._get_historical_success_rate(primary_condition, phase)
            features['historical_success_rate'] = success_rate
        else:
            features['historical_success_rate'] = 0.5  # Default
        
        return features
    
    def _encode_phase(self, phase: Optional[str]) -> int:
        """
        Encode phase as integer
        
        Args:
            phase: Phase string (e.g., 'PHASE1', 'PHASE2')
        
        Returns:
            Integer 1, 2, or 3
        """
        if not phase:
            return 2  # Default to phase 2
        
        phase_str = str(phase).upper()
        if '1' in phase_str:
            return 1
        elif '3' in phase_str:
            return 3
        else:
            return 2
    
    def _get_historical_success_rate(self, condition: str, phase: str) -> float:
        """
        Get historical success rate for condition + phase combination
        
        Args:
            condition: Medical condition
            phase: Trial phase
        
        Returns:
            Success rate (0.0 to 1.0)
        """
        try:
            with db.get_cursor() as cursor:
                cursor.execute("""
                    SELECT 
                        COUNT(*) as total,
                        SUM(CASE WHEN success = TRUE THEN 1 ELSE 0 END) as successful
                    FROM trials
                    WHERE conditions::text ILIKE %s
                        AND phase = %s
                        AND success IS NOT NULL
                """, (f'%{condition}%', phase))
                
                result = cursor.fetchone()
                
                if result and result['total'] > 0:
                    return result['successful'] / result['total']
                else:
                    return 0.5  # Default if no historical data
        
        except Exception as e:
            logger.error(f"Error fetching historical success rate: {e}")
            return 0.5
    
    def create_training_dataset(self) -> Tuple[pd.DataFrame, pd.Series]:
        """
        Generate X (features) and y (labels) for all classified trials
        
        Returns:
            Tuple of (features DataFrame, labels Series)
        """
        import json
        
        logger.info("Creating training dataset...")
        
        # Fetch all classified trials
        with db.get_cursor() as cursor:
            cursor.execute("""
                SELECT 
                    nct_id,
                    phase,
                    enrollment,
                    start_date,
                    completion_date,
                    success,
                    conditions,
                    interventions,
                    primary_outcome
                FROM trials
                WHERE success IS NOT NULL
                    AND success_confidence >= 0.7
            """)
            
            trials = cursor.fetchall()
        
        logger.info(f"Found {len(trials)} classified trials")
        
        # Extract features for each trial
        features_list = []
        labels = []
        
        for trial in trials:
            try:
                # Convert JSONB to Python lists
                trial_data = dict(trial)
                
                # Parse JSONB fields
                if trial_data.get('conditions'):
                    if isinstance(trial_data['conditions'], str):
                        trial_data['conditions'] = json.loads(trial_data['conditions'])
                else:
                    trial_data['conditions'] = []
                
                if trial_data.get('interventions'):
                    if isinstance(trial_data['interventions'], str):
                        trial_data['interventions'] = json.loads(trial_data['interventions'])
                else:
                    trial_data['interventions'] = []
                
                # primary_outcome is already text, wrap in list for consistency
                if trial_data.get('primary_outcome'):
                    trial_data['primary_outcomes'] = [trial_data['primary_outcome']]
                else:
                    trial_data['primary_outcomes'] = []
                
                features = self.extract_features(trial_data)
                features_list.append(features)
                labels.append(trial['success'])
            except Exception as e:
                logger.error(f"Error extracting features for {trial.get('nct_id')}: {e}")
        
        # Convert to DataFrame
        X = pd.DataFrame(features_list)
        y = pd.Series(labels, name='success')
        
        # Handle missing values
        X = X.fillna(X.median())
        
        logger.info(f"Created dataset with {len(X)} samples and {len(X.columns)} features")
        logger.info(f"Success rate: {y.mean():.2%}")
        
        return X, y


if __name__ == "__main__":
    # Example usage
    extractor = TrialFeatureExtractor()
    X, y = extractor.create_training_dataset()
    
    print(f"\nDataset shape: {X.shape}")
    print(f"\nFeatures:\n{X.columns.tolist()}")
    print(f"\nSample features:\n{X.head()}")
    print(f"\nLabel distribution:\n{y.value_counts()}")
