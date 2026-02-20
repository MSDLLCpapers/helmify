import requests
import json
import math
from datetime import datetime
from fastapi import FastAPI
import uvicorn 
import pandas as pd
from tqdm import tqdm
from orchestration import name
from naming_methods import substituent_namer, full_monomer
from typing import List, Dict, Optional, Any
from models import HELMifyRequest
from zone_module import zone_main
import logging

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.tools import *


def _clean_json_values(obj: Any) -> Any:
    """
    Recursively clean JSON objects to ensure they don't contain NaN or infinity values.

    Args:
        obj: Any Python object that may contain invalid float values

    Returns:
        Cleaned object with valid JSON-compliant values
    """
    if isinstance(obj, dict):
        return {key: _clean_json_values(value) for key, value in obj.items()}
    elif isinstance(obj, list):
        return [_clean_json_values(item) for item in obj]
    elif isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            return None  # Replace NaN/inf with None
        return obj
    else:
        return obj


origins = [
    "*"
]

api = FastAPI(
    title="HELM Monomer Generator",
    description='''This is an API for HELM monomer generation''',
    version="1.0.0",
)


@api.get("/helm-api-root")
async def root() -> Dict[str, str]:
    """
    API health check endpoint for HELM naming research service.
    """
    return {"message": "HELM Orchestration API Endpoint Is Accessible"} 


@api.post("/helm-api-name")
async def name_orchestrator(request: HELMifyRequest) -> List[Dict[str, Any]]:
    """
    Main API orchestrator for HELM monomer naming using research methodologies.

    This endpoint accepts structured input with SMILES strings and method flags,
    processes them through the selected naming approaches, and returns comprehensive results.
    Parameters:
    - request: HELMifyRequest object containing:
        - smiles_strings: List of SMILES strings to be named
        - full_llm_flag: Whether to use full LLM naming approach
        - explanation_flag: Whether to include explanations in the output
        - prompt_flag: Whether to include the prompt used for LLM generation
        - zone_flag: Whether to use zone-based naming approach
        - hybrid_flag: Whether to use the hybrid approach combining zone-based and LLM methods        
    """
    df = pd.DataFrame(request.smiles_strings, columns=["smiles"])
    results_df = df['smiles'].apply(
        lambda row: name(
            row,
            full=request.full_llm_flag,
            exp=request.explanation_flag,
            prompt=request.prompt_flag,
            zone=request.zone_flag,
            hybrid=request.hybrid_flag
        )
    ).apply(pd.Series)
    final_df = pd.concat([df, results_df], axis=1)

    # Convert to dict and clean NaN/inf values to ensure JSON compliance
    result_dict = final_df.to_dict(orient="records")
    cleaned_result = _clean_json_values(result_dict)

    return cleaned_result

@api.post("/llm-full-monomer")
async def full_monomer_only(smiles: str):
    """
    This endpoint handles full monomer naming for a single monomer using LLM-based methods and is the main endpoint of this API.
    """
    try:
        result = full_monomer(smiles)
        cleaned_result = _clean_json_values(result)
        return cleaned_result
    except Exception as e:
        return f"Error occurred: {e}"


@api.post("/zone-based")
async def zone_based_naming(smiles: str):
    """
    This endpoint handles zone-based naming using structural decomposition methods. 
    This method is dependent on the implemented method and **will not** run as is in this form.
    """
    try:
        result = zone_main(smiles)
        return result['response_text']
    except Exception as e:
        return f"Error occurred: {e}"


@api.post("/llm-substituent")
async def substituent_only(smiles: str) -> str:
    """
    This endpoint handles substituent-only naming using LLM-based methods.
    It is dependent on the supplied substituent dictionary.
    """
    try:
        result = substituent_namer(smiles, smiles_to_iupac(smiles))
        cleaned_result = _clean_json_values(result)
        return cleaned_result
    except Exception as e:
        return f"Error occurred: {e}"
    


   
