"""
Claude-powered trial success classifier using Anthropic API
Classifies clinical trials as successful or failed based on results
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


class ClaudeClassifier:
    """Classifies trial success using Claude AI"""
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize Claude classifier
        
        Args:
            api_key: Anthropic API key. If None, reads from ANTHROPIC_API_KEY env var
        """
        self.api_key = api_key or os.getenv('ANTHROPIC_API_KEY')
        if not self.api_key:
            raise ValueError("ANTHROPIC_API_KEY not set")
        
        self.client = Anthropic(api_key=self.api_key)
        self.model = "claude-3-5-sonnet-20241022"
    
    def build_classification_prompt(self, trial_data: Dict) -> str:
        """
        Build prompt for Claude to classify trial success
        
        Args:
            trial_data: Dictionary with trial information
        
        Returns:
            Formatted prompt string
        """
        prompt = f"""You are a clinical trial expert. Analyze the following trial and determine if it was SUCCESSFUL or FAILED.

**Trial Information:**
- NCT ID: {trial_data.get('nct_id')}
- Title: {trial_data.get('title')}
- Phase: {trial_data.get('phase')}
- Status: {trial_data.get('status')}
- Conditions: {', '.join(trial_data.get('conditions', []))}
- Interventions: {', '.join([i.get('name', '') for i in trial_data.get('interventions', [])])}
- Primary Outcomes: {', '.join([o.get('measure', '') for o in trial_data.get('primary_outcomes', [])])}

**Classification Criteria:**
- SUCCESS: Trial met its primary endpoint(s), showed statistically significant efficacy, and/or led to drug approval
- FAILURE: Trial failed to meet primary endpoint(s), was terminated early for futility, or showed no significant benefit

**Your Task:**
Respond ONLY with a valid JSON object in this exact format:
{{
    "success": true or false,
    "confidence": 0.0 to 1.0,
    "reasoning": "Brief explanation (1-2 sentences)"
}}

Do not include any text before or after the JSON object."""

        return prompt
    
    def classify_trial(self, trial_data: Dict) -> Optional[Tuple[bool, float, str]]:
        """
        Classify a single trial as success or failure
        
        Args:
            trial_data: Dictionary with trial information
        
        Returns:
            Tuple of (success: bool, confidence: float, reasoning: str) or None if error
        """
        try:
            prompt = self.build_classification_prompt(trial_data)
            
            response = self.client.messages.create(
                model=self.model,
                max_tokens=500,
                temperature=0.3,  # Lower temperature for more consistent classification
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )
            
            # Extract response text
            response_text = response.content[0].text.strip()
            
            # Parse JSON response
            try:
                result = json.loads(response_text)
                success = result.get('success')
                confidence = result.get('confidence', 0.5)
                reasoning = result.get('reasoning', '')
                
                if success is None:
                    logger.error(f"Invalid response for {trial_data.get('nct_id')}: missing 'success' field")
                    return None
                
                return (bool(success), float(confidence), reasoning)
                
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse JSON for {trial_data.get('nct_id')}: {e}")
                logger.error(f"Response: {response_text}")
                return None
        
        except Exception as e:
            logger.error(f"Error classifying trial {trial_data.get('nct_id')}: {e}")
            return None
    
    def update_trial_classification(self, nct_id: str, success: bool, confidence: float, reasoning: str):
        """
        Update trial classification in database
        
        Args:
            nct_id: Trial NCT ID
            success: Whether trial was successful
            confidence: Confidence score (0-1)
            reasoning: Explanation for classification
        """
        try:
            with db.get_cursor() as cursor:
                cursor.execute("""
                    UPDATE trials
                    SET success = %s,
                        success_confidence = %s,
                        success_reasoning = %s,
                        classified_at = NOW()
                    WHERE nct_id = %s
                """, (success, confidence, reasoning, nct_id))
            
            logger.info(f"Updated classification for {nct_id}: success={success}, confidence={confidence:.2f}")
        
        except Exception as e:
            logger.error(f"Error updating classification for {nct_id}: {e}")
    
    def classify_batch(
        self,
        batch_size: int = 100,
        min_confidence: float = 0.0,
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
                SELECT 
                    t.nct_id,
                    t.title,
                    t.phase,
                    t.status,
                    ARRAY_AGG(DISTINCT tc.condition_name) as conditions,
                    ARRAY_AGG(DISTINCT ti.intervention_name) as intervention_names,
                    ARRAY_AGG(DISTINCT to_primary.measure) as primary_outcome_measures
                FROM trials t
                LEFT JOIN trial_conditions tc ON t.nct_id = tc.nct_id
                LEFT JOIN trial_interventions ti ON t.nct_id = ti.nct_id
                LEFT JOIN trial_outcomes to_primary ON t.nct_id = to_primary.nct_id AND to_primary.outcome_type = 'primary'
                WHERE t.success IS NULL
                    AND t.has_results = TRUE
                GROUP BY t.nct_id, t.title, t.phase, t.status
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
            # Prepare trial data
            trial_data = {
                'nct_id': trial['nct_id'],
                'title': trial['title'],
                'phase': trial['phase'],
                'status': trial['status'],
                'conditions': [c for c in trial.get('conditions', []) if c],
                'interventions': [{'name': i} for i in trial.get('intervention_names', []) if i],
                'primary_outcomes': [{'measure': m} for m in trial.get('primary_outcome_measures', []) if m]
            }
            
            # Classify
            result = self.classify_trial(trial_data)
            
            if result:
                success, confidence, reasoning = result
                
                # Only save if confidence meets threshold
                if confidence >= min_confidence:
                    self.update_trial_classification(
                        trial['nct_id'],
                        success,
                        confidence,
                        reasoning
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
        
        logger.info(f"Classification complete: {successful_count} successful, {failed_count} failed, {error_count} errors")


if __name__ == "__main__":
    # Example usage
    classifier = ClaudeClassifier()
    
    # Classify 100 trials with 1 second delay between calls
    classifier.classify_batch(
        batch_size=100,
        min_confidence=0.7,
        sleep_seconds=1.0
    )
