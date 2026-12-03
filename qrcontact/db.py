"""PostgreSQL access: a connection pool and versioned SQL migrations.

Migrations are plain SQL files in qrcontact/migrations/, named NNN_name.sql.
They run at start-up, in order, each in its own transaction, and are recorded
in schema_migrations. A PostgreSQL advisory lock makes concurrent start-ups
safe. Never edit a migration that has been released: add a new one.
"""

from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Sequence

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

MIGRATIONS_DIR = Path(__file__).with_name("migrations")
MIGRATION_LOCK = 0x51C0_2026          # arbitrary application-wide advisory lock key

UniqueViolation = psycopg.errors.UniqueViolation


class Database:
    def __init__(self, url: str, min_size: int = 1, max_size: int = 10):
        self.pool = ConnectionPool(
            url, min_size=min_size, max_size=max_size, name="qrcontact",
            kwargs={"row_factory": dict_row}, open=True, timeout=10,
        )

    def close(self) -> None:
        self.pool.close()

    @contextmanager
    def transaction(self) -> Iterator[psycopg.Connection]:
        """A connection inside one transaction: commit on success, rollback on error."""
        with self.pool.connection() as conn:
            yield conn

    def one(self, sql: str, params: Sequence[Any] = ()) -> Optional[Dict[str, Any]]:
        with self.pool.connection() as conn:
            return conn.execute(sql, params).fetchone()

    def all(self, sql: str, params: Sequence[Any] = ()) -> List[Dict[str, Any]]:
        with self.pool.connection() as conn:
            return conn.execute(sql, params).fetchall()

    def run(self, sql: str, params: Sequence[Any] = ()) -> int:
        """Execute a statement and return the number of affected rows."""
        with self.pool.connection() as conn:
            return conn.execute(sql, params).rowcount

    def ping(self) -> bool:
        try:
            return self.one("SELECT 1 AS ok")["ok"] == 1
        except Exception:
            return False

    def migrate(self) -> List[str]:
        """Apply pending migrations. Returns the file names that were applied."""
        applied: List[str] = []
        files = sorted(MIGRATIONS_DIR.glob("[0-9][0-9][0-9]_*.sql"))
        with self.pool.connection() as conn:
            conn.execute("SELECT pg_advisory_lock(%s)", (MIGRATION_LOCK,))
            conn.commit()
            try:
                conn.execute("""CREATE TABLE IF NOT EXISTS schema_migrations (
                                    version    integer PRIMARY KEY,
                                    name       text NOT NULL,
                                    applied_at timestamptz NOT NULL DEFAULT now())""")
                done = {row["version"] for row in conn.execute("SELECT version FROM schema_migrations")}
                conn.commit()
                for path in files:
                    version = int(path.name[:3])
                    if version in done:
                        continue
                    with conn.transaction():
                        conn.execute(path.read_text(encoding="utf-8"))
                        conn.execute("INSERT INTO schema_migrations (version, name) VALUES (%s, %s)",
                                     (version, path.name))
                    applied.append(path.name)
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.execute("SELECT pg_advisory_unlock(%s)", (MIGRATION_LOCK,))
                conn.commit()
        return applied
