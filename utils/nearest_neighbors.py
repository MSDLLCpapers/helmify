import re
import requests
import numpy as np
import pandas as pd
from rdkit import Chem, DataStructs
from rdkit.Chem import rdFingerprintGenerator
from config import MONOMER_DATABASE,SUBSTITUENT_DICTIONARY, NUM_LLM_EXAMPLES
from io import StringIO
import json
import os
import logging
from typing import List, Dict, Optional, Union, Any

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def get_monomer_db(drop_dups: bool = False) -> pd.DataFrame:
    """
    Retrieve monomer database for nearest neighbor analysis.

    Args:
        drop_dups: Whether to remove duplicate records and filter non-peptide monomers.
                  When True, excludes CHEM and RNA polymer types to focus on peptide
                  monomers relevant for amino acid HELM naming research.

    """
    filepath = MONOMER_DATABASE
    df = pd.read_csv(filepath)
    return df


def _smiles_to_mols(smiles: List[Optional[str]]) -> List[Optional[Chem.Mol]]:
    """
    Convert SMILES strings to RDKit molecule objects with R-group standardization.

    Args:
        smiles: List of SMILES strings, potentially containing None values or invalid SMILES.
               R-groups should be in format R1, R2, etc. for proper standardization.

        The function prints "None" for debugging when None values are encountered,
        which may be removed in production versions.

    """
    mols = []
    # Replace the "Rx" where x is an integer to "*" for each smiles
    replaced_smiles = [
        re.sub("R\d+", "*", each_smiles) if isinstance(each_smiles, str) else None
        for each_smiles in smiles
    ]

    for each_smiles in replaced_smiles:
        if each_smiles is None:
            print("None")
            mols.append(None)
        else:
            mols.append(Chem.MolFromSmiles(each_smiles))

    return mols


def find_mono_nns_from_smiles(
    flag: str,
    smiles: Union[str, List[str]],
    mono_df: pd.DataFrame,
    k: int = 10,
    fp_type: str = "rdkit",
    return_tc: bool = False
) -> pd.DataFrame:
    """
    Find k nearest neighbors for query molecules database using molecular fingerprints.

    Args:
        flag: Database search mode determining which SMILES column to use:
             - "full": Search complete monomer structures (complete_smiles column)
             - "unk": Search substituent dictionary (smiles column for unknown fragments)
        smiles: Query molecule(s) as SMILES string(s). Can be single string or list.
               R-groups should be in standard format (R1, R2, etc.).
        mono_df: Monomer database DataFrame containing reference molecules
                       and their metadata (symbols, names, smiles).
        k: Number of nearest neighbors to return. Must be >= 1 and < database size.
          Default 10 provides sufficient context for LLM few-shot learning.
        fp_type: Fingerprint algorithm for similarity calculation:
                - "rdkit": RDKit fingerprints (default, efficient for general similarity)
                - "morgan"/"ecfp": Morgan fingerprints (ECFP-like, better for substructures)
        return_tc: Whether to include Tanimoto coefficients in output DataFrame.
                  Useful for similarity threshold analysis and debugging.

    """
    if k < 1 or k >= len(mono_df):
        raise ValueError("k is the number of nearest monomers and must be >= 1 and < total # of monomers in DB. ")
    if not isinstance(smiles, list):
        smiles = [smiles]

    # Get a list of mono monos to generate fps
    if flag == "full":
        mono_monos_smiles = mono_df["complete_smiles"].to_list() 
    elif flag == "unk":
        mono_monos_smiles = mono_df["smiles"].to_list()

    # Convert the smiles to rdkit mol objects
    mono_monos_mols = _smiles_to_mols(mono_monos_smiles)
    mono_mols = _smiles_to_mols(smiles)

    # Generate the fingerprints for the mols
    logger.info("Generating fingerprints for mono monomers")
    if "rdk" in fp_type.lower():
        mfpgen = rdFingerprintGenerator.GetRDKitFPGenerator()
    elif "morgan" in fp_type.lower() or "ecfp" in fp_type.lower():
        mfpgen = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=1024)

    mono_monos_fps = [
        mfpgen.GetFingerprint(x) if x is not None
        else mfpgen.GetFingerprint(Chem.MolFromSmiles("*"))
        for x in mono_monos_mols
    ]
    logger.info("Fingerprints generated for mono monomers")
    monos_fps = [
        mfpgen.GetFingerprint(x) if x is not None
        else mfpgen.GetFingerprint(Chem.MolFromSmiles("*"))
        for x in mono_mols
    ]
    logger.info("Fingerprints generated for input monomers")

    if flag == "full":
        mono_col_list = ['symbol', 'complete_smiles']
    elif flag == "unk":
        mono_col_list = ['symbol', 'name', 'smiles']
    mono_part = mono_df[mono_col_list]

    # Find the nearest neighbors for each input and save to result_list
    result_list = []
    for i, item in enumerate(monos_fps):
        logger.info("Processing SMILES %d/%d", i+1, len(monos_fps))
        # Each result row as a list
        each_row = [smiles[i], ]

        # For monomers failed to convert to RDKit mols:
        if mono_mols[i] is None:
            each_row.extend(["Failed to convert input structure to an RDKit molecule.", ] *
                           (k * (len(mono_col_list) + 1)))
            result_list.append(each_row)
            continue

        # if mono_mols[i] is None:
        #    each_row.append("Failed to convert input structure to RDKit molecule.")
        #    each_row.extend([np.nan,] * (k*len(mono_col_list) - 1))
        #    result_list.append(each_row)
        #    continue

        # Find the nearest neighbor
        bulk_tc = DataStructs.BulkTanimotoSimilarity(item, mono_monos_fps)
        argsort = np.argsort(bulk_tc)
        # print(i, chem_monos_smiles.iloc[i], nearest_i, bulk_tc[nearest_i], *mono_part.iloc[nearest_i].tolist())

        for ik in range(1, k+1):
            # K nearest neighbors:
            each_row.extend([
                bulk_tc[argsort[-ik]], *mono_part.iloc[argsort[-ik]].tolist(),
            ])
        result_list.append(each_row)

    # Convert the result list to a df
    result_columns = ["SMILES"]
    for ik in range(1, k+1):
        result_columns += [f"#{ik}_NNinMonomerDB_Tanimoto"]
        result_columns += [f"#{ik}_NNinMonomerDB_{each_col}" for each_col in mono_col_list]
    result_df = pd.DataFrame(result_list, columns=result_columns)

    if not return_tc:
        result_df = result_df.drop(columns=[f"#{ik}_NNinMonomerDB_Tanimoto" for ik in range(1, k+1)])

    logger.info("find_mono_nns_from_smiles completed")
    return result_df


