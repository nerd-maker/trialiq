"""
Outcome Classifier - AI-powered trial success/failure classification
Uses Anthropic Claude API to determine if trials met their primary endpoints
"""
import os
import json
import time
from typing import Dict, Optional, Tuple
from anthropic import Anthropic
from dotenv import load_dotenv
import logging

from database import db

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class OutcomeClassifier:
    """Classifies trial outcomes using Claude AI - aligned with spec"""
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize outcome classifier
        
        Args:
            api_key: Anthropic API key. If None, reads from ANTHROPIC_API_KEY env var
        """
        self.api_key = api_key or os.getenv('ANTHROPIC_API_KEY')
        if not self.api_key:
            raise ValueError("ANTHROPIC_API_KEY not set")
        
        self.client = Anthropic(api_key=self.api_key)
        self.model = "claude-3-5-sonnet-20241022"
    
    def build_classification_prompt(self, trial_summary: str, primary_outcome: str) -> str:
        """
        Build prompt for Claude - exact format from spec
        
        Args:
            trial_summary: Brief summary of the trial
            primary_outcome: Primary outcome measure
        
        Returns:
            Formatted prompt string
        """
        prompt = f"""You are a clinical trial analyst. Determine if this trial met its primary endpoint.

TRIAL SUMMARY: {trial_summary}

PRIMARY OUTCOME: {primary_outcome}

Analyze and return JSON:
{{
    "success": true/false,
    "confidence": 0.0-1.0,
    "reason": "brief explanation",
    "endpoint_value": "measured value if mentioned",
    "p_value": number or null
}}

Return ONLY valid JSON."""
        
        return prompt
    
    def classify_trial(self, trial_summary: str, primary_outcome: str) -> Optional[Dict]:
        """
        Classify a single trial
        
        Args:
            trial_summary: Trial summary text
            primary_outcome: Primary outcome text
        
        Returns:
            Dict with classification results or None if error
        """
        try:
            prompt = self.build_classification_prompt(trial_summary, primary_outcome)
            
            response = self.client.messages.create(
                model=self.model,
                max_tokens=500,
                temperature=0.3,
                messages=[{"role": "user", "content": prompt}]
            )
            
            # Extract and parse response
            response_text = response.content[0].text.strip()
            
            try:
                result = json.loads(response_text)
                
                # Validate required fields
                if 'success' not in result or 'confidence' not in result:
                    logger.error(f"Invalid response: missing required fields")
                    return None
                
                return result
                
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse JSON: {e}")
                logger.error(f"Response: {response_text}")
                return None
        
        except Exception as e:
            logger.error(f"Error classifying trial: {e}")
            return None
    
    def update_trial_classification(
        self,
        nct_id: str,
        success: bool,
        confidence: float,
        reason: str,
        endpoint_value: Optional[str] = None,
        p_value: Optional[float] = None
    ):
        """
        Update trial classification in database
        
        Args:
            nct_id: Trial NCT ID
            success: Whether trial was successful
            confidence: Confidence score (0-1)
            reason: Explanation for classification
            endpoint_value: Measured endpoint value (if available)
            p_value: Statistical p-value (if available)
        """
        try:
            # Determine failure reason if unsuccessful
            failure_reason = None if success else reason[:200]
            
            with db.get_cursor() as cursor:
                cursor.execute("""
                    UPDATE trials
                    SET success = %s,
                        success_confidence = %s,
                        failure_reason = %s,
                        processed_at = NOW()
                    WHERE nct_id = %s
                """, (success, confidence, failure_reason, nct_id))
            
            logger.info(f"Updated {nct_id}: success={success}, confidence={confidence:.2f}")
        
        except Exception as e:
            logger.error(f"Error updating classification for {nct_id}: {e}")
    
    def classify_batch(
        self,
        batch_size: int = 100,
        min_confidence: float = 0.7,
        sleep_seconds: float = 1.0
    ):
        """
        Classify all unclassified trials in batches
        
        Args:
            batch_size: Number of trials to process
            min_confidence: Minimum confidence threshold to save classification
            sleep_seconds: Sleep time between API calls (rate limiting)
        """
        # Get unclassified trials
        with db.get_cursor() as cursor:
            cursor.execute("""
                SELECT nct_id, brief_summary, primary_outcome
                FROM trials
                WHERE success IS NULL
                    AND brief_summary IS NOT NULL
                    AND primary_outcome IS NOT NULL
                LIMIT %s
            """, (batch_size,))
            
            trials = cursor.fetchall()
        
        if not trials:
            logger.info("No unclassified trials found")
            return
        
        logger.info(f"Classifying {len(trials)} trials...")
        
        successful_count = 0
        failed_count = 0
        error_count = 0
        
        for trial in trials:
            result = self.classify_trial(
                trial['brief_summary'],
                trial['primary_outcome']
            )
            
            if result:
                success = result.get('success')
                confidence = result.get('confidence', 0.5)
                
                # Only save if confidence meets threshold
                if confidence >= min_confidence:
                    self.update_trial_classification(
                        trial['nct_id'],
                        success,
                        confidence,
                        result.get('reason', ''),
                        result.get('endpoint_value'),
                        result.get('p_value')
                    )
                    
                    if success:
                        successful_count += 1
                    else:
                        failed_count += 1
                else:
                    logger.warning(f"Skipping {trial['nct_id']} due to low confidence: {confidence:.2f}")
            else:
                error_count += 1
            
            # Rate limiting
            time.sleep(sleep_seconds)
        
        logger.info(f"Complete: {successful_count} successful, {failed_count} failed, {error_count} errors")


if __name__ == "__main__":
    # Example usage
    classifier = OutcomeClassifier()
    
    # Classify 100 trials with 1 second delay between calls
    classifier.classify_batch(
        batch_size=100,
        min_confidence=0.7,
        sleep_seconds=1.0
    )
