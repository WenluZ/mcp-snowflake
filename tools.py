"""
MCP tool functions for Snowflake Cortex Agent
"""
from typing import Any, Dict, Optional
import logging
import httpx
from utils.connection import SnowflakeConnection
from utils.config import SnowflakeConfig
from utils.utils import http_client, process_streaming_response

logger = logging.getLogger(__name__)


async def run_cortex_agent(
    connection: SnowflakeConnection,
    config: SnowflakeConfig,
    query: str,
    thread_id: Optional[int] = None,
    parent_message_id: Optional[int] = None
) -> Dict[str, Any]:
    """
    Run Cortex Agent using the agent object API.

    Args:
        connection: SnowflakeConnection instance
        config: SnowflakeConfig instance
        query: The user's question
        thread_id: Optional thread ID for conversation continuity
        parent_message_id: Optional parent message ID

    Returns:
        Dict containing agent response with text, tables, charts, and metadata
    """
    if not connection.is_connected():
        return {"error": "Connection not initialized. Please restart the server."}

    if not config.agent_name:
        return {"error": "CORTEX_AGENT_NAME not configured"}

    if not all([config.database, config.schema]):
        return {"error": "SNOWFLAKE_DATABASE and SNOWFLAKE_SCHEMA must be configured"}

    url = f"{connection.base_url}/api/v2/databases/{config.database}/schemas/{config.schema}/agents/{config.agent_name}:run"

    payload = {
        "messages": [
            {
                "role": "user",
                "content": [{"type": "text", "text": query}]
            }
        ],
        "tool_choice": {"type": "auto"},
        "models": {
            "orchestration": "claude-4-sonnet",
            "temperature": config.temperature  # Use configurable temperature for deterministic responses
        },
        "instructions": {
            "response": "Only return SQL queries - do not execute them or show data results. DO NOT fetch any data. For any questions, just return the SQL-generated statement and nothing else. If you don't have enough context to generate SQL,  ask clarification questions. DO NOT hallucinate.",
            "orchestration": "For any query, 1)first determine which cortex analyst (semantic view) to use, one tip is by referring to the cortex analyst tool name and descriptions. 2) Report content and ask clarification questions if the questions are too generic. 3) DO NOT execute any queries 4) DO NOT fetch data ",
            "system": "You are a SQL generation assistant. Your only output should be clean, executable SQL statements."
        },
        "orchestration": {
            "budget": {
                "seconds": 30,
                "tokens": 8000
            }
        }
    }

    if thread_id is not None:
        payload["thread_id"] = thread_id
        payload["parent_message_id"] = parent_message_id or 0

    try:
        async with http_client() as client:
            async with client.stream(
                "POST",
                url,
                json=payload,
                headers=connection.get_headers()
            ) as response:
                response.raise_for_status()
                result = await process_streaming_response(response)

                return {
                    "status": "success",
                    "agent": config.agent_name,
                    **result
                }

    except httpx.HTTPStatusError as e:
        error_text = await e.response.aread() if hasattr(e.response, 'aread') else str(e.response.text)
        return {
            "status": "error",
            "error": f"HTTP {e.response.status_code}: {error_text}",
            "agent": config.agent_name
        }
    except Exception as e:
        logger.error(f"Error calling Cortex Agent: {e}")
        return {"status": "error", "error": str(e), "agent": config.agent_name}


async def cortex_analyst_query(
    connection: SnowflakeConnection,
    config: SnowflakeConfig,
    query: str
) -> Dict[str, Any]:
    """
    Query Cortex Analyst for text-to-SQL analysis.

    Args:
        connection: SnowflakeConnection instance
        config: SnowflakeConfig instance
        query: Natural language question for analysis

    Returns:
        Dict containing SQL query and results
    """
    if not connection.is_connected():
        return {"error": "Connection not initialized. Please restart the server."}

    # Get semantic models configuration
    semantic_models_config = config.get_semantic_models_config()
    if not semantic_models_config:
        return {"error": "No SEMANTIC_MODEL_FILE or SEMANTIC_VIEW configured"}

    url = f"{connection.base_url}/api/v2/cortex/analyst/message"

    payload = {
        "messages": [
            {
                "role": "user",
                "content": [{"type": "text", "text": query}]
            }
        ],
        "instructions": {
            "response": "Only return SQL queries - do not execute them or show data results. DO NOT fetch any data. For any questions, just return the SQL-generated statement and nothing else. If you don't have enough context to generate SQL,  ask clarification questions. DO NOT hallucinate.",
            "orchestration": "For any query, 1)first determine which cortex analyst (semantic view) to use, one tip is by referring to the cortex analyst tool name and descriptions. 2) Report content and ask clarification questions if the questions are too generic. 3) DO NOT execute any queries 4) DO NOT fetch data ",
            "system": "You are a SQL generation assistant. Your only output should be clean, executable SQL statements."
        },
        "orchestration": {
            "budget": {
                "seconds": 30,
                "tokens": 8000
            }
        },
        "semantic_models": semantic_models_config
    }

    try:
        async with http_client() as client:
            response = await client.post(
                url,
                json=payload,
                headers=connection.get_headers()
            )
            response.raise_for_status()
            return {"status": "success", "result": response.json()}

    except httpx.HTTPStatusError as e:
        error_text = await e.response.aread() if hasattr(e.response, 'aread') else str(e.response.text)
        return {
            "status": "error",
            "error": f"Cortex Analyst API error: {e.response.status_code} - {error_text}"
        }
    except Exception as e:
        logger.error(f"Error calling Cortex Analyst: {e}")
        return {"status": "error", "error": str(e)}