def find_mono_nns_from_json(
    flag: str,
    input_json: str,
    k: int = 10,
    fp_type: str = "rdkit",
    return_tc: bool = False
) -> pd.DataFrame:
    """
    Wrapper function for finding nearest neighbors with JSON input format and database loading.

    Args:
        flag: Database selection and search mode:
             - "full": Load complete monomer database for full LLM naming
             - "unk": Load substituent dictionary from S3 for hybrid methodology
        input_json: JSON string containing SMILES data in pandas Series format.
                   Expected format: pandas Series.to_json() output with SMILES strings.
        k: Number of nearest neighbors to return (default 10 for LLM few-shot learning).
        fp_type: Molecular fingerprint algorithm ("rdkit" or "morgan"/"ecfp").
        return_tc: Whether to include Tanimoto coefficients in output.

    """
    logger.info("Starting find_mono_nns_from_json with flag: %s", flag)
    if flag == "full":
        monomer_database_df = get_monomer_db(drop_dups=True)
    elif flag == "unk":
        data = pd.read_csv(SUBSTITUENT_DICTIONARY)
        monomer_database_df = pd.DataFrame(data).drop_duplicates()

    series_tobenamed = pd.read_json(input_json, orient="index", typ='series')

    # List -> DF.
    result_df = find_mono_nns_from_smiles(flag, series_tobenamed.to_list(), monomer_database_df, k, fp_type=fp_type, return_tc=return_tc)

    return result_df


def get_nn(flag: str, smiles: str) -> List[Dict[str, Any]]:
    """
    High-level interface for nearest neighbor search in HELM naming research methodology.

    Args:
        flag: Database and analysis mode selection:
             - "full": Search complete  monomer database for full LLM naming 
             - "unk": Search substituent dictionary for hybrid methodology unknown fragments 
        smiles: SMILES string of the molecule/fragment to find neighbors for.
               Should be a valid SMILES representation. For "unk" flag, typically
               represents an unknown substituent identified by zone-based analysis.

    """
    logger.info("Starting get_nn with flag: %s, smiles: %s", flag, smiles)
    # read input data
    smiles = [smiles]
    input_df = pd.DataFrame(smiles, columns=["SMILES"])
    # print(input_df.head)

    # convert to json
    input_json = input_df["SMILES"].to_json()

    # find nearest neighbors in db
    logger.info("Calling find_mono_nns_from_json")
    result_df = find_mono_nns_from_json(flag, input_json, k=NUM_LLM_EXAMPLES, fp_type="rdkit", return_tc=True)

    # get results as list
    logger.info("get_nn completed")
    return result_df.to_dict(orient='records')



