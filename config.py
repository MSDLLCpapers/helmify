"""
Configuration file for HELM Monomer Generator Research Project

Environment variables should be set for external service access.
"""

import os
from typing import Optional, Final
from dotenv import load_dotenv

# Load environment variables from local.env file
load_dotenv('helmify/.env')

# Monomer Database - Source of reference monomers for nearest neighbor search for LLM full monomer method
# CSV file with 3 columns: 
# symbol [HELM symbol]
# complete_smiles [SMILE string]
# name [IUPAC name]
MONOMER_DATABASE = os.getenv("MONOMER_DATABASE")

# Substituent Dictionary - Reference substituents for zone-based naming
# Used in hybrid approach when zone-based approach encounters unknown substituents
# CSV file with 3 columns: 
# symbol [HELM symbol]
# smiles [SMILE string]
# name [IUPAC name]
SUBSTITUENT_DICTIONARY = os.getenv("SUBSTITUENT_DICTIONARY")


# =============================================================================
# EXTERNAL SERVICE CONFIGURATION
# =============================================================================

# Zone-based Namer Service - External web service for structural decomposition
# Core component of the zone-based naming methodology
ZONE_URL = os.getenv("ZONE_URL")

# OpenEye License Server - Required for SMILES to IUPAC name conversion
# Used across all naming approaches for chemical structure processing
OE_LICENSE_SERVER = os.getenv("OE_LICENSE_SERVER")

# =============================================================================
# GPT API CONFIGURATION
# =============================================================================

# GPT API Configuration - azure based 
# These parameters may vary per your specific model provider and configurations 
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")  # Must be set in environment
OPENAI_MODEL = os.getenv("OPENAI_MODEL")
OPENAI_API_VERSION = os.getenv("OPENAI_API_VERSION")
OPENAI_API_ROOT = os.getenv("OPENAI_API_ROOT")  

# =============================================================================
# ALGORITHM CONSTANTS (PEP 8: Constants defined at module level)
# =============================================================================

# Nearest Neighbor Configuration
# Number of examples provided to LLM for few-shot learning from monomer database
# This value is used in range(1, NUM_LLM_EXAMPLES + 1) throughout the codebase
# for accessing neighbor data with keys like "#{i}_NNinMonomerDB_symbol"
NUM_LLM_EXAMPLES: Final[int] = 10

# Index bounds for nearest neighbor data access
# Used to generate ranges for accessing database columns: range(NN_START_INDEX, NN_END_INDEX)
NN_START_INDEX: Final[int] = 1  # Database columns start at #1_NNinMonomerDB_*
NN_END_INDEX: Final[int] = NUM_LLM_EXAMPLES + 1  # Exclusive end: range(1, 11)

# LLM Generation Parameters
# Max tokens for LLM requests - chosen to allow complete naming explanation while controlling costs
MAX_TOKENS_LLM: Final[int] = 500

# Default max tokens for standard GPT chat requests (used in orchestration)
DEFAULT_GPT_MAX_TOKENS: Final[int] = 256

# Molecular Fingerprint Configuration
# Fingerprint type for molecular similarity calculation
# RDKit fingerprints chosen for computational efficiency and reasonable accuracy
FINGERPRINT_TYPE: Final[str] = "rdkit"

# Morgan fingerprint parameters for similarity search
# Morgan fingerprint radius=2 and fpSize=1024 are standard in cheminformatics
MORGAN_RADIUS: Final[int] = 2
FINGERPRINT_SIZE: Final[int] = 1024

# =============================================================================
# API TIMEOUT CONSTANTS
# =============================================================================

# HTTP request timeout values (in seconds)
# Different operations require different timeout periods based on expected processing time
API_TIMEOUT_FAST: Final[int] = 60      # For zone-based operations
API_TIMEOUT_LLM: Final[int] = 120      # For LLM operations (longer due to inference time)

# =============================================================================
# DEVELOPMENT/TESTING CONFIGURATION
# =============================================================================
# Enable debug logging for research analysis
DEBUG_MODE = os.getenv("DEBUG", "false").lower() == "true"

# Log level for research tracking
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
