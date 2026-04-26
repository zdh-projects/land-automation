from __future__ import annotations
import json, sqlite3
from pathlib import Path
from ..config import DATA_DIR

DB_PATH = DATA_DIR / "leads.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
  parcel_id      TEXT PRIMARY KEY,
  situs_addr     TEXT,
  situs_zip      TEXT,
  owner_name     TEXT,
  score          INTEGER,
  passes_primary INTEGER,
  payload        TEXT,
  updated_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_leads_score ON leads(score DESC);
CREATE INDEX IF NOT EXISTS idx_leads_zip ON leads(situs_zip);
"""


def conn() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB_PATH)
    c.executescript(SCHEMA)
    return c


def upsert(lead: dict) -> None:
    c = conn()
    c.execute(
        "INSERT INTO leads (parcel_id,situs_addr,situs_zip,owner_name,score,passes_primary,payload,updated_at) "
        "VALUES (?,?,?,?,?,?,?,CURRENT_TIMESTAMP) "
        "ON CONFLICT(parcel_id) DO UPDATE SET situs_addr=excluded.situs_addr, situs_zip=excluded.situs_zip, "
        "owner_name=excluded.owner_name, score=excluded.score, passes_primary=excluded.passes_primary, "
        "payload=excluded.payload, updated_at=CURRENT_TIMESTAMP",
        (
            str(lead.get("parcel_id") or lead.get("situs_addr")),
            lead.get("situs_addr"),
            lead.get("situs_zip"),
            lead.get("owner_name"),
            int(lead.get("score") or 0),
            1 if lead.get("passes_primary") else 0,
            json.dumps(lead, default=str),
        ),
    )
    c.commit()
    c.close()


def top(n: int = 50) -> list[dict]:
    c = conn()
    cur = c.execute(
        "SELECT payload FROM leads WHERE passes_primary=1 ORDER BY score DESC LIMIT ?",
        (n,),
    )
    out = [json.loads(r[0]) for r in cur.fetchall()]
    c.close()
    return out
