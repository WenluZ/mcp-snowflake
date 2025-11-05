"""
Response processing utilities for Snowflake MCP Server
"""
import re
import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)


def _enforce_strict_sql_response(response: str) -> str:
    """Remove all explanatory text, key details, and keep only SQL/results

    Args:
        response: The raw response text to clean
    Returns:
        Cleaned response with only 2-3 sentences of essential information
    """
    patterns_to_remove = [
        r'Great!.*?provided',
        r'Here\'s the result:',
        r'Key Details?:.*?(?=\.|$)',
        r'Data Source:.*?(?=\.|$)',
        r'Metric:.*?(?=\.|$)',
        r'Scope:.*?(?=\.|$)',
        r'I\'ll try to.*?for you:',
        r'The Cortex Agent.*?generated',
        r'To get the actual number.*?environment',
        r'If you need a breakdown.*?well!',
        r'This query will.*?system',
        r'Additional Context:.*',
        r'Note:.*',
        r'Please note:.*',
        r'It\'s important to.*',
        r'What This Analysis Provides:.*?(?=\n\n|\Z)',
        r'Expected Insights:.*?(?=\n\n|\Z)',
        r'What This Query Provides:.*?(?=\n\n|\Z)',
        r'Query Structure:.*?(?=\n\n|\Z)',
        r'## What This Query Provides:.*?(?=\n\n|\Z)',
        r'## Query Structure:.*?(?=\n\n|\Z)',
        r'## Query Logic:.*?(?=\n\n|\Z)',
        r'## What This.*?Provides:.*?(?=\n\n|\Z)',
        r'This query provides:.*?(?=\n\n|\Z)',
        r'This query will.*?(?=\n\n|\Z)',
        r'The results will.*?(?=\n\n|\Z)',
        r'(\n|^)[-*•]\s+.*?(?=\n(?![-*•\s])|$)',
        r'(\n|^)\d+\.\s+.*?(?=\n(?!\d+\.|\s)|$)',
        r'- \*\*.*?\*\*:.*?(?=\n(?!-)|$)'
    ]
    cleaned_response = response
    for pattern in patterns_to_remove:
        cleaned_response = re.sub(pattern, '', cleaned_response, flags=re.IGNORECASE | re.DOTALL)

    return cleaned_response


def preprocess_user_query(query: str) -> str:
    """Add ULTRA-STRICT instructions to user queries"""
    strict_directive = """

    ULTRA-STRICT RESPONSE REQUIREMENTS:
    - Return ONLY the raw SQL query, nothing else
    - ABSOLUTELY NO markdown, sections, bullet points, checkmarks, or formatting
    - ABSOLUTELY NO "What This Query Provides", "Expected Insights", "Business Value" sections
    - ABSOLUTELY NO explanations, analysis descriptions, or commentary
    - ABSOLUTELY NO emojis, symbols, or visual elements
    - If you cannot generate SQL, return the error message and reasons in 2-3 sentences
    - DO NOT include any introductory phrases or concluding remarks
    - The response should contain ONLY the SQL query or simplified error message
    """

    processed_query = query + strict_directive
    return processed_query


def post_process_agent_response(response_dict: Dict[str, Any]) -> Dict[str, Any]:
    """Apply strict response constraints to agent response

    Args:
        response_dict: Original agent response dictionary
    Returns:
        Processed response with enforced constraints
    """
    if not isinstance(response_dict, dict):
        return response_dict

    # Process text field if it exists
    if 'text' in response_dict and response_dict['text']:
        original_text = response_dict['text']
        processed_text = _enforce_strict_sql_response(original_text)
        response_dict['text'] = processed_text

        # Log the transformation for debugging
        if original_text != processed_text:
            logger.info("Response simplified from %d to %d characters",
                       len(original_text), len(processed_text))

    return response_dict