"""PostgreSQL connection pool provider for persistent LangGraph conversation checkpoints."""

from typing import Any

import logfire

from platform_core.settings_loader import PlatformConfig


class CloudSqlCheckpointPool:
    """Manages a lazy `psycopg_pool.ConnectionPool` over Cloud SQL Unix sockets or local TCP."""

    def __init__(self, cfg: PlatformConfig) -> None:
        self._cfg = cfg
        self._pool: Any = None

    def acquire_pool(self) -> Any:
        """Create or return an active PostgreSQL pool, or `None` if DB credentials are omitted."""
        if self._pool is not None:
            return self._pool

        if not all(
            [self._cfg.pg_host, self._cfg.pg_username, self._cfg.pg_password, self._cfg.pg_database]
        ):
            logfire.info("PostgreSQL checkpoint configuration incomplete; skipping pool setup.")
            return None

        try:
            from psycopg_pool import ConnectionPool

            dsn = (
                f"host={self._cfg.pg_host} "
                f"dbname={self._cfg.pg_database} "
                f"user={self._cfg.pg_username} "
                f"password={self._cfg.pg_password}"
            )
            self._pool = ConnectionPool(dsn, min_size=1, max_size=5, open=True)
            logfire.info("PostgreSQL checkpoint connection pool established.")
            return self._pool
        except Exception as exc:
            logfire.error(f"Unable to initialize PostgreSQL checkpoint pool: {exc}")
            return None
