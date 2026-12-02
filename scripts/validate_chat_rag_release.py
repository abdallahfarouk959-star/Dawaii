"""Run repeatable offline delivery checks using the repository-root environment."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs/qa/chat-20261202"
PYTHON = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
REPORT = OUTPUT / "backend-final-checks.json"


def commands() -> list[tuple[str, Path, list[str]]]:
    python = str(PYTHON)
    npm = ["cmd.exe", "/d", "/c", "npm.cmd run build"] if os.name == "nt" else ["npm", "run", "build"]
    return [
        ("pytest", ROOT / "backend", [
            python, "-B", "-m", "pytest", "tests", "scripts/test_otc_product_gate.py",
            "scripts/test_rag_release_guards.py", "-p", "no:cacheprovider",
            "--junitxml=../docs/qa/chat-20261202/backend-pytest.xml",
        ]),
        ("ruff_backend", ROOT / "backend", [python, "-B", "-m", "ruff", "check", "."]),
        ("ruff_root_scripts", ROOT, [
            python, "-B", "-m", "ruff", "check", "--config", "backend/pyproject.toml",
            "scripts/audit_rag_catalog.py", "scripts/validate_chat_rag_release.py",
        ]),
        ("types", ROOT / "backend", [python, "-B", "-m", "scripts.check_types_sync"]),
        ("frontend_tests", ROOT / "frontend", [
            "node", "--experimental-strip-types", "--test", "--test-reporter=tap",
            "tests/healthProfile.test.mjs", "tests/triageGroup.test.mjs",
        ]),
        ("frontend_build", ROOT / "frontend", npm),
        ("card_indexes", ROOT / "backend", [
            python, "-B", "-m", "scripts.validate_card_indexes", "--out",
            str(OUTPUT / "card-index-validation.json"),
        ]),
        ("triage", ROOT / "backend", [python, "-B", "-m", "scripts.validate_triage"]),
        ("otc_readiness", ROOT, [
            python, "-B", "backend/scripts/audit_otc_readiness.py",
            "--json", str(OUTPUT / "otc-readiness.json"),
            "--csv", str(OUTPUT / "otc-readiness.csv"),
        ]),
        ("smoke", ROOT, [
            python, "-B", "backend/scripts/smoke_catalog_rag.py", "--output",
            str(OUTPUT / "catalog-rag-smoke.json"),
        ]),
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="+", choices=[name for name, _, _ in commands()])
    args = parser.parse_args()
    if not PYTHON.is_file() or Path(sys.executable).resolve() != PYTHON.resolve():
        parser.error(f"Run this script with the repository-root virtual environment: {PYTHON}")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["DAWAI_LLM_ENABLED"] = "false"
    env.pop("DAWAI_LLM_API_KEY", None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    results = {}
    if args.only and REPORT.exists():
        results = json.loads(REPORT.read_text(encoding="utf-8")).get("checks", {})
    for name, cwd, argv in commands():
        if args.only and name not in args.only:
            continue
        log_path = OUTPUT / ("backend-pytest.log" if name == "pytest" else f"{name}.log")
        started = time.monotonic()
        print(f"Running {name}", flush=True)
        try:
            with log_path.open("w", encoding="utf-8") as handle:
                result = subprocess.run(
                    argv, cwd=cwd, env=env, stdout=handle, stderr=subprocess.STDOUT,
                    timeout=240, check=False,
                )
            code = result.returncode
        except (OSError, subprocess.TimeoutExpired) as error:
            code = -1
            with log_path.open("a", encoding="utf-8") as handle:
                handle.write(f"\n{type(error).__name__}: {error}\n")
        results[name] = {
            "exit_code": code, "passed": code == 0,
            "elapsed_seconds": round(time.monotonic() - started, 3),
            "cwd": str(cwd.relative_to(ROOT)), "argv": argv,
            "log": str(log_path.relative_to(ROOT)),
        }
        print(f"{name}: {'PASS' if code == 0 else 'FAIL'} ({results[name]['elapsed_seconds']}s)", flush=True)
    expected = {name for name, _, _ in commands()}
    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "python": str(PYTHON), "llm_disabled_for_checks": True,
        "live_provider_called": False,
        "checks": results, "all_checks_present": set(results) == expected,
        "passed": set(results) == expected and all(row["passed"] for row in results.values()),
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    readback = json.loads(REPORT.read_text(encoding="utf-8"))
    print(json.dumps({"passed": readback["passed"],
                      "failed": [name for name, row in results.items() if not row["passed"]],
                      "report": str(REPORT.relative_to(ROOT))}), flush=True)
    # A selected phase may finish before the other independently frozen phases.
    # The JSON's passed flag still requires the complete release check set.
    selected_passed = all(results[name]["passed"] for name in args.only) if args.only else readback["passed"]
    return 0 if selected_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
