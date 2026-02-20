import json
import pandas as pd
import numpy as np
import re
import logging
from typing import Tuple, Optional, Union, List, Dict, Any

logger = logging.getLogger(__name__)


def _extract_from_malformed(entry: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Extract HELM name and explanation from malformed LLM response text using regex patterns.

    Args:
        entry: Raw text string from LLM response that failed JSON parsing.
              May contain various text formats including markdown, natural language,
              or malformed JSON-like structures. Non-string inputs are handled gracefully.
    """
    if not isinstance(entry, str):
        return None, None

    s = entry.strip()
    # Remove markdown fences
    s = re.sub(r"```.*?```", lambda m: m.group(0).replace('```', ''), s, flags=re.S)

    # Try simple regex: Potential Name: X; Explanation: Y
    m_name = re.search(r"Potential\s*Name\s*[:=]\s*[\"']?([^;\n\"]+)[\"']?", s, flags=re.I)
    m_expl = re.search(r"Explanation\s*[:=]\s*[\"']?(.+)$", s, flags=re.I)
    name = m_name.group(1).strip() if m_name else None
    expl = m_expl.group(1).strip() if m_expl else None

    if name or expl:
        return name, expl

    # As a fallback, try to extract quoted values or key-like pairs
    # e.g., {Potential Name: BAD-HELM, Explanation: Something}
    m_pairs = re.findall(r"\bPotential\s*Name\b\s*[:=]\s*['\"]?([^,'\"}]+)['\"]?", s, flags=re.I)
    if m_pairs:
        name = m_pairs[0].strip()
    m_pairs2 = re.findall(r"\bExplanation\b\s*[:=]\s*['\"]?([^,'\"}]+)['\"]?", s, flags=re.I)
    if m_pairs2:
        expl = m_pairs2[0].strip()

    return name, expl


def postprocess(
    test_data_df: pd.DataFrame,
    gpt_full_output: Union[pd.Series, List[Tuple[Any, Any, Any]], Any]
) -> pd.DataFrame:
    """
    Process and structure LLM outputs into standardized DataFrame format for research analysis.
    Args:
        test_data_df: DataFrame containing input molecular data with columns:
                     - 'smiles': SMILES representations of input molecules
                     - 'name': IUPAC names of input molecules
                     Used to preserve input context in final results.
        gpt_full_output: LLM output data in various possible formats:
                        - pandas Series of tuples (gpt_message, prompt, nn_output)
                        - List of tuples with same structure
                        - pandas DataFrame that can be converted via JSON
                        - Other pandas objects with to_json() method
    """

    # Normalize gpt_full_output into a list of tuples: (gpt_message, prompt, nn_output)
    outputs = None
    if isinstance(gpt_full_output, (pd.Series, list, tuple, pd.DataFrame)):
        try:
            # If Series or list-like where each element is already a tuple
            outputs = list(gpt_full_output)
        except Exception:
            outputs = None

    if outputs is None:
        # Fallback to the previous JSON roundtrip path
        try:
            j = json.loads(gpt_full_output.to_json())
            all_output_df = pd.DataFrame(j).transpose()
            all_output_df.columns = ['GPT Message', 'Prompt', 'NN Output']
            outputs = list(all_output_df.apply(lambda r: (r['GPT Message'], r['Prompt'], r['NN Output']), axis=1))
        except Exception as e:
            logger.info(f"Unable to normalize gpt_full_output: {e}")
            outputs = []

    # Extract message contents and prompts
    messages = []
    prompts = []
    for out in outputs:
        try:
            gpt_message = out[0]
            # Extract content safely
            content = None
            if isinstance(gpt_message, dict):
                # Typical OpenAI shape
                try:
                    content = gpt_message['choices'][0]['message']['content']
                except Exception:
                    # If structure differs, stringify
                    content = json.dumps(gpt_message)
            else:
                content = str(gpt_message)
        except Exception:
            content = ""

        try:
            prompt_obj = out[1]
            if isinstance(prompt_obj, (list, tuple)) and len(prompt_obj) > 1 and isinstance(prompt_obj[1], dict):
                prompt_text = prompt_obj[1].get('content', '')
            elif isinstance(prompt_obj, dict):
                prompt_text = prompt_obj.get('content', '')
            else:
                prompt_text = str(prompt_obj)
        except Exception:
            prompt_text = ""

        messages.append(content)
        prompts.append(prompt_text)

    # Build the result DataFrame with correct indices
    result_df = pd.DataFrame(
        {
            'Potential HELM': [np.nan] * len(messages),
            'Explanation': [np.nan] * len(messages),
            'Prompt': prompts,
            'Input SMILE': test_data_df['smiles'] if 'smiles' in test_data_df.columns else [np.nan] * len(messages),
            'Input Long Name': test_data_df['name'] if 'name' in test_data_df.columns else [np.nan] * len(messages),
        }
    )

    # Parse each message
    for i, entry in enumerate(messages):
        parsed_name = None
        parsed_expl = None
        # Try JSON parse first
        try:
            if isinstance(entry, str):
                entry_str = entry.strip()
                # Remove code fences if present
                entry_json_candidate = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", entry_str, flags=re.I)
                parsed = json.loads(entry_json_candidate)
            else:
                parsed = entry

            if isinstance(parsed, dict):
                parsed_name = parsed.get('Potential Name') or parsed.get('PotentialName') or parsed.get('Potential_HELM') or parsed.get('Potential_Name')
                parsed_expl = parsed.get('Explanation')
        except Exception:
            parsed = None

        if parsed_name is None and parsed_expl is None:
            # Attempt to extract from malformed text
            name2, expl2 = _extract_from_malformed(entry)
            parsed_name = parsed_name or name2
            parsed_expl = parsed_expl or expl2

        # Final assignment if found
        if parsed_name is not None:
            result_df.at[i, 'Potential HELM'] = parsed_name
        if parsed_expl is not None:
            result_df.at[i, 'Explanation'] = parsed_expl

    return result_df
