"""
Model retraining script
Run monthly to retrain model with new data
"""
import sys
import os
from datetime import datetime

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from features import TrialFeatureExtractor
from models import TrialSuccessPredictor
from database import db
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def retrain_model():
    """Retrain ML model with latest data"""
    
    logger.info("=" * 60)
    logger.info(f"Model Retraining - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 60)
    
    # Create training dataset
    logger.info("\n1. Creating training dataset...")
    extractor = TrialFeatureExtractor()
    X, y = extractor.create_training_dataset()
    
    logger.info(f"   Dataset size: {len(X)} trials")
    logger.info(f"   Success rate: {y.mean():.2%}")
    
    if len(X) < 100:
        logger.warning("   Warning: Small dataset size. Consider scraping more data.")
    
    # Load previous model for comparison
    logger.info("\n2. Loading previous model...")
    old_predictor = TrialSuccessPredictor()
    
    try:
        old_predictor.load_model()
        old_metrics = old_predictor.metrics
        logger.info(f"   Previous AUC: {old_metrics.get('auc', 0):.4f}")
    except:
        logger.info("   No previous model found")
        old_metrics = {'auc': 0}
    
    # Train new model
    logger.info("\n3. Training new model...")
    new_predictor = TrialSuccessPredictor()
    new_metrics = new_predictor.train(X, y)
    
    logger.info(f"   New AUC: {new_metrics['auc']:.4f}")
    
    # Compare performance
    logger.info("\n4. Comparing performance...")
    
    improvement = new_metrics['auc'] - old_metrics.get('auc', 0)
    
    if improvement > 0:
        logger.info(f"   ✓ Improvement: +{improvement:.4f}")
        logger.info("   Deploying new model...")
        
        # Save new model
        new_predictor.save_model()
        
        # Log metrics to database
        with db.get_cursor() as cursor:
            cursor.execute("""
                INSERT INTO model_metrics (
                    model_version,
                    accuracy,
                    precision_score,
                    recall,
                    auc_roc,
                    training_samples,
                    feature_importance
                ) VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (
                '1.0',
                new_metrics['accuracy'],
                new_metrics['precision'],
                new_metrics['recall'],
                new_metrics['auc'],
                len(X),
                None  # TODO: Add feature importance JSON
            ))
        
        logger.info("   ✓ New model deployed and logged")
    
    else:
        logger.info(f"   ✗ No improvement: {improvement:.4f}")
        logger.info("   Keeping previous model")
    
    logger.info("\n" + "=" * 60)
    logger.info("Retraining complete")
    logger.info("=" * 60)


if __name__ == "__main__":
    retrain_model()
