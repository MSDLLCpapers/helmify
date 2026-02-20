import pandas as pd
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.llm_utils.llm_interact import gpt_chat
from tqdm import tqdm
import logging

from typing import List, Dict, Tuple, Any, Union
from utils.llm_utils.prompts import *
from config import NUM_LLM_EXAMPLES, DEFAULT_GPT_MAX_TOKENS 
logger = logging.getLogger(__name__)

from rdkit import Chem
from zone_module import zone_main
from utils.nearest_neighbors import get_nn
from postprocess import postprocess



# Set up logging for research tracking
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

def get_prediction_on_row(row: pd.Series, namer_type: str) -> Tuple[Any, Any, pd.DataFrame]:
    """
    Generate LLM prediction for a single monomer using nearest neighbor context.
    Args:
        row: DataFrame row containing monomer data with nearest neighbor information.
             Must contain 'name', 'nn_helms', and 'nn_iupacs' columns.
        namer_type: Type of naming approach. Must be 'full' for complete monomer
                   naming or 'sub' for substituent naming.

    """
    prediction, prompt, nn_result_df = naming(
        full_names=row["name"],
        nn_helms=row["nn_helms"],
        nn_iupacs=row["nn_iupacs"],
        namer_type=namer_type
    )
    return prediction, prompt, nn_result_df

def llm_naming_wrapper(monomer_data: List[Dict[str, Any]], namer_type: str) -> List[Dict[str, str]]:
    """
    Execute LLM-based naming for a batch of monomers.

    Args:
        monomer_data: List of dictionaries containing monomer information and nearest neighbors.
                     Each dictionary must contain:
                     - 'name': IUPAC name of the monomer
                     - 'smiles': SMILES representation
                     - 'nn_helms': List of HELM symbols from nearest neighbors
                     - 'nn_iupacs': List of IUPAC names from nearest neighbors
        namer_type: String indicating naming approach. Must be 'full' for complete
                   monomers or 'sub' for substituents.

    """
    input_df = pd.DataFrame(monomer_data)
    llm_raw_output = input_df.progress_apply(get_prediction_on_row, axis=1, namer_type=namer_type)
    processed_results = postprocess(input_df, llm_raw_output)

    formatted_results = []
    for _, result_row in processed_results.iterrows():
        result_dict = {
            'Potential HELM': result_row['Potential HELM'],
            'Explanation': result_row['Explanation'],
            'Prompt': result_row['Prompt'],
        }
        formatted_results.append(result_dict)
    return formatted_results

def naming(
    full_names: str,
    nn_helms: List[str],
    nn_iupacs: List[str],
    namer_type: str
) -> Tuple[Any, List[Dict[str, str]], pd.DataFrame]:
    """
    Execute LLM-based HELM naming using nearest neighbor few-shot learning.

    Args:
        full_names: IUPAC name of the compound to be named. This serves as the target
                   compound for which LLM will generate a HELM name based on the
                   provided nearest neighbor examples.
        nn_helms: List of HELM symbols from the 10 most similar compounds found by
                 nearest neighbor search. These provide naming pattern examples
                 for few-shot learning. Order must match nn_iupacs.
        nn_iupacs: List of IUPAC names corresponding to nn_helms. These provide
                  structural context for the LLM to understand naming patterns.
                  Must be in same order as nn_helms for correct pairing.
        namer_type: Naming methodology type determining prompt selection:
                   - "full": Complete monomer naming with comprehensive HELM rules
                   - "sub": Substituent naming for hybrid methodology fragments

    """

    helms_columns = {f'#{k}_NNinMonomerDB_helm': v for k, v in enumerate(nn_helms, start=1)}
    iupacs_columns = {f'#{k}_NNinMonomerDB_iupac': v for k, v in enumerate(nn_iupacs, start=1)}

    result_df = pd.DataFrame(columns=[*helms_columns, *iupacs_columns])

    result_df.loc[0] = [*helms_columns.values(), *iupacs_columns.values()]
    # Create prompt and give prompt to GPT, get back the prompt and the output
    gpt_output = result_df.progress_apply(generate_individual_output, result_df=result_df, full_names=full_names, namer_type=namer_type, axis=1)
    system_output = gpt_output[0][0]
    prompt = gpt_output[0][1]

    return system_output, prompt, result_df

