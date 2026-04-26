from __future__ import annotations
import json
import typer
from rich import print
from . import pipeline
from .storage import db
from .sources import tcad

app = typer.Typer(help="Austin tear-down land acquisition pipeline.")


@app.command()
def run(limit: int = 5000, top: int = 25, no_skiptrace: bool = False):
    """Run the full pipeline once."""
    out = pipeline.run(limit_parcels=limit, top_n_outreach=top, do_skiptrace=not no_skiptrace)
    print(out)


@app.command()
def top(n: int = 25):
    """Print top-N qualified leads."""
    for r in db.top(n):
        print(f"{r.get('score','-'):>3}  {r.get('situs_addr','-'):<40}  {r.get('owner_name','-')}")


@app.command()
def fetch_only(limit: int = 100):
    """Sanity check: fetch parcels and print first few."""
    parcels = tcad.fetch()[:limit]
    print(f"got {len(parcels)} parcels")
    for p in parcels[:5]:
        print({k: p.get(k) for k in ("parcel_id","situs_addr","owner_name","year_built","land_value","lot_sqft")})


if __name__ == "__main__":
    app()
