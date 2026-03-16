"""Stdlib web server for Sherlock UI."""

from __future__ import annotations

import base64
import binascii
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tempfile
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from src.analyzer.analyze import analyze_block_file
from src.report import generate_report


ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "out"
PUBLIC_DIR = ROOT / "public"


def clean(value):
    if isinstance(value, dict):
        return {key: clean(item) for key, item in value.items() if not key.startswith("_")}
    if isinstance(value, list):
        return [clean(item) for item in value]
    return value


def load_block_index() -> list[dict]:
    blocks = []
    for path in sorted(glob.glob(str(OUT_DIR / "*.json"))):
        file_path = Path(path)
        try:
            with file_path.open() as handle:
                payload = json.load(handle)
            summary = payload.get("analysis_summary", {})
            blocks.append(
                {
                    "stem": file_path.stem,
                    "file": payload.get("file", ""),
                    "block_count": payload.get("block_count", 0),
                    "total_transactions": summary.get("total_transactions_analyzed", 0),
                    "flagged_transactions": summary.get("flagged_transactions", 0),
                    "heuristics_applied": summary.get("heuristics_applied", []),
                }
            )
        except Exception:
            blocks.append({"stem": file_path.stem, "file": file_path.name})
    return blocks


class SherlockHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(PUBLIC_DIR), **kwargs)

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/health":
            self.send_json(HTTPStatus.OK, {"ok": True})
            return
        if path == "/api/blocks":
            self.send_json(HTTPStatus.OK, {"blocks": load_block_index()})
            return
        if path.startswith("/api/blocks/"):
            stem = Path(path.removeprefix("/api/blocks/")).name
            json_path = OUT_DIR / f"{stem}.json"
            if not json_path.exists():
                self.send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": {"code": "NOT_FOUND", "message": f"Unknown block file: {stem}"}})
                return
            try:
                with json_path.open() as handle:
                    self.send_json(HTTPStatus.OK, json.load(handle))
            except Exception:
                self.send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": {"code": "INVALID_OUTPUT", "message": f"Unable to load analysis output: {stem}"}})
            return
        if path == "/":
            self.path = "/index.html"
        super().do_GET()

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/analyze":
            content_length = int(self.headers.get("Content-Length", 0))
            if content_length == 0:
                self.send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": {"code": "EMPTY_PAYLOAD", "message": "No data provided"}})
                return

            try:
                body = self.rfile.read(content_length)
                payload = json.loads(body)
                stem = Path(payload.get("stem", "custom_block")).name or "custom_block"
                blk_b64 = payload.get("blk_dat", "")
                rev_b64 = payload.get("rev_dat", "")
                xor_b64 = payload.get("xor_dat", "")

                if not blk_b64 or not xor_b64:
                    self.send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": {"code": "MISSING_FILES", "message": "blk_dat and xor_dat are required"}})
                    return

                with tempfile.TemporaryDirectory() as tmpdir:
                    blk_path = os.path.join(tmpdir, f"{stem}.dat")
                    rev_path = os.path.join(tmpdir, f"{stem}.rev")
                    xor_path = os.path.join(tmpdir, "xor.dat")

                    with open(blk_path, "wb") as f:
                        f.write(base64.b64decode(blk_b64, validate=True))
                    with open(rev_path, "wb") as f:
                        if rev_b64:
                            f.write(base64.b64decode(rev_b64, validate=True))
                        else:
                            f.write(b"")
                    with open(xor_path, "wb") as f:
                        f.write(base64.b64decode(xor_b64, validate=True))

                    result = analyze_block_file(blk_path, rev_path, xor_path)

                    os.makedirs(OUT_DIR, exist_ok=True)
                    with open(OUT_DIR / f"{stem}.json", "w") as handle:
                        json.dump(clean(result), handle, indent=2)
                    with open(OUT_DIR / f"{stem}.md", "w") as handle:
                        handle.write(generate_report(result))

                self.send_json(HTTPStatus.OK, {"ok": True, "stem": stem})
            except json.JSONDecodeError:
                self.send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": {"code": "INVALID_JSON", "message": "Request body must be valid JSON"}})
            except binascii.Error:
                self.send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": {"code": "INVALID_BASE64", "message": "Uploaded files must be valid base64 strings"}})
            except Exception as e:
                self.send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": {"code": "ANALYSIS_FAILED", "message": str(e)}})
            return

        self.send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": {"code": "NOT_FOUND", "message": "Endpoint not found"}})

    def log_message(self, format: str, *args) -> None:  # noqa: A003
        return

    def send_json(self, status: HTTPStatus, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main() -> None:
    port = int(os.environ.get("PORT", "3000"))
    server = ThreadingHTTPServer(("127.0.0.1", port), SherlockHandler)
    print(f"http://127.0.0.1:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
