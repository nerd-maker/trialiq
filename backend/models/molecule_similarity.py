"""
Molecule Similarity Engine
Finds similar molecules using Tanimoto similarity on Morgan fingerprints
"""
import numpy as np
from typing import List, Dict, Tuple, Optional
import logging
from rdkit import Chem, DataStructs
from rdkit.Chem import AllChem

from database.connection import db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class MoleculeSimilarityEngine:
    """Finds similar molecules and related trials"""
    
    def __init__(self):
        """Initialize similarity engine"""
        pass
    
    def compute_fingerprint(self, smiles: str):
        """
        Compute Morgan fingerprint from SMILES
        
        Args:
            smiles: SMILES string
        
        Returns:
            RDKit fingerprint object or None
        """
        try:
            mol = Chem.MolFromSmiles(smiles)
            if mol is None:
                return None
            
            fp = AllChem.GetMorganFingerprintAsBitVect(mol, radius=2, nBits=2048)
            return fp
        
        except Exception as e:
            logger.error(f"Error computing fingerprint: {e}")
            return None
    
    def find_similar_molecules(
        self,
        query_smiles: str,
        top_k: int = 50,
        min_similarity: float = 0.6
    ) -> List[Tuple[int, str, float]]:
        """
        Find similar molecules using Tanimoto similarity
        
        Args:
            query_smiles: Query molecule SMILES
            top_k: Number of results to return
            min_similarity: Minimum similarity threshold
        
        Returns:
            List of (molecule_id, smiles, similarity_score) tuples
        """
        query_fp = self.compute_fingerprint(query_smiles)
        
        if query_fp is None:
            logger.error("Invalid query SMILES")
            return []
        
        # Get all molecules from database
        with db.get_cursor() as cursor:
            cursor.execute("""
                SELECT id, smiles, fingerprint
                FROM molecules
                WHERE fingerprint IS NOT NULL
            """)
            
            molecules = cursor.fetchall()
        
        logger.info(f"Comparing against {len(molecules)} molecules...")
        
        # Calculate similarities
        similarities = []
        
        for mol in molecules:
            try:
                # Convert fingerprint back to RDKit object
                fp_bits = mol['fingerprint'].decode() if isinstance(mol['fingerprint'], bytes) else mol['fingerprint']
                db_fp = DataStructs.CreateFromBitString(fp_bits)
                
                # Calculate Tanimoto similarity
                similarity = DataStructs.TanimotoSimilarity(query_fp, db_fp)
                
                if similarity >= min_similarity:
                    similarities.append((mol['id'], mol['smiles'], similarity))
            
            except Exception as e:
                logger.error(f"Error calculating similarity for molecule {mol['id']}: {e}")
        
        # Sort by similarity (descending) and return top k
        similarities.sort(key=lambda x: x[2], reverse=True)
        
        return similarities[:top_k]
    
    def get_similar_trials(
        self,
        query_smiles: str,
        min_similarity: float = 0.6
    ) -> List[Dict]:
        """
        Find trials with similar molecules
        
        Args:
            query_smiles: Query molecule SMILES
            min_similarity: Minimum similarity threshold
        
        Returns:
            List of trial dicts with similarity scores
        """
        # Find similar molecules
        similar_mols = self.find_similar_molecules(query_smiles, top_k=50, min_similarity=min_similarity)
        
        if not similar_mols:
            logger.info("No similar molecules found")
            return []
        
        # Get molecule IDs
        mol_ids = [mol[0] for mol in similar_mols]
        mol_similarities = {mol[0]: mol[2] for mol in similar_mols}
        
        # Find trials with these molecules
        with db.get_cursor() as cursor:
            cursor.execute("""
                SELECT DISTINCT
                    t.nct_id,
                    t.title,
                    t.phase,
                    t.success,
                    tm.molecule_id
                FROM trials t
                JOIN trial_molecules tm ON t.id = tm.trial_id
                WHERE tm.molecule_id = ANY(%s)
                ORDER BY t.start_date DESC
            """, (mol_ids,))
            
            trials = cursor.fetchall()
        
        # Add similarity scores
        results = []
        for trial in trials:
            results.append({
                'nct_id': trial['nct_id'],
                'title': trial['title'],
                'phase': trial['phase'],
                'success': trial['success'],
                'molecule_similarity': mol_similarities.get(trial['molecule_id'], 0.0)
            })
        
        # Sort by similarity
        results.sort(key=lambda x: x['molecule_similarity'], reverse=True)
        
        logger.info(f"Found {len(results)} trials with similar molecules")
        
        return results


if __name__ == "__main__":
    # Example usage
    engine = MoleculeSimilarityEngine()
    
    # Example: Find trials similar to metformin
    metformin_smiles = "CN(C)C(=N)NC(=N)N"
    
    similar_trials = engine.get_similar_trials(metformin_smiles, min_similarity=0.6)
    
    print(f"\nFound {len(similar_trials)} similar trials:")
    for trial in similar_trials[:10]:
        print(f"  {trial['nct_id']}: {trial['title'][:60]}... (similarity: {trial['molecule_similarity']:.2f})")
