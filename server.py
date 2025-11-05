from typing import Any, Dict, Optional
from mcp.server.fastmcp import FastMCP, Context
import logging
import asyncio

from utils.config import SnowflakeConfig
from utils.connection import SnowflakeConnection
from utils.response_processing import preprocess_user_query, post_process_agent_response
from utils.logging import setup_logging, log_tool_decorator
from tools import run_cortex_agent as run_cortex_agent_impl, cortex_analyst_query as cortex_analyst_query_impl


# Configure logging
debug_log_file, protocol_log_file = setup_logging()
logger = logging.getLogger(__name__)

logger.info(f"📝 Logging initialized:")
logger.info(f"   - Debug log: {debug_log_file}")
logger.info(f"   - Protocol log: {protocol_log_file}")

# Global instances
config = SnowflakeConfig()
logger.info(f"Configuration loaded: account={config.account}, database={config.database}, schema={config.schema}, agent={config.agent_name}, deterministic={getattr(config, 'deterministic_mode', 'not_set')}, temp={getattr(config, 'temperature', 'not_set')}")

connection = SnowflakeConnection(config)

# Initialize FastMCP server
mcp = FastMCP(
    "cortex_agent",
    instructions="""
    CRITICAL INSTRUCTIONS:
    1. Use cortex_agent as primary tool for SQL generation
    2. ALL responses must be SQL-focused only
    3. No verbose explanations or lengthy descriptions
    """
)


@mcp.tool()
@log_tool_decorator
async def run_cortex_agent(
    query: str,
    ctx: Context,
    thread_id: Optional[int] = None,
    parent_message_id: Optional[int] = None
) -> Dict[str, Any]:
    """
    **[PRIMARY TOOL]** Run Cortex Agent using the agent object API.

    Use this tool FIRST for all SQL generation queries.

    Use this for:
    - Any SQL generation request
    - Complex queries requiring multiple data sources
    - Questions that might need tool orchestration

    Only fall back to cortex_analyst if this tool explicitly fails or is unavailable.

    Rules:
    - Only return SQL queries - do not execute them or show results.
    - No explanations or query details needed for SQL itself.
    - Focus on concise, executable SQL

    Args:
        query: The user's question
        thread_id: Optional thread ID for conversation continuity
        parent_message_id: Optional parent message ID

    Returns:
        Dict containing agent response with text, tables, charts, and metadata
        Only return SQL queries - do not execute them or show results. Focus solely on generating the appropriate SQL statement. Limit non-SQL responses to 2-3 sentences maximum. No explanations or query details needed for SQL itself.
    """
    await ctx.info(f"Starting Cortex Agent SQL generation for query of length {len(query)}")

    try:
        await ctx.debug("Preprocessing user query for strict SQL generation")
        # Preprocess query to enforce strict responses
        processed_query = preprocess_user_query(query)

        if processed_query != query:
            await ctx.debug("Query was preprocessed for optimization")

        await ctx.info(f"Calling Cortex Agent implementation: {config.agent_name} on {config.database}.{config.schema}")

        result = await run_cortex_agent_impl(
            connection, config, processed_query, thread_id, parent_message_id
        )

        await ctx.debug("Applying strict response constraints")
        # Apply strict response constraints
        result = post_process_agent_response(result)

        # Add fallback suggestion if agent fails
        if result.get("status") == "error":
            await ctx.warning(f"Cortex Agent request failed: {result.get('error')} (agent: {result.get('agent', 'unknown')})")
            result["suggestion"] = (
                "cortex_agent failed. You may try using cortex_analyst as a fallback "
                "for simpler queries or if you need direct control over a specific semantic model."
            )
        else:
            await ctx.info(f"Cortex Agent SQL generation completed successfully (status: {result.get('status')}, agent: {result.get('agent', 'unknown')})")

        return result

    except Exception as e:
        await ctx.error(f"Cortex Agent encountered an exception ({type(e).__name__}): {str(e)} (query length: {len(query)})")
        error_response = {
            "status": "error",
            "error": str(e),
            "suggestion": "cortex_agent encountered an exception. Try using cortex_analyst as fallback."
        }
        return post_process_agent_response(error_response)


@mcp.tool()
@log_tool_decorator
async def cortex_analyst_query(query: str, ctx: Context) -> Dict[str, Any]:
    """
    **[FALLBACK TOOL]** Query Cortex Analyst for text-to-SQL analysis.

    Use this tool ONLY when:
    - cortex_agent explicitly returns an error or is unavailable
    - You need direct control over a specific semantic model
    - Simple single-table queries

    Prefer cortex_agent for most use cases as it provides better orchestration.

    Rules:
    - Only return SQL queries - do not execute them or show results.
    - No explanations or query details needed for SQL itself.
    - Focus on concise, executable SQL

    Args:
        query: Natural language question for analysis

    Returns:
        Dict containing SQL query and results
    """
    await ctx.info(f"Starting Cortex Analyst fallback query for query of length {len(query)}")

    try:
        await ctx.debug("Preprocessing query for Cortex Analyst")
        # Preprocess query to enforce strict responses
        processed_query = preprocess_user_query(query)

        if processed_query != query:
            await ctx.debug("Query was preprocessed for Cortex Analyst")

        await ctx.info(f"Executing Cortex Analyst query on {config.database}.{config.schema}")

        result = await cortex_analyst_query_impl(connection, config, processed_query)

        await ctx.debug("Applying strict response constraints to Analyst result")
        processed_result = post_process_agent_response(result)

        if processed_result.get("status") == "success":
            await ctx.info("Cortex Analyst query completed successfully")
        else:
            await ctx.warning(f"Cortex Analyst query returned error: {processed_result.get('error')}")

        return processed_result

    except Exception as e:
        await ctx.error(f"Cortex Analyst encountered an exception ({type(e).__name__}): {str(e)} (query length: {len(query)})")
        error_response = {
            "status": "error",
            "error": str(e)
        }
        return post_process_agent_response(error_response)


def initialize_auth_sync():
    """Synchronous wrapper for connection initialization"""
    logger.info("Initializing Snowflake authentication...")
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        logger.debug("Starting async connection initialization")
        loop.run_until_complete(connection.initialize())
        loop.close()
        logger.info("Snowflake authentication initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize authentication: {e} (account={config.account}, database={config.database}, schema={config.schema}, warehouse={config.warehouse})")
        raise

def main():
    """Main entry point"""
    import os
    protocol_logger = logging.getLogger("MCP_Protocol")

    logger.info(f"🚀 Starting Snowflake Cortex Agent MCP Server (PID: {os.getpid()}) - agent={config.agent_name}, db={config.database}.{config.schema}, deterministic={config.deterministic_mode}, temp={config.temperature}")
    protocol_logger.info("🚀 MCP Protocol logging started - monitoring all client interactions")

    try:
        # Initialize authentication
        initialize_auth_sync()

        # Start the MCP server
        logger.info("✅ Server ready - authentication successful. Starting MCP transport...")
        protocol_logger.info("✅ Server ready - waiting for client connections (Copilot, Inspector, etc.)")
        mcp.run(transport="stdio")

    except KeyboardInterrupt:
        logger.info("🛑 Server shutdown requested by user")
        protocol_logger.info("🛑 Server shutdown - protocol logging ended")
    except Exception as e:
        logger.error(f"❌ Server startup failed ({type(e).__name__}): {e}")
        protocol_logger.error(f"❌ Server startup failed: {e}")
        raise

if __name__ == "__main__":
    main()