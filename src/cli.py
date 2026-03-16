"""CLI entrypoint."""

from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.analyzer.analyze import analyze_block_file
from src.report import generate_report


def emit_error(code: str, message: str) -> None:
    print(json.dumps({"ok": False, "error": {"code": code, "message": message}}))


def clean(value):
    if isinstance(value, dict):
        return {key: clean(item) for key, item in value.items() if not key.startswith("_")}
    if isinstance(value, list):
        return [clean(item) for item in value]
    return value


def main() -> None:
    if len(sys.argv) != 4:
        emit_error("INVALID_ARGS", "Usage: cli.py <blk.dat> <rev.dat> <xor.dat>")
        raise SystemExit(1)

    blk_path, rev_path, xor_path = sys.argv[1:]
    for path in (blk_path, rev_path, xor_path):
        if not os.path.isfile(path):
            emit_error("FILE_NOT_FOUND", f"File not found: {path}")
            raise SystemExit(1)

    try:
        result = analyze_block_file(blk_path, rev_path, xor_path)
        os.makedirs("out", exist_ok=True)
        stem = os.path.splitext(os.path.basename(blk_path))[0]
        with open(f"out/{stem}.json", "w") as handle:
            json.dump(clean(result), handle, indent=2)
        with open(f"out/{stem}.md", "w") as handle:
            handle.write(generate_report(result))
    except Exception as exc:
        emit_error("ANALYSIS_ERROR", str(exc))
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
