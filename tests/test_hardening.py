import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from src.parser.block_parser import parse_single_block
from src.server import SherlockHandler


class ParserHardeningTests(unittest.TestCase):
    def test_parse_single_block_returns_none_for_truncated_transaction(self):
        data = (b"\x00" * 80) + b"\x01\x00"
        self.assertIsNone(parse_single_block(data))


class ServerHardeningTests(unittest.TestCase):
    def start_server(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), SherlockHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.shutdown)
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join, 1)
        return f"http://127.0.0.1:{server.server_address[1]}"

    def request_json(self, url: str, *, method: str = "GET", body: bytes | None = None, headers: dict | None = None):
        request = urllib.request.Request(url, data=body, method=method, headers=headers or {})
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            try:
                return exc.code, json.loads(exc.read().decode("utf-8"))
            finally:
                exc.close()

    def test_api_blocks_returns_structured_error_for_invalid_output_json(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            bad_path = Path(tmpdir) / "blkbad.json"
            bad_path.write_text("{broken-json")
            with patch("src.server.OUT_DIR", Path(tmpdir)):
                base_url = self.start_server()
                status, payload = self.request_json(f"{base_url}/api/blocks/blkbad")

        self.assertEqual(status, 500)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["code"], "INVALID_OUTPUT")

    def test_api_analyze_rejects_invalid_json_payload(self):
        base_url = self.start_server()
        status, payload = self.request_json(
            f"{base_url}/api/analyze",
            method="POST",
            body=b"{",
            headers={"Content-Type": "application/json"},
        )

        self.assertEqual(status, 400)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["code"], "INVALID_JSON")

    def test_api_analyze_rejects_invalid_base64_payload(self):
        base_url = self.start_server()
        status, payload = self.request_json(
            f"{base_url}/api/analyze",
            method="POST",
            body=json.dumps({"stem": "demo", "blk_dat": "!!!", "xor_dat": "!!!"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )

        self.assertEqual(status, 400)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["code"], "INVALID_BASE64")


if __name__ == "__main__":
    unittest.main()
