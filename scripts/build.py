"""Rebuild the data, run SQL checks, and generate the documentation."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
for name in ("test_sql.py", "build_data.py", "build_db.py", "export_results.py", "qa.py", "build_docs.py", "validate_site.py"):
    subprocess.run([sys.executable, str(ROOT / "scripts" / name)], cwd=ROOT, check=True)
