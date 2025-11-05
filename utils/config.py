"""
Configuration management for Snowflake MCP Server
"""
import os
from dotenv import load_dotenv, find_dotenv

# Load environment variables
load_dotenv(find_dotenv())


class SnowflakeConfig:
    """Configuration management for Snowflake connection"""

    def __init__(self):
        # Required Snowflake parameters
        self.account = os.getenv("SNOWFLAKE_ACCOUNT")
        self.user = os.getenv("SNOWFLAKE_USER")
        self.warehouse = os.getenv("SNOWFLAKE_WAREHOUSE")
        self.database = os.getenv("SNOWFLAKE_DATABASE")
        self.schema = os.getenv("SNOWFLAKE_SCHEMA")

        # Agent configuration
        self.agent_name = os.getenv("CORTEX_AGENT_NAME")

        # Deterministic mode configuration
        self.deterministic_mode = os.getenv("CORTEX_DETERMINISTIC_MODE", "true").lower() == "true"
        self.temperature = float(os.getenv("CORTEX_TEMPERATURE", "0.0"))

        # Multiple semantic models support
        self.semantic_model_files = self._get_comma_separated_env("SEMANTIC_MODEL_FILES")
        self.semantic_views = self._get_comma_separated_env("SEMANTIC_VIEWS")

        # Legacy single model support (for backward compatibility)
        if not self.semantic_model_files:
            legacy_file = os.getenv("SEMANTIC_MODEL_FILE")
            if legacy_file:
                self.semantic_model_files = [legacy_file]

        if not self.semantic_views:
            legacy_view = os.getenv("SEMANTIC_VIEW")
            if legacy_view:
                self.semantic_views = [legacy_view]

        # Authentication options
        self.pat = os.getenv("SNOWFLAKE_PAT")
        self.account_url = os.getenv("SNOWFLAKE_ACCOUNT_URL")

        self._validate_config()

    def _get_comma_separated_env(self, env_var_name: str) -> list[str]:
        """
        Get comma-separated values from an environment variable.

        For example, for env variable "SEMANTIC_MODEL_FILES":
        SEMANTIC_MODEL_FILES=file1.yaml,file2.yaml,file3.yaml
        Returns: ['file1.yaml', 'file2.yaml', 'file3.yaml']

        Args:
            env_var_name: The environment variable name

        Returns:
            List of non-empty values found (stripped of whitespace)
        """
        env_value = os.getenv(env_var_name)
        if not env_value:
            return []

        # Split by comma and strip whitespace
        values = [value.strip() for value in env_value.split(',')]
        # Filter out empty strings
        return [value for value in values if value]

    def get_semantic_models_config(self) -> list[dict[str, str]]:
        """
        Build the semantic_models configuration for Cortex Analyst API.

        Returns:
            List of dictionaries with semantic_model_file or semantic_view keys
        """
        semantic_models = []

        # Add semantic model files
        for model_file in self.semantic_model_files:
            semantic_models.append({"semantic_model_file": model_file})

        # Add semantic views
        for view in self.semantic_views:
            semantic_models.append({"semantic_view": view})

        return semantic_models

    def _validate_config(self):
        """Validate required configuration"""
        if not self.account and not self.account_url:
            raise ValueError("Set either SNOWFLAKE_ACCOUNT or SNOWFLAKE_ACCOUNT_URL")

        if not self.pat and not all([self.account, self.user]):
            raise ValueError("For external browser auth, set SNOWFLAKE_ACCOUNT and SNOWFLAKE_USER")

        # Validate semantic models configuration
        if not self.semantic_model_files and not self.semantic_views:
            raise ValueError("At least one SEMANTIC_MODEL_FILES or SEMANTIC_VIEWS must be configured")

    @property
    def base_url(self) -> str:
        """Get the base Snowflake URL"""
        if self.account_url:
            return self.account_url
        return f"https://{self.account}.snowflakecomputing.com"