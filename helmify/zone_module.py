import re
import json
import requests
from typing import Dict, List, Union

from rdkit import Chem
from utils.tools import smiles_to_mol_block
from config import ZONE_URL



def zone_main(smiles: str) -> Dict[str, Union[int, str, List[str], Dict[str, str], None]]:
    """
    Execute zone-based HELM naming using external web service with structural decomposition.

    """
    web_service_url = ZONE_URL

    mol_format = smiles_to_mol_block(smiles)
    mol_query = {"input_sdf": mol_format}
    mol_query_json = json.dumps(mol_query)

    try:
        response = requests.post(web_service_url, data=mol_query_json)

        # Parse the output of the zone-based namer
        status_code = response.status_code
        encoding = response.encoding
        headers = response.headers['content-type']
        response_text = response.text

        original_name = re.search('(?<=ORIGINALNAME).*?(?=NSTRING)', response_text).group(0)
        n_string = re.search('(?<=NSTRING).*?(?=ALPHACARBONSTRING)', response_text).group(0)
        alpha_carbon_string = re.search('(?<=ALPHACARBONSTRING).*?(?=BETACARBONSTRING)', response_text).group(0)
        beta_carbon_string = re.search('(?<=BETACARBONSTRING).*?(?=CHIRALITY)', response_text).group(0)
        chirality = re.search('(?<=CHIRALITY).*?(?=RESIDUETYPE)', response_text).group(0)
        residue_type = re.search('(?<=RESIDUETYPE).*?(?=OTHERSTRING)', response_text).group(0)
        other_string = re.search('(?<=OTHERSTRING).*?(?=FINALNAME)', response_text).group(0)
        final_name = re.search('(?<=FINALNAME).*', response_text).group(0)
        final_name = re.sub('\^', '', final_name)

        # Find all unknown labels
        try:
            unknown_labels = re.findall(r'(?<=<SOURCE> \()\d+(?:_\d+)*(?=\))', response_text)
        except Exception as e:
            unknown_labels = None

        # Use unknown labels to find the corresponding connection tables
        if unknown_labels:
            unknown_ctabs = {}

            for unknown_label in unknown_labels:
                ctab_regex = f'{unknown_label}([\s\S]*?)\$\$\$\$'
                unknown_ctab_match = re.search(ctab_regex, response_text)
                unknown_ctab = unknown_ctab_match.group(0) if unknown_ctab_match else None
                unknown_tag = re.search(r'(?<=\n)UNK\d+(?=\n)', unknown_ctab).group(0)
                unknown_ctabs[unknown_tag] = unknown_ctab  # Use UNK\d+ as the tag instead of the unknown label

        if not unknown_labels:
            unknown_ctabs = None

    except Exception as e:
        raise Exception(f"Encountered error running the zone-based namer: {e}")

    return {
        'status_code': status_code,
        'encoding': encoding,
        'headers': headers,
        'response_text': response_text,
        'original_name': original_name,
        'n_string': n_string,
        'alpha_carbon_string': alpha_carbon_string,
        'beta_carbon_string': beta_carbon_string,
        'chirality': chirality,
        'residue_type': residue_type,
        'other_string': other_string,
        'final_name': final_name,
        'unknown_label': unknown_labels,
        'unknown_ctab': unknown_ctabs
    }
