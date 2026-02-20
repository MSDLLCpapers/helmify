import pandas as pd
from tqdm import tqdm
import logging
from typing import List, Dict, Tuple, Any, Union

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.llm_utils.prompts import *
from config import NUM_LLM_EXAMPLES, NN_START_INDEX, NN_END_INDEX
logger = logging.getLogger(__name__)
import re
from rdkit import Chem
from orchestration import llm_naming_wrapper


from zone_module import zone_main
from utils.nearest_neighbors import get_nn
from utils.tools import smiles_to_iupac, ctab_to_smiles

tqdm.pandas()

def substituent_namer(unknown_smiles: str, unknown_iupac: str) -> List[str]:
    """
    Args:
        unknown_smiles: SMILES representation of the unknown substituent.
                       Must be a valid SMILES string.
        unknown_iupac: IUPAC name of the unknown substituent.
                      Used as input context for LLM naming.

    """
    # Find nearest neighbors in substituent dictionary
    nn_search_flag = "unk"  # Flag for substituent database search
    try:
        nearest_neighbors = get_nn(nn_search_flag, unknown_smiles)
    except Exception as e:
        logger.error(f"Error in nearest neighbor search for substituent: {e}")
        return ["Error", f"Nearest neighbor search failed: {e}", ""]

    # Prepare data for LLM naming with nearest neighbor context
    substituent_data = [{
        "name": unknown_iupac,
        "smiles": unknown_smiles,
        "nn_helms": [nearest_neighbors[0][f"#{i}_NNinMonomerDB_symbol"] for i in range(NN_START_INDEX, NN_END_INDEX)],
        "nn_iupacs": [nearest_neighbors[0][f"#{i}_NNinMonomerDB_name"] for i in range(NN_START_INDEX, NN_END_INDEX)]
    }]
   
    try:
        naming_response = llm_naming_wrapper(substituent_data, namer_type="sub")
        if naming_response:
            explanation = naming_response[0]['Explanation']
            proposed_name = naming_response[0]['Potential HELM']
            prompt_used = naming_response[0]['Prompt']
            return [proposed_name, explanation, prompt_used]
        else:
            logger.error("Empty response from LLM naming wrapper")
            return ["Error", "LLM naming returned empty response", ""]

    except Exception as e:
        logger.error(f"Error in substituent LLM naming: {e}")
        return ["Error", f"Substituent naming failed: {e}", ""]


def full_monomer(smiles_string: str) -> List[str]:
    """
    Generate HELM name for complete monomer using LLM approach.

    Args:
        smiles_string: Complete SMILES representation of the monomer.
                      Must be a valid SMILES string representing a complete monomer
                      structure with all atoms and bonds specified.

    """
    try:
        # Search Monomer database for nearest neighbors
        monomerdb_search_flag = "full"
        nearest_neighbors = get_nn(monomerdb_search_flag, smiles_string)

        # Extract IUPAC names and HELM symbols from nearest neighbors
        neighbor_iupacs = [
            smiles_to_iupac(nearest_neighbors[0][f"#{i}_NNinMonomerDB_complete_smiles"])
            for i in range(NN_START_INDEX, NN_END_INDEX)
        ] 
        neighbor_helms = [
            nearest_neighbors[0][f"#{i}_NNinMonomerDB_symbol"]
            for i in range(NN_START_INDEX, NN_END_INDEX)
        ]

        # Prepare input for LLM with nearest neighbor context
        input_monomer_data = [{
            "name": smiles_to_iupac(smiles_string),
            "smiles": smiles_string,
            "nn_helms": neighbor_helms,
            "nn_iupacs": neighbor_iupacs
        }]

        # Apply LLM naming with full monomer methodology
        naming_response = llm_naming_wrapper(input_monomer_data, namer_type="full")
        if naming_response:
            proposed_name = naming_response[0]['Potential HELM']
            explanation = naming_response[0]['Explanation']
            prompt_used = naming_response[0]['Prompt']
            return [proposed_name, explanation, prompt_used]
        else:
            logger.error("Empty response from full monomer LLM naming")
            return ["Error", "Full monomer naming returned empty response", ""]

    except Exception as e:
        import traceback
        logger.error(f"Error in full monomer naming: {e}")
        logger.error(traceback.format_exc())
        raise

def hybrid_namer_function(smiles_string: str) -> List[str]:
    """


    Args:
        smiles_string: SMILES representation of the monomer.
                      Must be a valid SMILES string for structural analysis.

    """
    try:
        # Call external zone-based naming service
        zone_naming_results = zone_main(smiles_string)
        raw_zone_name = zone_naming_results['final_name']

        # Check for unknown substituents requiring LLM naming
        if zone_naming_results['unknown_ctab']:
            logger.info(f"Found unknown substituents in zone-based naming for: {smiles_string}")

            # Convert connection tables to SMILES and IUPAC names
            unknown_ctab_dict = zone_naming_results['unknown_ctab']
            unknown_smiles_dict = {
                label: ctab_to_smiles(ctab)
                for label, ctab in unknown_ctab_dict.items()
            }
            unknown_iupac_dict = {
                label: smiles_to_iupac(smiles)
                for label, smiles in unknown_smiles_dict.items()
            }

            # Clean up IUPAC names (remove sodium artifacts from substituent dictionary)
            unknown_iupac_dict = {
                key: re.sub('sodium', '', value).strip()
                for key, value in unknown_iupac_dict.items()
            }

            # Apply LLM naming to each unknown substituent
            combined_explanations = ""
            combined_prompts = ""
            hybrid_name = raw_zone_name

            for substituent_label, iupac_name in unknown_iupac_dict.items():
                try:
                    substituent_result = substituent_namer(
                        unknown_smiles_dict[substituent_label],
                        iupac_name
                    )

                    if substituent_result[0] != "Error":
                        # Successful LLM naming - substitute into final name
                        combined_explanations += substituent_result[1] + " | "
                        combined_prompts += substituent_result[2] + " | "
                        hybrid_name = hybrid_name.replace(str(substituent_label), substituent_result[0])
                    else:
                        logger.warning(f"LLM naming failed for substituent {substituent_label}: {substituent_result[1]}")

                except Exception as e:
                    logger.error(f"Error in substituent naming for {substituent_label}: {e}")
                    continue

            return [raw_zone_name, hybrid_name, combined_explanations.rstrip(" | "), combined_prompts.rstrip(" | ")]
        else:
            # No unknown substituents - return zone-based result only
            return [raw_zone_name, "", "", ""]

    except Exception as e:
        logger.error(f"Zone-based naming failed for {smiles_string}: {e}")
        return ["Error", "Error in zone-based naming", "", ""]


