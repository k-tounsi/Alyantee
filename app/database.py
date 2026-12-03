import json
import time
import hashlib
import pyodbc
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
with open(BASE_DIR / "config.json", "r", encoding="utf-8") as f:
    CONFIG = json.load(f)

_CACHE = {}

def get_connection():
    db_cfg = CONFIG["db"]
    drivers = [d for d in pyodbc.drivers() if "SQL Server" in d]
    driver = drivers[-1] if drivers else "SQL Server"
    conn_str = (
        f"DRIVER={{{driver}}};"
        f"SERVER={db_cfg['server']};"
        f"DATABASE={db_cfg['database']};"
        f"UID={db_cfg['username']};"
        f"PWD={db_cfg['password']};"
        "TrustServerCertificate=yes;"
    )
    return pyodbc.connect(conn_str, timeout=10)

def query_all(sql: str, params: list = None, cache_ttl: int = None) -> list:
    params = params or []
    ttl = cache_ttl if cache_ttl is not None else CONFIG.get("cache_ttl_seconds", 180)
    cache_key = hashlib.sha256((sql + str(params)).encode("utf-8")).hexdigest()

    now = time.time()
    if ttl > 0 and cache_key in _CACHE:
        ts, data = _CACHE[cache_key]
        if now - ts < ttl:
            return data

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(sql, params)
        columns = [col[0] for col in cursor.description]
        rows = []
        for row in cursor.fetchall():
            item = {}
            for col_name, val in zip(columns, row):
                if hasattr(val, "isoformat"):
                    item[col_name] = val.strftime("%Y-%m-%d %H:%M:%S")
                elif isinstance(val, (bytes, bytearray)):
                    item[col_name] = val.hex()
                else:
                    item[col_name] = val
            rows.append(item)
        if ttl > 0:
            _CACHE[cache_key] = (now, rows)
        return rows
    finally:
        conn.close()

def flush_cache():
    _CACHE.clear()
