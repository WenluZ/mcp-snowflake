"""
Snowflake connection management for MCP Server
"""
from typing import Dict
import logging
import snowflake.connector
from .config import SnowflakeConfig

logger = logging.getLogger(__name__)


class SnowflakeConnection:
    """Manages Snowflake connection and authentication"""

    def __init__(self, config: SnowflakeConfig):
        self.config = config
        self._connection = None
        self._token = None
        self._base_url = None

    async def initialize(self):
        """Initialize connection and authentication"""
        if self.config.pat:
            logger.info("Using PAT authentication")
            self._token = self.config.pat
            self._base_url = self.config.base_url
            return

        logger.info("Initializing external browser authentication...")
        try:
            self._connection = snowflake.connector.connect(
                account=self.config.account,
                user=self.config.user,
                authenticator='externalbrowser',
                client_session_keep_alive=True
            )

            if self._connection.rest and hasattr(self._connection.rest, 'token'):
                self._token = self._connection.rest.token
                self._base_url = f"https://{self._connection.host}"
                logger.info(f"✅ Authenticated successfully - Host: {self._connection.host}")
            else:
                raise RuntimeError("Failed to obtain authentication token")

        except Exception as e:
            logger.error(f"Authentication failed: {e}")
            raise

    def get_headers(self) -> Dict[str, str]:
        """Get API headers for requests"""
        if not self._token:
            raise RuntimeError("No authentication token available")

        if self.config.pat:
            return {
                "Authorization": f"Bearer {self._token}",
                "X-Snowflake-Authorization-Token-Type": "PROGRAMMATIC_ACCESS_TOKEN",
                "Content-Type": "application/json",
            }
        else:
            return {
                "Authorization": f'Snowflake Token="{self._token}"',
                "Content-Type": "application/json",
                "Accept": "application/json",
            }

    @property
    def base_url(self) -> str:
        """Get the base URL for API calls"""
        if not self._base_url:
            raise RuntimeError("Connection not initialized")
        return self._base_url

    def is_connected(self) -> bool:
        """Check if connection is active"""
        return self._token is not None