def name(input_smiles: str, full: bool = False, exp: bool = False, prompt: bool = False, zone: bool = False, hybrid: bool = False) -> Dict[str, str]:
    """
    Main orchestration function for HELM monomer naming research methodology.

    Args:
        input_smiles: SMILES representation of the monomer to name.
                     Must be a valid SMILES string.
        full: Execute full LLM-based naming approach (Method 2).
              Requires LLM API access and Monomer database.
        exp: Include explanations in output for methods that provide them.
             Applies to LLM-based methods only.
        prompt: Include prompts used in output for reproducibility.
               Applies to LLM-based methods only.
        zone: Execute zone-based naming approach (Method 1).
              Requires zone-based namer web service access.
        hybrid: Apply LLM naming to unknown substituents in zone approach (Method 3).
               Only effective when zone=True. Requires both zone service and LLM API.
    """
    from naming_methods import hybrid_namer_function,full_monomer
    logger.info(f"Starting naming orchestration for SMILES: {input_smiles}")
    logger.info(f"Methods requested - Full LLM: {full}, Zone: {zone}, Hybrid: {hybrid}")

    naming_results: Dict[str, str] = {}

    # Method 2: Full LLM-based naming
    if full:
        logger.info("Executing full LLM naming methodology")
        full_llm_result = full_monomer(input_smiles)

        if full_llm_result and isinstance(full_llm_result, (list, tuple)) and len(full_llm_result) >= 3:
            naming_results['Full LLM'] = full_llm_result[0]
            if exp:
                naming_results['Full LLM Explanation'] = full_llm_result[1]
            if prompt:
                naming_results['Full LLM Prompt'] = full_llm_result[2]
        else:
            logger.error(f"Invalid full LLM result: {full_llm_result}")
            naming_results['Full LLM'] = "Error in full LLM naming"

    # Method 1: Zone-based naming (with optional Method 3: Hybrid approach)
    if zone:
        logger.info("Executing zone-based naming methodology")
        zone_naming_result = hybrid_namer_function(input_smiles)

        if zone_naming_result and isinstance(zone_naming_result, (list, tuple)) and len(zone_naming_result) >= 4:
            # Always include raw zone-based result
            naming_results['Zone'] = zone_naming_result[0]

            # Method 3: Hybrid approach (zone + LLM for unknown substituents)
            if hybrid and zone_naming_result[1]:  # If hybrid name exists
                logger.info("Including hybrid methodology results")
                naming_results["Zone + Partial LLM"] = zone_naming_result[1]

                if exp and zone_naming_result[2]:
                    naming_results['Partial LLM Explanation(s)'] = zone_naming_result[2]
                if prompt and zone_naming_result[3]:
                    naming_results['Partial LLM Prompt(s)'] = zone_naming_result[3]
        else:
            logger.error(f"Invalid zone naming result: {zone_naming_result}")
            naming_results['Zone'] = "Error in zone-based naming"

    logger.info(f"Naming orchestration completed. Results: {list(naming_results.keys())}")
    return naming_results 




def generate_individual_output(
    row: pd.Series,
    result_df: pd.DataFrame,
    full_names: str,
    namer_type: str
) -> Tuple[Any, List[Dict[str, str]]]:
    """
    Args:
        row: Pandas Series representing the current row being processed.
             Contains nearest neighbor data for a single compound. Row name
             serves as index for extracting neighbor information.
        result_df: DataFrame containing nearest neighbor data with columns:
                  - "#{n}_NNinMonomerDB_iupac": IUPAC names of neighbors (n=1-10)
                  - "#{n}_NNinMonomerDB_helm": HELM symbols of neighbors (n=1-10)
                  Used to extract few-shot learning examples.
        full_names: IUPAC name of the target compound to be named by LLM.
                   This is the compound for which HELM name will be generated.
        namer_type: Naming approach determining prompt template selection:
                   - "full": Complete monomer naming methodology
                   - "sub": Substituent naming for hybrid approach

    """

    j = row.name
    symbols = []
    names = []

    nn = NUM_LLM_EXAMPLES 

    names = [result_df["#{}_NNinMonomerDB_iupac".format(i)][j] for i in range(1, nn+1)]
    symbols = [result_df["#{}_NNinMonomerDB_helm".format(i)][j] for i in range(1, nn+1)]

    examples = ""
    # Create a string of the name to the symbol, with a • between entires and -- between name and HELM
    for i in range(0, nn):
        examples = f"{examples}•{names[i]}--{symbols[i]}"

    system_readout, prompt = get_llm_api_output(examples, full_names, namer_type)
    return system_readout, prompt

def get_llm_api_output(
    examples: str,
    full_name: str,
    namer_type: str
) -> Tuple[Any, List[Dict[str, str]]]:
    """
    Generate LLM API output using externalized prompt templates for HELM naming.

    Args:
        examples: Formatted string containing nearest neighbor examples in the format:
                 "name1--symbol1•name2--symbol2•name3--symbol3•..." where names are
                 IUPAC names and symbols are corresponding HELM symbols. Empty string
                 indicates no examples available.
        full_name: IUPAC name of the target compound for which HELM name should be generated.
                  This serves as the main input for LLM naming decision.
        namer_type: Naming methodology determining prompt template selection:
                   - "sub": Use substituent-specific prompt template with specialized rules
                   - "full": Use complete monomer prompt template with comprehensive HELM rules
                   - Other values default to full monomer template

    """
    example_pairs = []
    if examples:
        example_entries = examples.split('•')
        for entry in example_entries:
            if '--' in entry:
                parts = entry.split('--', 1)  # Split only on first occurrence
                if len(parts) == 2:
                    example_pairs.append((parts[0].strip(), parts[1].strip()))

    # Format appropriate prompt based on namer type
    if namer_type == 'sub':
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": substituent_prompt.format(examples=examples, compound_name=full_name)}
            ]
    else:
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": full_monomer_prompt.format(examples=examples, compound_name=full_name)}
]

    # Call GPT API with formatted messages
    system_readout = gpt_chat(messages, max_tokens=DEFAULT_GPT_MAX_TOKENS)

    return system_readout, messages
