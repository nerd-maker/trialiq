"""
Scrapers package initialization
"""
from .clinicaltrials_scraper import ClinicalTrialsScraper
from .drugbank_scraper import DrugBankScraper

__all__ = ['ClinicalTrialsScraper', 'DrugBankScraper']
