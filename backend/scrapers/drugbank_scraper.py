"""
DrugBank Scraper - Molecule data extraction
Downloads and processes DrugBank open data for molecule structures
"""
import os
import csv
from typing import Optional, List, Dict
import logging
from rdkit import Chem
from rdkit.Chem import AllChem

from database import db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DrugBankScraper:
    """Scrapes and processes DrugBank molecule data"""
    
    def __init__(self):
        """Initialize DrugBank scraper"""
        pass
    
    def compute_fingerprint(self, smiles: str) -> Optional[str]:
        """
        Compute Morgan fingerprint from SMILES
        
        Args:
            smiles: SMILES string
        
        Returns:
            Fingerprint as bit string or None if invalid
        """
        try:
            mol = Chem.MolFromSmiles(smiles)
            if mol is None:
                return None
            
            fp = AllChem.GetMorganFingerprintAsBitVect(mol, radius=2, nBits=2048)
            return fp.ToBitString()
        
        except Exception as e:
            logger.error(f"Error computing fingerprint for {smiles}: {e}")
            return None
    
    def load_drugbank_csv(self, csv_path: str):
        """
        Load DrugBank CSV file and insert into database
        
        Args:
            csv_path: Path to DrugBank "Drug Names and SMILES" CSV file
        
        Expected CSV format:
        DrugBank ID, Name, SMILES, InChI
        """
        if not os.path.exists(csv_path):
            logger.error(f"File not found: {csv_path}")
            return
        
        logger.info(f"Loading DrugBank data from {csv_path}")
        
        count = 0
        errors = 0
        
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            
            for row in reader:
                try:
                    drugbank_id = row.get('DrugBank ID')
                    name = row.get('Name')
                    smiles = row.get('SMILES')
                    inchi = row.get('InChI')
                    
                    if not smiles:
                        continue
                    
                    # Compute fingerprint
                    fingerprint = self.compute_fingerprint(smiles)
                    
                    if not fingerprint:
                        errors += 1
                        continue
                    
                    # Calculate molecular weight
                    mol = Chem.MolFromSmiles(smiles)
                    molecular_weight = Chem.Descriptors.MolWt(mol) if mol else None
                    
                    # Insert into database
                    with db.get_cursor() as cursor:
                        cursor.execute("""
                            INSERT INTO molecules (smiles, inchi, molecular_weight, fingerprint)
                            VALUES (%s, %s, %s, %s)
                            ON CONFLICT (smiles) DO NOTHING
                        """, (smiles, inchi, molecular_weight, fingerprint.encode()))
                    
                    count += 1
                    
                    if count % 1000 == 0:
                        logger.info(f"Loaded {count} molecules...")
                
                except Exception as e:
                    logger.error(f"Error processing row: {e}")
                    errors += 1
        
        logger.info(f"Loaded {count} molecules with {errors} errors")
    
    def link_trials_to_molecules(self):
        """
        Link trials to molecules based on intervention names
        Matches drug names in trial interventions to molecule names
        """
        logger.info("Linking trials to molecules...")
        
        # This is a simplified version - in production you'd want fuzzy matching
        with db.get_cursor() as cursor:
            cursor.execute("""
                SELECT t.id as trial_id, t.interventions, m.id as molecule_id, m.name
                FROM trials t
                CROSS JOIN molecules m
                WHERE t.interventions::text ILIKE '%' || m.name || '%'
            """)
            
            matches = cursor.fetchall()
            
            logger.info(f"Found {len(matches)} trial-molecule matches")
            
            for match in matches:
                try:
                    cursor.execute("""
                        INSERT INTO trial_molecules (trial_id, molecule_id)
                        VALUES (%s, %s)
                        ON CONFLICT DO NOTHING
                    """, (match['trial_id'], match['molecule_id']))
                except Exception as e:
                    logger.error(f"Error linking trial {match['trial_id']}: {e}")
        
        logger.info("Trial-molecule linking complete")


if __name__ == "__main__":
    # Example usage
    scraper = DrugBankScraper()
    
    # Download DrugBank data first from:
    # https://go.drugbank.com/releases/latest#open-data
    # File: "Drug Names and SMILES"
    
    # Then load it:
    # scraper.load_drugbank_csv('data/drugbank_smiles.csv')
    
    # Link to trials:
    # scraper.link_trials_to_molecules()
    
    print("DrugBank scraper ready. Download data and run load_drugbank_csv()")
