import os
import sys
from pathlib import Path

# Make `app` importable when running `pytest` from the backend/ directory.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Provide fake keys before any app module reads them via config.py, so
# tests never depend on real credentials or hit real APIs.
os.environ.setdefault("GROQ_API_KEY", "test-groq-key")
os.environ.setdefault("SUPERHERO_API_TOKEN", "test-superhero-token")
