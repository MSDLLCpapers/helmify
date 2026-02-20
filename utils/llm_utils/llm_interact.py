import requests
import json
import logging
import math
from typing import List, Dict, Any, Optional
from config import (
    OPENAI_API_KEY, OPENAI_API_VERSION, OPENAI_MODEL, OPENAI_API_ROOT,
    DEFAULT_GPT_MAX_TOKENS
)
from helmify.models import LLMOutput
from tenacity import retry, stop_after_attempt, wait_fixed
import openai

logger = logging.getLogger(__name__)

"""
GPT API client for HELM naming research project.

This module provides a simple HTTP-based interface to GPT services for LLM-based naming approaches.
Uses direct HTTP requests instead of OpenAI client library for simplified configuration.
"""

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

def _add_structured_output_request(messages: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """
    Add structured output instructions to the message list.

    Args:
        messages: Original message list

    Returns:
        Modified message list with structured output instructions
    """
    # Add structured output instruction to the last user message
    if messages and messages[-1].get("role") == "user":
        structured_instruction = """

IMPORTANT: Respond with a valid JSON object in exactly this format:
{
  "Potential_Name": "your HELM name here",
  "Explanation": "your explanation here"
}

Do not include any text outside of this JSON object. Ensure the response is valid JSON."""

        messages[-1]["content"] += structured_instruction

    return messages


@retry(stop=stop_after_attempt(2), wait=wait_fixed(5))
def gpt_chat(
    messages: List[Dict[str, str]],
    max_tokens: int = DEFAULT_GPT_MAX_TOKENS,
    api_key: str = None,
    model: str = None,
    **kwargs: Any
) -> Dict[str, Any]:
    """
    Send chat completion request to GPT API using direct HTTP requests.

    Args:
        messages: List of message dictionaries with 'role' and 'content' keys
        max_tokens: Maximum tokens in response (default from config)
        api_key: API key override (uses OPENAI_API_KEY from env if not provided)
        model: Model override (uses OPENAI_MODEL from config if not provided)
        **kwargs: Additional parameters passed to the API

    Returns:
        API response dictionary in OpenAI format
    """
    # Use provided values or fall back to environment configuration


    # api_key_to_use = api_key or OPENAI_API_KEY
    # model_to_use = model or OPENAI_MODEL
    # api_root = OPENAI_API_ROOT
    # api_version = OPENAI_API_VERSION

    # if not api_key_to_use:
    #     raise ValueError("API key must be provided either as parameter or OPENAI_API_KEY environment variable")
    # if not api_root:
    #     raise ValueError("OPENAI_API_ROOT must be set in environment variables")

    # # Add structured output request to messages for explanation functionality
    # messages_with_structure = _add_structured_output_request(messages.copy())

    # # # Build the API URL
    # url = f"{api_root}/{model_to_use}/chat/completions"

    # # # Set headers
    # headers = {
    #     "Content-Type": "application/json",
    #     "X-APIKey": api_key_to_use
    # }

    # # # Set API version parameter
    # params = {"api-version": api_version}

    # # # Build request data
    # data = {
    #     "messages": messages_with_structure,
    #     **kwargs
    # }
    # if max_tokens > 0:
    #     data["max_tokens"] = max_tokens

    # try:
    # #     # Make the HTTP request
    #     response = requests.post(url, params=params, headers=headers, json=data)
    #     response.raise_for_status()  # Raise exception for HTTP error status codes

    #     result = response.json()

    # #     # Clean the response to ensure JSON compliance
    #     result = _clean_json_values(result)

    # #     # Ensure the response has the expected OpenAI format
    # #     # If the response doesn't have the expected structure, wrap it
    #     if "choices" not in result:
    #         # Handle cases where the API returns content directly
    #         content = result.get("content", json.dumps(result))
    #         result = {
    #             "choices": [{
    #                 "message": {
    #                     "content": content
    #                 }
    #             }]
    #         }

    #     logger.info(f"Successfully completed GPT chat request using model {model_to_use}")
    #     return result

    # except requests.exceptions.RequestException as e:
    #     logger.error(f"GPT chat request failed: {str(e)}")
    #     raise
    # except json.JSONDecodeError as e:
    #     logger.error(f"Failed to parse GPT API response: {str(e)}")
    #     raise
    # except Exception as e:
    #     logger.error(f"Unexpected error in GPT chat request: {str(e)}")
    #     raise


    openai.api_type = "azure"
    openai.azure_endpoint=OPENAI_API_ROOT
    openai.api_version=OPENAI_API_VERSION
    openai.api_key = OPENAI_API_KEY
    messages_with_structure = _add_structured_output_request(messages.copy())

    try:

        response = openai.chat.completions.create(
        model=OPENAI_MODEL,  # engine needs to also contain model's version (here 2024-07-18)
        messages=messages_with_structure,
        max_completion_tokens=max_tokens
    )
        # Convert OpenAI response object to dictionary
        result = json.loads(response.model_dump_json())

        # Clean the response to ensure JSON compliance
        result = _clean_json_values(result)

        # Ensure the response has the expected OpenAI format
        # If the response doesn't have the expected structure, wrap it
        if "choices" not in result:
            # Handle cases where the API returns content directly
            content = result.get("content", json.dumps(result))
            result = {
                "choices": [{
                    "message": {
                        "content": content
                    }
                }]
            }

        return result
    except requests.exceptions.RequestException as e:
        logger.error(f"GPT chat request failed: {str(e)}")
        raise
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse GPT API response: {str(e)}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error in GPT chat request: {str(e)}")
        raise