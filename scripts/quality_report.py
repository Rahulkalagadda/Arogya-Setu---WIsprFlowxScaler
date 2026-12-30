"""
Reproducible Quality Scorecard generator for Arogya Setu.
Reads REAL measured artifacts produced by pytest-cov and Vitest v8 coverage
(plus git hygiene) and prints a Markdown scorecard with zero hardcoded scores.

Usage:
  1. Run backend coverage:  (cd backend && pytest --cov=app --cov-report=xml:coverage.xml)
  2. Run frontend coverage: (cd AI-Health-Chatbot-n8n-main && npm run test:coverage)
  3. Generate scorecard:    python scripts/quality_report.py
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND_COV = ROOT / "backend" / "coverage.xml"
FRONTEND_COV = ROOT / "AI-Health-Chatbot-n8n-main" / "coverage" / "coverage-summary.json"
FRONTEND_DIST = ROOT / "AI-Health-Chatbot-n8n-main" / "dist"


def read_backend_coverage() -> dict[str, object]:
    if not BACKEND_COV.exists():
        return {"available": False}
    tree = ET.parse(BACKEND_COV)
    root = tree.getroot()
    line_rate = float(root.attrib.get("line-rate", 0.0)) * 100.0
    covered = int(root.attrib.get("lines-covered", 0))
    valid = int(root.attrib.get("lines-valid", 0))
    top_modules: list[tuple[str, float]] = []
    for cls in root.findall(".//class"):
        filename = cls.attrib.get("filename", "")
        rate = float(cls.attrib.get("line-rate", 0.0)) * 100.0
        top_modules.append((filename, round(rate, 1)))
    top_modules.sort(key=lambda item: item[1], reverse=True)
    return {
        "available": True,
        "line_pct": round(line_rate, 1),
        "covered": covered,
        "valid": valid,
        "module_count": len(top_modules),
    }


def read_frontend_coverage() -> dict[str, object]:
    if not FRONTEND_COV.exists():
        return {"available": False}
    data = json.loads(FRONTEND_COV.read_text(encoding="utf-8"))
    total = data.get("total", {})
    return {
        "available": True,
        "lines_pct": total.get("lines", {}).get("pct"),
        "statements_pct": total.get("statements", {}).get("pct"),
        "branches_pct": total.get("branches", {}).get("pct"),
        "functions_pct": total.get("functions", {}).get("pct"),
        "scoped_files": max(0, len(data) - 1),
    }


def check_git_hygiene() -> tuple[bool, list[str]]:
    res = subprocess.run(
        ["git", "ls-files"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        return False, ["git ls-files failed"]
    pattern = re.compile(r"(^|/)\.env($|\.(?!example$))|\.(pem|key|sqlite|sqlite3|db)$|credentials.*\.json$")
    flagged = [line for line in res.stdout.splitlines() if pattern.search(line.strip())]
    return len(flagged) == 0, flagged


def read_bundle_size_kb() -> float | None:
    assets_dir = FRONTEND_DIST / "assets"
    if not assets_dir.exists():
        return None
    js_files = sorted(assets_dir.glob("index-*.js"))
    if not js_files:
        return None
    return round(js_files[0].stat().st_size / 1000.0, 2)


def main() -> int:
    backend = read_backend_coverage()
    frontend = read_frontend_coverage()
    hygiene_ok, flagged = check_git_hygiene()
    bundle_kb = read_bundle_size_kb()

    print("# Arogya Setu — Measured Quality Scorecard\n")
    print("| Metric | Measured Value | Scope / Notes |")
    print("| :--- | :--- | :--- |")

    if backend["available"]:
        print(
            f"| Backend line coverage | **{backend['line_pct']}%** "
            f"({backend['covered']}/{backend['valid']} statements) | "
            f"`backend/app/` ({backend['module_count']} modules) via `pytest-cov` |"
        )
    else:
        print("| Backend line coverage | *not yet generated* | Run `pytest --cov=app --cov-report=xml:coverage.xml` |")

    if frontend["available"]:
        print(
            f"| Frontend scoped line coverage | **{frontend['lines_pct']}%** "
            f"(branches: {frontend['branches_pct']}%) | "
            f"{frontend['scoped_files']} core/tested modules via Vitest v8 |"
        )
    else:
        print("| Frontend scoped line coverage | *not yet generated* | Run `npm run test:coverage` |")

    if bundle_kb is not None:
        print(f"| Frontend main JS bundle | **{bundle_kb} kB** | Uncompressed Vite production asset |")
    else:
        print("| Frontend main JS bundle | *not built* | Run `npm run build` |")

    hygiene_label = "PASS (0 tracked secrets/DBs)" if hygiene_ok else f"FAIL ({len(flagged)} flagged)"
    print(f"| Secret & local-DB git hygiene | **{hygiene_label}** | Checked via `git ls-files` |")

    if flagged:
        print("\nFlagged tracked files:")
        for f in flagged:
            print(f"- `{f}`")

    return 0 if (hygiene_ok and backend["available"] and frontend["available"]) else 1


if __name__ == "__main__":
    sys.exit(main())
