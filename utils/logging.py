"""
Logging utilities for MCP Server
"""
from typing import Any, Dict, Optional
import logging
import json
import time
from datetime import datetime
from functools import wraps

# Module-level logger
logger = logging.getLogger(__name__)


def setup_logging(log_dir: str = 'utils/logs') -> tuple[str, str]:
    """
    Setup comprehensive logging for MCP server

    Args:
        log_dir: Directory to store log files

    Returns:
        Tuple of (debug_log_file, protocol_log_file) paths
    """
    import os

    # Create log directory
    os.makedirs(log_dir, exist_ok=True)

    # Generate timestamped log files
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    debug_log_file = f'{log_dir}/mcp_server_detailed_{timestamp}.log'
    protocol_log_file = f'{log_dir}/mcp_protocol_{timestamp}.log'

    # Setup main logger
    main_logger = logging.getLogger()
    main_logger.setLevel(logging.DEBUG)

    # File handler for detailed debug logs
    file_handler = logging.FileHandler(debug_log_file)
    file_handler.setLevel(logging.DEBUG)
    formatter = logging.Formatter('%(asctime)s - PID:%(process)d - %(name)s - %(levelname)s - %(message)s')
    file_handler.setFormatter(formatter)
    main_logger.addHandler(file_handler)

    # Setup protocol logger
    protocol_logger = logging.getLogger("MCP_Protocol")
    protocol_logger.setLevel(logging.INFO)
    protocol_handler = logging.FileHandler(protocol_log_file)
    protocol_handler.setLevel(logging.INFO)
    protocol_formatter = logging.Formatter('%(asctime)s | %(message)s')
    protocol_handler.setFormatter(protocol_formatter)
    protocol_logger.addHandler(protocol_handler)

    # Console handler for protocol logs
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(protocol_formatter)
    protocol_logger.addHandler(console_handler)

    return debug_log_file, protocol_log_file


def log_mcp_request(tool_name: str, arguments: Dict[str, Any], client_id: str = "unknown"):
    """Log incoming MCP tool request"""
    protocol_logger = logging.getLogger("MCP_Protocol")
    protocol_logger.info("=" * 100)
    protocol_logger.info(f"📥 INCOMING REQUEST from [{client_id}]")
    protocol_logger.info(f"   Tool: {tool_name}")
    protocol_logger.info(f"   Timestamp: {datetime.now().isoformat()}")

    try:
        args_json = json.dumps(arguments, indent=2, default=str)
        protocol_logger.info(f"   Arguments:\n{args_json}")
    except Exception:
        protocol_logger.info(f"   Arguments: {arguments}")


def log_mcp_response(tool_name: str, response: Any, client_id: str = "unknown", duration_ms: Optional[float] = None):
    """Log outgoing MCP tool response"""
    protocol_logger = logging.getLogger("MCP_Protocol")
    protocol_logger.info(f"📤 OUTGOING RESPONSE to [{client_id}]")
    protocol_logger.info(f"   Tool: {tool_name}")
    if duration_ms:
        protocol_logger.info(f"   Duration: {duration_ms:.2f}ms")

    # Pretty print response
    try:
        if isinstance(response, (dict, list)):
            response_json = json.dumps(response, indent=2, default=str)
            # Truncate very large responses
            if len(response_json) > 5000:
                response_json = response_json[:5000] + "\n... (truncated)"
            protocol_logger.info(f"   Response:\n{response_json}")
        else:
            protocol_logger.info(f"   Response: {response}")
    except Exception:
        protocol_logger.info(f"   Response: {response}")

    protocol_logger.info("=" * 100 + "\n")


def log_mcp_error(tool_name: str, error: Exception, client_id: str = "unknown"):
    """Log MCP tool error"""
    protocol_logger = logging.getLogger("MCP_Protocol")
    protocol_logger.error("=" * 100)
    protocol_logger.error(f"❌ ERROR in [{client_id}] request")
    protocol_logger.error(f"   Tool: {tool_name}")
    protocol_logger.error(f"   Error Type: {type(error).__name__}")
    protocol_logger.error(f"   Error Message: {str(error)}")
    protocol_logger.error("=" * 100 + "\n")


def log_tool_decorator(func):
    """Decorator to automatically log all tool calls"""
    @wraps(func)
    async def wrapper(*args, **kwargs):
        start_time = time.time()
        tool_name = func.__name__

        # Extract arguments (skip 'ctx' parameter)
        call_args = {k: v for k, v in kwargs.items() if k != 'ctx'}

        client_id = "copilot"  # Default assumption

        # Log request
        log_mcp_request(tool_name, call_args, client_id)

        try:
            # Execute the tool
            result = await func(*args, **kwargs)

            # Calculate duration
            duration_ms = (time.time() - start_time) * 1000

            # Log response
            log_mcp_response(tool_name, result, client_id, duration_ms)

            return result

        except Exception as e:
            # Log error
            log_mcp_error(tool_name, e, client_id)
            raise

    return wrapper