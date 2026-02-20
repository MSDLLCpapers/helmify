from rdkit import Chem

from openeye import oechem
from openeye import oeiupac
from rdkit.Chem import PandasTools
import re
import ssl
from config import OE_LICENSE_SERVER


# Import oe license from server
oechem.OEAddLicenseFromHttp(OE_LICENSE_SERVER)


def smiles_to_iupac(smiles: str) -> str:
    """
    Convert SMILES string to systematic IUPAC name using OpenEye toolkit.

    Args:
        smiles: SMILES (Simplified Molecular Input Line Entry System) string
               representing the molecular structure. Must be a valid SMILES
               notation that can be parsed by OpenEye toolkit.

    """
    mol = oechem.OEMol()
    oesmiles = oechem.OESmilesToMol(mol, smiles)
    if not oesmiles:
        raise ValueError(f"Invalid SMILES string: {smiles}")

    iupac_name = oeiupac.OECreateIUPACName(mol)
    return iupac_name


def smiles_to_mol_block(smiles: str) -> str:
    """
    Generate MOL block (connection table) from SMILES string for structural data exchange.

    Args:
        smiles: SMILES string representing the molecular structure to convert.
               Must be valid SMILES notation that RDKit can parse successfully.

    """
    mol = Chem.MolFromSmiles(smiles)
    if not mol:
        raise ValueError(f"Invalid SMILES string: {smiles}")

    mol_block = Chem.MolToMolBlock(mol)

    return mol_block

def ctab_to_smiles(ctab: str) -> str:
    """
    Convert connection table (CTAB) format to SMILES string representation.

    Args:
        ctab: Connection table string in MOL file format containing molecular
             structure information. Typically extracted from zone-based namer
             output for unknown molecular fragments. Must contain valid atom
             and bond information in standard CTAB format.

    """

    # Add the version line to the CTAB on line 3 to form a valid mol file otherwsie, you'll get an error
    line_number = 3
    version_text = '  0  0  0  0999 V2000'

    lines = ctab.strip().split('\n')
    lines[line_number] = lines[line_number].rstrip()  # Remove any trailing whitespace
    lines[line_number] += version_text

    # Join the lines back into a single string
    modified_ctab = '\n'.join(lines)

    try:
        mol = Chem.MolFromMolBlock(modified_ctab, sanitize=False, strictParsing=False)

        # Generate the SMILES
        smiles = Chem.MolToSmiles(mol)
        # print("Molecule created successfully.")
    except Exception as e:
        return f"Failed to create molecule from ctab: {e}"

    return smiles


