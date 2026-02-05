"""
Database connection utilities for TrialIQ
"""
import os
import psycopg2
from psycopg2.extras import RealDictCursor
from contextlib import contextmanager
from typing import Optional
from dotenv import load_dotenv

load_dotenv()


class DatabaseConnection:
    """Manages PostgreSQL database connections"""
    
    def __init__(self, database_url: Optional[str] = None):
        """
        Initialize database connection
        
        Args:
            database_url: PostgreSQL connection string. If None, reads from DATABASE_URL env var
        """
        self.database_url = database_url or os.getenv('DATABASE_URL')
        if not self.database_url:
            raise ValueError("DATABASE_URL not set in environment variables")
    
    @contextmanager
    def get_connection(self):
        """
        Context manager for database connections
        
        Usage:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM trials")
        """
        conn = psycopg2.connect(self.database_url)
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            raise e
        finally:
            conn.close()
    
    @contextmanager
    def get_cursor(self, cursor_factory=RealDictCursor):
        """
        Context manager for database cursors with automatic commit/rollback
        
        Args:
            cursor_factory: Cursor type (default: RealDictCursor for dict-like results)
        
        Usage:
            with db.get_cursor() as cursor:
                cursor.execute("SELECT * FROM trials WHERE phase = %s", ('PHASE2',))
                results = cursor.fetchall()
        """
        with self.get_connection() as conn:
            cursor = conn.cursor(cursor_factory=cursor_factory)
            try:
                yield cursor
            finally:
                cursor.close()
    
    def execute_query(self, query: str, params: tuple = None, fetch: bool = True):
        """
        Execute a single query and return results
        
        Args:
            query: SQL query string
            params: Query parameters (for parameterized queries)
            fetch: Whether to fetch results (False for INSERT/UPDATE/DELETE)
        
        Returns:
            List of dicts if fetch=True, None otherwise
        """
        with self.get_cursor() as cursor:
            cursor.execute(query, params)
            if fetch:
                return cursor.fetchall()
            return None
    
    def execute_many(self, query: str, params_list: list):
        """
        Execute the same query multiple times with different parameters
        
        Args:
            query: SQL query string
            params_list: List of parameter tuples
        
        Example:
            db.execute_many(
                "INSERT INTO trials (nct_id, title) VALUES (%s, %s)",
                [('NCT001', 'Trial 1'), ('NCT002', 'Trial 2')]
            )
        """
        with self.get_cursor() as cursor:
            cursor.executemany(query, params_list)
    
    def test_connection(self) -> bool:
        """
        Test database connection
        
        Returns:
            True if connection successful, False otherwise
        """
        try:
            with self.get_cursor() as cursor:
                cursor.execute("SELECT 1")
                result = cursor.fetchone()
                return result is not None
        except Exception as e:
            print(f"Database connection failed: {e}")
            return False


# Global database instance
db = DatabaseConnection()


def init_database():
    """
    Initialize database with schema
    Should be run once during setup
    """
    schema_path = os.path.join(os.path.dirname(__file__), 'schema.sql')
    
    with open(schema_path, 'r') as f:
        schema_sql = f.read()
    
    with db.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(schema_sql)
        print("Database schema initialized successfully")


if __name__ == "__main__":
    # Test connection
    if db.test_connection():
        print("✓ Database connection successful")
    else:
        print("✗ Database connection failed")
