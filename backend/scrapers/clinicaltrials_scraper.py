"""
ClinicalTrials.gov API Scraper
Fetches trial data from ClinicalTrials.gov API and stores in PostgreSQL
"""
import requests
import time
from datetime import datetime
from typing import Dict, List, Optional
from tqdm import tqdm
import logging

from database import db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ClinicalTrialsScraper:
    """Scrapes clinical trial data from ClinicalTrials.gov API"""
    
    BASE_URL = "https://clinicaltrials.gov/api/v2/studies"
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'TrialIQ/1.0 (Research Project)'
        })
    
    def search_trials(
        self,
        query: Optional[str] = None,
        condition: Optional[str] = None,
        phase: Optional[List[str]] = None,
        status: Optional[List[str]] = None,
        page_size: int = 100,
        max_trials: Optional[int] = None
    ) -> List[str]:
        """
        Search for trials and return list of NCT IDs
        
        Args:
            query: General search query
            condition: Medical condition (e.g., "diabetes")
            phase: List of phases (e.g., ["PHASE2", "PHASE3"])
            status: List of statuses (e.g., ["COMPLETED"])
            page_size: Results per page (max 100)
            max_trials: Maximum number of trials to fetch
        
        Returns:
            List of NCT IDs
        """
        params = {
            'format': 'json',
            'pageSize': min(page_size, 100)
        }
        
        # Build query filter
        filters = []
        if query:
            filters.append(f'SEARCH[BasicSearch]{query}')
        if condition:
            filters.append(f'AREA[ConditionSearch]{condition}')
        if phase:
            phase_filter = ' OR '.join(phase)
            filters.append(f'AREA[Phase]({phase_filter})')
        if status:
            status_filter = ' OR '.join(status)
            filters.append(f'AREA[OverallStatus]({status_filter})')
        
        if filters:
            params['query.cond'] = ' AND '.join(filters)
        
        nct_ids = []
        page_token = None
        
        while True:
            if page_token:
                params['pageToken'] = page_token
            
            try:
                response = self.session.get(self.BASE_URL, params=params, timeout=30)
                response.raise_for_status()
                data = response.json()
                
                # Extract NCT IDs from current page
                studies = data.get('studies', [])
                for study in studies:
                    nct_id = study.get('protocolSection', {}).get('identificationModule', {}).get('nctId')
                    if nct_id:
                        nct_ids.append(nct_id)
                        if max_trials and len(nct_ids) >= max_trials:
                            return nct_ids[:max_trials]
                
                # Check for next page
                page_token = data.get('nextPageToken')
                if not page_token:
                    break
                
                time.sleep(0.5)  # Rate limiting
                
            except Exception as e:
                logger.error(f"Error fetching trials: {e}")
                break
        
        return nct_ids
    
    def fetch_trial_details(self, nct_id: str) -> Optional[Dict]:
        """
        Fetch detailed information for a single trial
        
        Args:
            nct_id: NCT identifier (e.g., "NCT02847291")
        
        Returns:
            Dictionary with trial details or None if error
        """
        url = f"{self.BASE_URL}/{nct_id}"
        params = {'format': 'json'}
        
        try:
            response = self.session.get(url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            # Parse the nested JSON structure
            protocol = data.get('protocolSection', {})
            results = data.get('resultsSection', {})
            
            return self._parse_trial_data(nct_id, protocol, results)
            
        except Exception as e:
            logger.error(f"Error fetching trial {nct_id}: {e}")
            return None
    
    def _parse_trial_data(self, nct_id: str, protocol: Dict, results: Dict) -> Dict:
        """Parse trial data from API response"""
        
        # Identification
        ident = protocol.get('identificationModule', {})
        
        # Status
        status_module = protocol.get('statusModule', {})
        
        # Design
        design = protocol.get('designModule', {})
        
        # Eligibility
        eligibility = protocol.get('eligibilityModule', {})
        
        # Conditions
        conditions_module = protocol.get('conditionsModule', {})
        
        # Interventions
        interventions_module = protocol.get('armsInterventionsModule', {})
        
        # Outcomes
        outcomes_module = protocol.get('outcomesModule', {})
        
        # Parse dates
        def parse_date(date_str):
            if not date_str:
                return None
            try:
                # ClinicalTrials.gov uses various date formats
                for fmt in ['%Y-%m-%d', '%B %Y', '%Y']:
                    try:
                        return datetime.strptime(date_str, fmt).date()
                    except:
                        continue
                return None
            except:
                return None
        
        trial_data = {
            'nct_id': nct_id,
            'title': ident.get('officialTitle') or ident.get('briefTitle', ''),
            'status': status_module.get('overallStatus'),
            'phase': design.get('phases', [None])[0] if design.get('phases') else None,
            'enrollment': eligibility.get('maximumAge'),  # This might need adjustment
            'start_date': parse_date(status_module.get('startDateStruct', {}).get('date')),
            'completion_date': parse_date(status_module.get('completionDateStruct', {}).get('date')),
            'study_type': design.get('studyType'),
            'has_results': results is not None and len(results) > 0,
            'conditions': conditions_module.get('conditions', []),
            'interventions': interventions_module.get('interventions', []),
            'primary_outcomes': outcomes_module.get('primaryOutcomes', []),
            'secondary_outcomes': outcomes_module.get('secondaryOutcomes', [])
        }
        
        return trial_data
    
    def save_trial_to_db(self, trial_data: Dict):
        """
        Save trial data to database
        
        Args:
            trial_data: Parsed trial data dictionary
        """
        try:
            # Insert main trial record
            with db.get_cursor() as cursor:
                cursor.execute("""
                    INSERT INTO trials (
                        nct_id, title, status, phase, enrollment,
                        start_date, completion_date, study_type, has_results
                    ) VALUES (
                        %(nct_id)s, %(title)s, %(status)s, %(phase)s, %(enrollment)s,
                        %(start_date)s, %(completion_date)s, %(study_type)s, %(has_results)s
                    )
                    ON CONFLICT (nct_id) DO UPDATE SET
                        title = EXCLUDED.title,
                        status = EXCLUDED.status,
                        phase = EXCLUDED.phase,
                        enrollment = EXCLUDED.enrollment,
                        start_date = EXCLUDED.start_date,
                        completion_date = EXCLUDED.completion_date,
                        study_type = EXCLUDED.study_type,
                        has_results = EXCLUDED.has_results,
                        updated_at = NOW()
                """, trial_data)
                
                # Insert conditions
                if trial_data.get('conditions'):
                    for idx, condition in enumerate(trial_data['conditions']):
                        cursor.execute("""
                            INSERT INTO trial_conditions (nct_id, condition_name, is_primary)
                            VALUES (%s, %s, %s)
                            ON CONFLICT DO NOTHING
                        """, (trial_data['nct_id'], condition, idx == 0))
                
                # Insert interventions
                if trial_data.get('interventions'):
                    for intervention in trial_data['interventions']:
                        cursor.execute("""
                            INSERT INTO trial_interventions (
                                nct_id, intervention_type, intervention_name, description
                            ) VALUES (%s, %s, %s, %s)
                            ON CONFLICT DO NOTHING
                        """, (
                            trial_data['nct_id'],
                            intervention.get('type'),
                            intervention.get('name'),
                            intervention.get('description')
                        ))
                
                # Insert outcomes
                for outcome in trial_data.get('primary_outcomes', []):
                    cursor.execute("""
                        INSERT INTO trial_outcomes (
                            nct_id, outcome_type, measure, time_frame, description
                        ) VALUES (%s, %s, %s, %s, %s)
                        ON CONFLICT DO NOTHING
                    """, (
                        trial_data['nct_id'],
                        'primary',
                        outcome.get('measure'),
                        outcome.get('timeFrame'),
                        outcome.get('description')
                    ))
                
                for outcome in trial_data.get('secondary_outcomes', []):
                    cursor.execute("""
                        INSERT INTO trial_outcomes (
                            nct_id, outcome_type, measure, time_frame, description
                        ) VALUES (%s, %s, %s, %s, %s)
                        ON CONFLICT DO NOTHING
                    """, (
                        trial_data['nct_id'],
                        'secondary',
                        outcome.get('measure'),
                        outcome.get('timeFrame'),
                        outcome.get('description')
                    ))
            
            logger.info(f"Saved trial {trial_data['nct_id']} to database")
            
        except Exception as e:
            logger.error(f"Error saving trial {trial_data.get('nct_id')}: {e}")
    
    def scrape_and_save(
        self,
        condition: str,
        phase: Optional[List[str]] = None,
        max_trials: int = 1000
    ):
        """
        Search for trials and save to database
        
        Args:
            condition: Medical condition to search for
            phase: List of trial phases
            max_trials: Maximum number of trials to scrape
        """
        logger.info(f"Searching for {condition} trials...")
        
        # Search for trials
        nct_ids = self.search_trials(
            condition=condition,
            phase=phase,
            status=['COMPLETED'],
            max_trials=max_trials
        )
        
        logger.info(f"Found {len(nct_ids)} trials. Fetching details...")
        
        # Fetch and save each trial
        for nct_id in tqdm(nct_ids, desc="Scraping trials"):
            trial_data = self.fetch_trial_details(nct_id)
            if trial_data:
                self.save_trial_to_db(trial_data)
            time.sleep(0.5)  # Rate limiting
        
        logger.info(f"Completed scraping {len(nct_ids)} trials")


if __name__ == "__main__":
    # Example usage
    scraper = ClinicalTrialsScraper()
    
    # Scrape diabetes trials
    scraper.scrape_and_save(
        condition="diabetes",
        phase=["PHASE2", "PHASE3"],
        max_trials=100
    )
