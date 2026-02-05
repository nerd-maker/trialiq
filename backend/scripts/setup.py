"""
Setup script to initialize the TrialIQ database and scrape initial data
Run this script once to set up the project
"""
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from database import db, init_database
from scrapers import ClinicalTrialsScraper
from classifiers import ClaudeClassifier
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def setup_database():
    """Initialize database schema"""
    logger.info("Setting up database...")
    
    try:
        init_database()
        logger.info("✓ Database schema created successfully")
        return True
    except Exception as e:
        logger.error(f"✗ Database setup failed: {e}")
        return False


def scrape_initial_data():
    """Scrape initial trial data"""
    logger.info("\nScraping initial trial data...")
    
    scraper = ClinicalTrialsScraper()
    
    # Scrape trials for common conditions
    conditions = [
        ("diabetes", ["PHASE2", "PHASE3"], 500),
        ("cancer", ["PHASE2", "PHASE3"], 500),
        ("hypertension", ["PHASE2", "PHASE3"], 300),
        ("obesity", ["PHASE2"], 200),
        ("alzheimer", ["PHASE2", "PHASE3"], 200)
    ]
    
    total_scraped = 0
    
    for condition, phases, max_trials in conditions:
        logger.info(f"\nScraping {condition} trials...")
        try:
            scraper.scrape_and_save(
                condition=condition,
                phase=phases,
                max_trials=max_trials
            )
            total_scraped += max_trials
        except Exception as e:
            logger.error(f"Error scraping {condition}: {e}")
    
    logger.info(f"\n✓ Scraped approximately {total_scraped} trials")


def classify_trials():
    """Classify trials using Claude API"""
    logger.info("\nClassifying trials with Claude AI...")
    logger.info("Note: This will use your Anthropic API credits")
    
    response = input("Proceed with classification? (y/n): ")
    if response.lower() != 'y':
        logger.info("Skipping classification")
        return
    
    classifier = ClaudeClassifier()
    
    try:
        classifier.classify_batch(
            batch_size=100,
            min_confidence=0.7,
            sleep_seconds=1.0
        )
        logger.info("✓ Classification complete")
    except Exception as e:
        logger.error(f"✗ Classification failed: {e}")


def train_model():
    """Train initial ML model"""
    logger.info("\nTraining ML model...")
    
    from features import TrialFeatureExtractor
    from models import TrialSuccessPredictor
    
    try:
        # Create training dataset
        extractor = TrialFeatureExtractor()
        X, y = extractor.create_training_dataset()
        
        if len(X) < 50:
            logger.warning(f"Only {len(X)} classified trials found. Need at least 50 for training.")
            logger.warning("Run classification first or scrape more data.")
            return
        
        # Train model
        predictor = TrialSuccessPredictor()
        metrics = predictor.train(X, y)
        
        # Save model
        predictor.save_model()
        
        logger.info("✓ Model trained and saved")
        logger.info(f"  Accuracy: {metrics['accuracy']:.2%}")
        logger.info(f"  AUC: {metrics['auc']:.4f}")
        
    except Exception as e:
        logger.error(f"✗ Model training failed: {e}")


def main():
    """Main setup function"""
    logger.info("=" * 60)
    logger.info("TrialIQ Setup Script")
    logger.info("=" * 60)
    
    # Step 1: Database
    if not setup_database():
        logger.error("Setup failed at database initialization")
        return
    
    # Step 2: Scrape data
    response = input("\nScrape initial trial data? (y/n): ")
    if response.lower() == 'y':
        scrape_initial_data()
    
    # Step 3: Classify trials
    classify_trials()
    
    # Step 4: Train model
    response = input("\nTrain ML model? (y/n): ")
    if response.lower() == 'y':
        train_model()
    
    logger.info("\n" + "=" * 60)
    logger.info("Setup complete!")
    logger.info("=" * 60)
    logger.info("\nNext steps:")
    logger.info("1. Copy .env.example to .env and add your API keys")
    logger.info("2. Run: uvicorn app.main:app --reload")
    logger.info("3. Visit: http://localhost:8000/docs")


if __name__ == "__main__":
    main()
