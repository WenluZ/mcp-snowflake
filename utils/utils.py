from typing import Any, Dict
import json
import logging
import httpx
from contextlib import asynccontextmanager

logger = logging.getLogger(__name__)


@asynccontextmanager
async def http_client():
    """Context manager for HTTP client with proper timeout"""
    async with httpx.AsyncClient(timeout=120.0) as client:
        yield client


"""
Utility functions for Snowflake MCP Server
"""
from typing import Any, Dict
import json
import logging
import httpx
from contextlib import asynccontextmanager

logger = logging.getLogger(__name__)


@asynccontextmanager
async def http_client():
    """Context manager for HTTP client with proper timeout"""
    async with httpx.AsyncClient(timeout=120.0) as client:
        yield client


async def process_streaming_response(response: httpx.Response) -> Dict[str, Any]:
    """Process streaming SSE response from Cortex Agent"""
    result = {
        "text": "",
        "thinking": "",
        "table": [],
        "chart": [],
        "tool_use": [],
        "tool_result": [],
        "metadata": {},
        "raw_response_text": ""  # Store complete raw response
    }

    # Capture raw response first
    async for raw_line in response.aiter_lines():
        result["raw_response_text"] += raw_line + "\n"

    # Extract structured data from the raw response
    extract_fields_from_raw_response(result)

    return result


def extract_fields_from_raw_response(result: Dict[str, Any]) -> None:
    """
    Extract text, thinking, table, chart, tool_use, tool_result from raw_response_text
    Handles both SSE format and JSON events array format
    """
    raw_text = result.get("raw_response_text", "")
    if not raw_text:
        return

    # Try to parse as JSON first (events array format)
    try:
        parsed_json = json.loads(raw_text)
        if "events" in parsed_json and isinstance(parsed_json["events"], list):
            _extract_from_events_array(parsed_json["events"], result)
            return
    except json.JSONDecodeError:
        pass

    # Fall back to SSE format parsing
    _extract_from_sse_format(raw_text, result)


def _extract_from_events_array(events: list, result: Dict[str, Any]) -> None:
    """Extract fields from events array format"""
    for event in events:
        if not isinstance(event, dict) or "event" not in event or "data" not in event:
            continue

        event_type = event["event"]
        event_data = event["data"]

        # Handle thinking delta events
        if event_type == "response.thinking.delta" and "text" in event_data:
            result["thinking"] += event_data["text"]

        # Handle text delta events
        elif event_type == "response.text.delta" and "text" in event_data:
            result["text"] += event_data["text"]

        # Handle complete thinking events
        elif event_type == "response.thinking" and "text" in event_data:
            result["thinking"] += event_data["text"]

        # Handle complete text events
        elif event_type == "response.text" and "text" in event_data:
            result["text"] += event_data["text"]

        # Handle tool_use events
        elif event_type == "response.tool_use":
            result["tool_use"].append(event_data)

        # Handle tool_result events
        elif event_type == "response.tool_result":
            result["tool_result"].append(event_data)

        # Handle response event with content array
        elif event_type == "response" and "content" in event_data:
            _extract_from_content_array(event_data["content"], result)


def _extract_from_content_array(content: list, result: Dict[str, Any]) -> None:
    """Extract fields from content array"""
    for content_item in content:
        if not isinstance(content_item, dict):
            continue

        # Extract thinking from content
        if content_item.get("type") == "thinking" and "thinking" in content_item:
            thinking_data = content_item["thinking"]
            if "text" in thinking_data:
                result["thinking"] += thinking_data["text"]

        # Extract text from content
        elif content_item.get("type") == "text" and "text" in content_item:
            result["text"] += content_item["text"]

        # Extract tool_use from content
        elif content_item.get("type") == "tool_use" and "tool_use" in content_item:
            result["tool_use"].append(content_item["tool_use"])

        # Extract tool_result from content
        elif content_item.get("type") == "tool_result" and "tool_result" in content_item:
            tool_result = content_item["tool_result"]
            result["tool_result"].append(tool_result)

            # Extract resultSetMetaData to metadata
            if "content" in tool_result and isinstance(tool_result["content"], list):
                for tr_content in tool_result["content"]:
                    if (isinstance(tr_content, dict) and
                        "json" in tr_content and
                        "result_set" in tr_content["json"] and
                        "resultSetMetaData" in tr_content["json"]["result_set"]):
                        result["metadata"].update(tr_content["json"]["result_set"]["resultSetMetaData"])


def _extract_from_sse_format(raw_text: str, result: Dict[str, Any]) -> None:
    """Extract fields from SSE format (original implementation)"""
    lines = raw_text.strip().split('\n')

    for line in lines:
        if line.startswith('data:'):
            data_str = line[5:].strip()
            if data_str in ("", "[DONE]"):
                continue

            try:
                event_data = json.loads(data_str)

                # Extract thinking content
                if "thinking" in event_data:
                    if "delta" in event_data["thinking"]:
                        result["thinking"] += event_data["thinking"]["delta"]
                    else:
                        result["thinking"] += event_data["thinking"]

                # Extract text content
                if "text" in event_data:
                    if "delta" in event_data["text"]:
                        result["text"] += event_data["text"]["delta"]
                    else:
                        result["text"] += event_data["text"]

                # Extract table data
                if "table" in event_data:
                    result["table"].append(event_data["table"])

                # Extract chart data
                if "chart" in event_data:
                    result["chart"].append(event_data["chart"])

                # Extract tool_use data
                if "tool_use" in event_data:
                    result["tool_use"].append(event_data["tool_use"])

                # Extract tool_result data
                if "tool_result" in event_data:
                    result["tool_result"].append(event_data["tool_result"])

                # Extract metadata
                if "metadata" in event_data and isinstance(event_data["metadata"], dict):
                    result["metadata"].update(event_data["metadata"])

                # Handle content arrays (from response events)
                if "content" in event_data and isinstance(event_data["content"], list):
                    _extract_from_content_array(event_data["content"], result)

            except json.JSONDecodeError:
                # Skip invalid JSON lines
                continue

