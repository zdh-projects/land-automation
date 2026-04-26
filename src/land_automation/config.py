from __future__ import annotations
from pathlib import Path
import os
import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = ROOT / "config"
DATA_DIR = ROOT / "data"

# Load project .env then fall back to ~/zoe/.env (Zane's machine-wide secrets)
load_dotenv(ROOT / ".env", override=False)
load_dotenv(Path.home() / "zoe" / ".env", override=False)


def load_yaml(name: str) -> dict:
    return yaml.safe_load((CONFIG_DIR / name).read_text())


AUSTIN = load_yaml("austin.yaml")
SEEDS = load_yaml("seeds.yaml")["seeds"]


def env(key: str, default: str | None = None) -> str | None:
    return os.environ.get(key, default)
