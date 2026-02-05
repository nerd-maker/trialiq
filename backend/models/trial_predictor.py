"""
Trial Success Predictor
Machine learning model to predict clinical trial success probability
"""
import os
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.model_selection import cross_val_score, StratifiedKFold
from sklearn.metrics import accuracy_score, precision_score, recall_score, roc_auc_score
import xgboost as xgb
import joblib
import logging
from typing import Optional, Dict

from features.trial_features import TrialFeatureExtractor

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TrialSuccessPredictor:
    """Predicts clinical trial success using machine learning"""
    
    def __init__(self):
        """Initialize predictor"""
        self.model = None
        self.feature_extractor = TrialFeatureExtractor()
        self.feature_names = None
        self.model_type = None
        self.metrics = {}
    
    def train(self, X: pd.DataFrame, y: pd.Series):
        """
        Train and select best model using cross-validation
        
        Args:
            X: Features DataFrame
            y: Labels Series
        """
        logger.info("Training models...")
        
        # Store feature names
        self.feature_names = X.columns.tolist()
        
        # Define models to try
        models = {
            'RandomForest': RandomForestClassifier(
                n_estimators=200,
                max_depth=10,
                min_samples_split=5,
                min_samples_leaf=2,
                random_state=42,
                n_jobs=-1
            ),
            'GradientBoosting': GradientBoostingClassifier(
                n_estimators=200,
                learning_rate=0.1,
                max_depth=5,
                min_samples_split=5,
                random_state=42
            ),
            'XGBoost': xgb.XGBClassifier(
                n_estimators=200,
                learning_rate=0.1,
                max_depth=5,
                min_child_weight=3,
                subsample=0.8,
                colsample_bytree=0.8,
                random_state=42,
                eval_metric='logloss'
            )
        }
        
        # Cross-validation setup
        cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
        
        best_score = 0
        best_model_name = None
        best_model = None
        
        # Evaluate each model
        for name, model in models.items():
            logger.info(f"Evaluating {name}...")
            
            # Cross-validation scores
            cv_scores = cross_val_score(model, X, y, cv=cv, scoring='roc_auc', n_jobs=-1)
            mean_score = cv_scores.mean()
            std_score = cv_scores.std()
            
            logger.info(f"{name} - AUC: {mean_score:.4f} (+/- {std_score:.4f})")
            
            if mean_score > best_score:
                best_score = mean_score
                best_model_name = name
                best_model = model
        
        # Train best model on full dataset
        logger.info(f"\nBest model: {best_model_name} (AUC: {best_score:.4f})")
        logger.info("Training on full dataset...")
        
        best_model.fit(X, y)
        
        # Store model
        self.model = best_model
        self.model_type = best_model_name
        
        # Evaluate on training data
        y_pred = best_model.predict(X)
        y_pred_proba = best_model.predict_proba(X)[:, 1]
        
        self.metrics = {
            'accuracy': accuracy_score(y, y_pred),
            'precision': precision_score(y, y_pred),
            'recall': recall_score(y, y_pred),
            'auc': roc_auc_score(y, y_pred_proba),
            'cv_auc_mean': best_score,
            'cv_auc_std': std_score
        }
        
        logger.info("\nTraining Metrics:")
        for metric, value in self.metrics.items():
            logger.info(f"  {metric}: {value:.4f}")
        
        return self.metrics
    
    def predict(self, X: pd.DataFrame) -> np.ndarray:
        """
        Predict success probability
        
        Args:
            X: Features DataFrame
        
        Returns:
            Array of probabilities (0-1)
        """
        if self.model is None:
            raise ValueError("Model not trained. Call train() first.")
        
        # Ensure features are in correct order
        X = X[self.feature_names]
        
        return self.model.predict_proba(X)[:, 1]
    
    def get_feature_importance(self) -> pd.DataFrame:
        """
        Get feature importance from trained model
        
        Returns:
            DataFrame with features and importance scores
        """
        if self.model is None:
            raise ValueError("Model not trained. Call train() first.")
        
        if hasattr(self.model, 'feature_importances_'):
            importances = self.model.feature_importances_
        else:
            raise ValueError(f"Model {self.model_type} does not support feature importance")
        
        # Create DataFrame
        importance_df = pd.DataFrame({
            'feature': self.feature_names,
            'importance': importances
        }).sort_values('importance', ascending=False)
        
        return importance_df
    
    def save_model(self, path: str = "models/trial_predictor.pkl"):
        """
        Save trained model to disk
        
        Args:
            path: File path to save model
        """
        if self.model is None:
            raise ValueError("Model not trained. Call train() first.")
        
        # Create directory if needed
        os.makedirs(os.path.dirname(path), exist_ok=True)
        
        # Save model and metadata
        model_data = {
            'model': self.model,
            'model_type': self.model_type,
            'feature_names': self.feature_names,
            'metrics': self.metrics
        }
        
        joblib.dump(model_data, path)
        logger.info(f"Model saved to {path}")
    
    def load_model(self, path: str = "models/trial_predictor.pkl"):
        """
        Load pre-trained model from disk
        
        Args:
            path: File path to load model from
        """
        if not os.path.exists(path):
            raise FileNotFoundError(f"Model file not found: {path}")
        
        model_data = joblib.load(path)
        
        self.model = model_data['model']
        self.model_type = model_data['model_type']
        self.feature_names = model_data['feature_names']
        self.metrics = model_data.get('metrics', {})
        
        logger.info(f"Model loaded from {path}")
        logger.info(f"Model type: {self.model_type}")
        logger.info(f"Metrics: {self.metrics}")


if __name__ == "__main__":
    # Example usage
    from features import TrialFeatureExtractor
    
    # Create training dataset
    extractor = TrialFeatureExtractor()
    X, y = extractor.create_training_dataset()
    
    # Train model
    predictor = TrialSuccessPredictor()
    metrics = predictor.train(X, y)
    
    # Feature importance
    importance = predictor.get_feature_importance()
    print("\nTop 10 Features:")
    print(importance.head(10))
    
    # Save model
    predictor.save_model()
