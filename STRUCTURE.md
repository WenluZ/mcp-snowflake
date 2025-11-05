# Snowflake MCP Server - Project Structure

This project is organized with a clean separation of concerns, making it maintainable and extensible.

## Project Structure

```
snowflake-mcp-hackathon/
├── .env                          # Environment variables (local)
├── .env.template                 # Environment variables template
├── .gitignore                    # Git ignore patterns
├── .python-version               # Python version specification
├── .venv/                        # Virtual environment (local)
├── __init__.py                   # Package initialization
├── __pycache__/                  # Python bytecode cache (local)
├── server.py                     # Main MCP server entry point
├── tools.py                      # MCP tool implementations
├── utils/                        # Utility modules
│   ├── __init__.py               # Utils package initialization
│   ├── __pycache__/              # Utils bytecode cache (local)
│   ├── config.py                 # Configuration management
│   ├── connection.py             # Snowflake connection handling
│   └── utils.py                  # HTTP and streaming utilities
├── snowflake_mcp_hackathon.egg-info/  # Package installation info (local)
├── pyproject.toml                # Project metadata and dependencies
├── uv.lock                       # Dependency lock file
├── README.md                     # Project documentation
└── STRUCTURE.md                  # This file
```

## Module Descriptions

### `server.py`
- Main entry point for the MCP server
- Imports and orchestrates all modules
- Contains MCP tool decorators and server initialization
- Handles authentication initialization and server startup

### `tools.py`
- Contains MCP tool function implementations
- `run_cortex_agent()` - Cortex Agent API integration wrapper
- `cortex_analyst_query()` - Cortex Analyst text-to-SQL functionality wrapper
- Delegates to actual service implementations in utils modules

### `utils/` Package
- **`config.py`** - Contains the `SnowflakeConfig` class for environment variable management and configuration validation
- **`connection.py`** - Contains the `SnowflakeConnection` class for authentication (PAT and external browser) and connection state management
- **`utils.py`** - Contains HTTP utilities including `http_client()` context manager and `process_streaming_response()` for handling streaming SSE responses

### `pyproject.toml`
- Project metadata and configuration
- Dependencies managed with uv (httpx, mcp, snowflake-connector-python, python-dotenv)
- Uses setuptools build backend with py-modules configuration
- Defines `snowflake-mcp-server` script entry point

## Installation & Development

### Local Development Setup
```bash
# Clone and navigate to project
git clone https://github.com/xero-internal/snowflake-mcp-hackathon
cd snowflake-mcp-hackathon

# Install dependencies with uv
uv sync

# Copy and configure environment
cp .env.template .env
# Edit .env with your Snowflake credentials
```

### Package Installation
The project can be installed as a Python package:
```bash
# Development installation
pip install -e .

# Or using uv
uv pip install -e .
```

## Usage

### Running the Server Locally
```bash
# Direct execution
python server.py

# Using uv (recommended)
uv run python server.py
```
