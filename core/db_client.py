"""Database verification helper.

Builds a SQLAlchemy engine from config and provides query + poll helpers so
tests can confirm that an AI-triggered write actually landed in the DB.
Driver imports are lazy, so collecting tests never fails just because a DB
driver isn't installed.
"""
import time

from sqlalchemy import create_engine, text

from utils.logger import get_logger

log = get_logger(__name__)

# Map our friendly db.type -> SQLAlchemy URL prefix + default driver
_DIALECTS = {
    "postgresql": "postgresql+psycopg2",
    "sqlserver": "mssql+pyodbc",
    "mysql": "mysql+pymysql",
}


def _build_url(db: dict) -> str:
    dialect = _DIALECTS.get(db.get("type"))
    if not dialect:
        raise ValueError(f"Unsupported db.type: {db.get('type')!r}")
    user = db.get("user", "")
    pwd = db.get("password", "")
    host = db.get("host", "localhost")
    port = db.get("port", "")
    name = db.get("name", "")
    auth = f"{user}:{pwd}@" if user else ""
    portpart = f":{port}" if port else ""
    if db.get("type") == "sqlserver":
        # SQL Server typically needs a driver query param
        return (
            f"{dialect}://{auth}{host}{portpart}/{name}"
            "?driver=ODBC+Driver+17+for+SQL+Server"
        )
    return f"{dialect}://{auth}{host}{portpart}/{name}"


class DbClient:
    def __init__(self, db_cfg: dict):
        self.cfg = db_cfg
        self._engine = None

    @property
    def engine(self):
        if self._engine is None:
            self._engine = create_engine(_build_url(self.cfg), pool_pre_ping=True)
        return self._engine

    def query(self, sql: str, params: dict | None = None) -> list[dict]:
        with self.engine.connect() as conn:
            rows = conn.execute(text(sql), params or {}).mappings().all()
            return [dict(r) for r in rows]

    def find_one(self, table: str, where: dict) -> dict | None:
        clause = " AND ".join(f"{col} = :{col}" for col in where)
        sql = f"SELECT * FROM {table} WHERE {clause}"
        rows = self.query(sql, where)
        return rows[0] if rows else None

    def poll_for_record(
        self, table: str, where: dict, timeout: int = 10, interval: float = 1.0
    ) -> dict | None:
        """Retry the lookup until the row appears or timeout elapses.

        AI-triggered writes can be async, so we poll rather than assume the
        row is present immediately.
        """
        deadline = time.monotonic() + timeout
        attempt = 0
        while True:
            attempt += 1
            row = self.find_one(table, where)
            if row is not None:
                log.info("DB record found on attempt %d: %s", attempt, where)
                return row
            if time.monotonic() >= deadline:
                log.warning("DB record NOT found after %ds: %s", timeout, where)
                return None
            time.sleep(interval)

    def delete_where(self, table: str, where: dict) -> int:
        clause = " AND ".join(f"{col} = :{col}" for col in where)
        sql = f"DELETE FROM {table} WHERE {clause}"
        with self.engine.begin() as conn:
            result = conn.execute(text(sql), where)
            return result.rowcount

    def dispose(self) -> None:
        if self._engine is not None:
            self._engine.dispose()
