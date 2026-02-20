"""
Pydantic models for HELMify API inputs and outputs.
"""

from pydantic import BaseModel
from typing import List, Optional


class HELMifyRequest(BaseModel):
    """Request model for the main HELM naming API."""
    smiles_strings: List[str]
    full_llm_flag: bool = False
    zone_flag: bool = False
    hybrid_flag: bool = False
    explanation_flag: bool = False
    prompt_flag: bool = False


class LLMOutput(BaseModel):
    """LLM response structure matching the existing format."""
    Potential_Name: str
    Explanation: str