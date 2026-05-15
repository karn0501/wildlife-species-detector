"""Tests for database connection pooling."""

import sqlite3
import tempfile
from pathlib import Path

import pytest

from services.connection_pool import ConnectionPool


@pytest.fixture
def temp_db():
    """Create a temporary database for testing."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = Path(f.name)
    
    yield db_path
    
    # Cleanup - close all connections first on Windows
    import gc
    gc.collect()  # Force garbage collection to close connections
    
    try:
        if db_path.exists():
            db_path.unlink()
    except PermissionError:
        # On Windows, connections may still be open
        pass


def test_pool_initialization(temp_db):
    """Test connection pool initialization."""
    pool = ConnectionPool(temp_db, pool_size=3)
    assert pool.pool_size == 3
    assert pool._created_connections == 0


def test_get_connection(temp_db):
    """Test getting a connection from the pool."""
    pool = ConnectionPool(temp_db, pool_size=2)
    
    conn = pool.get_connection()
    assert isinstance(conn, sqlite3.Connection)
    assert pool._created_connections == 1
    
    # Verify connection works
    cursor = conn.execute("SELECT 1")
    assert cursor.fetchone()[0] == 1
    
    pool.return_connection(conn)
    pool.close_all()  # Clean up


def test_connection_reuse(temp_db):
    """Test that connections are reused from the pool."""
    pool = ConnectionPool(temp_db, pool_size=2)
    
    # Get and return a connection
    conn1 = pool.get_connection()
    conn1_id = id(conn1)
    pool.return_connection(conn1)
    
    # Get another connection - should be the same one
    conn2 = pool.get_connection()
    assert id(conn2) == conn1_id
    
    pool.return_connection(conn2)
    pool.close_all()  # Clean up


def test_multiple_connections(temp_db):
    """Test getting multiple connections simultaneously."""
    pool = ConnectionPool(temp_db, pool_size=3)
    
    conn1 = pool.get_connection()
    conn2 = pool.get_connection()
    conn3 = pool.get_connection()
    
    assert pool._created_connections == 3
    assert id(conn1) != id(conn2) != id(conn3)
    
    pool.return_connection(conn1)
    pool.return_connection(conn2)
    pool.return_connection(conn3)
    pool.close_all()  # Clean up


def test_context_manager(temp_db):
    """Test using connection pool with context manager."""
    pool = ConnectionPool(temp_db, pool_size=2)
    
    with pool.connection() as conn:
        cursor = conn.execute("SELECT 1")
        assert cursor.fetchone()[0] == 1
    
    # Connection should be returned to pool
    assert not pool._pool.empty()
    pool.close_all()  # Clean up


def test_connection_validation(temp_db):
    """Test that stale connections are recreated."""
    pool = ConnectionPool(temp_db, pool_size=2)
    
    conn = pool.get_connection()
    conn.close()  # Simulate stale connection
    pool.return_connection(conn)
    
    # Getting connection again should create a new one
    new_conn = pool.get_connection()
    cursor = new_conn.execute("SELECT 1")
    assert cursor.fetchone()[0] == 1
    
    pool.return_connection(new_conn)
    pool.close_all()  # Clean up


def test_close_all(temp_db):
    """Test closing all connections in the pool."""
    pool = ConnectionPool(temp_db, pool_size=3)
    
    conn1 = pool.get_connection()
    conn2 = pool.get_connection()
    
    pool.return_connection(conn1)
    pool.return_connection(conn2)
    
    pool.close_all()
    assert pool._pool.empty()
