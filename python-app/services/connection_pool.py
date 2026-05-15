"""Database connection pooling for better concurrency.

Implements a simple connection pool to reuse SQLite connections
and reduce overhead from repeated connection creation.
"""

import logging
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from queue import Empty, Queue
from typing import Generator

logger = logging.getLogger(__name__)

# Pool configuration
DEFAULT_POOL_SIZE = 5
DEFAULT_TIMEOUT = 10


class ConnectionPool:
    """Thread-safe SQLite connection pool."""
    
    def __init__(self, db_path: Path, pool_size: int = DEFAULT_POOL_SIZE, timeout: int = DEFAULT_TIMEOUT):
        """Initialize connection pool.
        
        Args:
            db_path: Path to SQLite database file
            pool_size: Maximum number of connections in pool
            timeout: Timeout in seconds for acquiring connection
        """
        self.db_path = db_path
        self.pool_size = pool_size
        self.timeout = timeout
        self._pool: Queue = Queue(maxsize=pool_size)
        self._lock = threading.Lock()
        self._created_connections = 0
        
        logger.info("Initialized connection pool: size=%d, db=%s", pool_size, db_path)
    
    def _create_connection(self) -> sqlite3.Connection:
        """Create a new database connection with optimal settings."""
        conn = sqlite3.connect(str(self.db_path), timeout=self.timeout, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        
        # Optimize for concurrent access
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute(f"PRAGMA busy_timeout={self.timeout * 1000}")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA cache_size=-64000")  # 64MB cache
        conn.execute("PRAGMA temp_store=MEMORY")
        
        return conn
    
    def get_connection(self) -> sqlite3.Connection:
        """Get a connection from the pool.
        
        Returns:
            Database connection
        
        Raises:
            TimeoutError: If no connection available within timeout
        """
        try:
            # Try to get existing connection from pool
            conn = self._pool.get(block=False)
            # Verify connection is still valid
            try:
                conn.execute("SELECT 1")
                return conn
            except sqlite3.Error:
                # Connection is stale, create new one
                conn.close()
        except Empty:
            pass
        
        # Create new connection if pool not full
        with self._lock:
            if self._created_connections < self.pool_size:
                self._created_connections += 1
                return self._create_connection()
        
        # Wait for connection to become available
        try:
            conn = self._pool.get(timeout=self.timeout)
            # Verify connection
            try:
                conn.execute("SELECT 1")
                return conn
            except sqlite3.Error:
                conn.close()
                with self._lock:
                    self._created_connections -= 1
                return self._create_connection()
        except Empty:
            raise TimeoutError(f"Could not acquire database connection within {self.timeout}s")
    
    def return_connection(self, conn: sqlite3.Connection) -> None:
        """Return a connection to the pool.
        
        Args:
            conn: Connection to return
        """
        try:
            # Rollback any uncommitted transactions
            conn.rollback()
            self._pool.put(conn, block=False)
        except Exception as e:
            logger.warning("Failed to return connection to pool: %s", e)
            try:
                conn.close()
            except Exception:
                pass
            with self._lock:
                self._created_connections -= 1
    
    @contextmanager
    def connection(self) -> Generator[sqlite3.Connection, None, None]:
        """Context manager for getting and returning connections.
        
        Usage:
            with pool.connection() as conn:
                conn.execute("SELECT * FROM table")
        
        Yields:
            Database connection
        """
        conn = self.get_connection()
        try:
            yield conn
        finally:
            self.return_connection(conn)
    
    def close_all(self) -> None:
        """Close all connections in the pool."""
        closed = 0
        while not self._pool.empty():
            try:
                conn = self._pool.get(block=False)
                conn.close()
                closed += 1
            except Empty:
                break
        logger.info("Closed %d connections from pool", closed)


# Global connection pool instance (initialized in database_service)
_pool: ConnectionPool | None = None


def init_pool(db_path: Path, pool_size: int = DEFAULT_POOL_SIZE) -> ConnectionPool:
    """Initialize the global connection pool.
    
    Args:
        db_path: Path to database file
        pool_size: Maximum pool size
    
    Returns:
        Initialized connection pool
    """
    global _pool
    if _pool is None:
        _pool = ConnectionPool(db_path, pool_size)
    return _pool


def get_pool() -> ConnectionPool:
    """Get the global connection pool.
    
    Returns:
        Connection pool instance
    
    Raises:
        RuntimeError: If pool not initialized
    """
    if _pool is None:
        raise RuntimeError("Connection pool not initialized. Call init_pool() first.")
    return _pool
