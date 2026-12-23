"""
Offline tests for get_json() in api_basics.py

These tests start a tiny web server on your own computer that misbehaves on purpose
(fails twice, then succeeds; answers 404; answers slowly; and so on), so you can PROVE
the retry and error logic works without depending on the internet.

Run:
    python -m unittest test_api_basics -v
"""
import json
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from api_basics import (
    ClientRequestError,
    InvalidResponseError,
    ServiceUnavailableError,
    get_json,
)

calls = {"flaky": 0, "always503": 0}


class FakeApi(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep the test output quiet
        pass

    def reply(self, status, body):
        data = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass  # the client gave up waiting (that is what the timeout test expects)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/ok":
            self.reply(200, json.dumps({"hello": "world"}))
        elif path == "/flaky":  # fails twice with 503, then works
            calls["flaky"] += 1
            if calls["flaky"] <= 2:
                self.reply(503, "{}")
            else:
                self.reply(200, json.dumps({"recovered": True}))
        elif path == "/always503":
            calls["always503"] += 1
            self.reply(503, "{}")
        elif path == "/missing":
            self.reply(404, "{}")
        elif path == "/badjson":
            self.reply(200, "this is not json")
        elif path == "/slow":
            time.sleep(2)
            self.reply(200, "{}")
        else:
            self.reply(404, "{}")


class GetJsonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), FakeApi)
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def test_success_returns_parsed_json(self):
        self.assertEqual(get_json(f"{self.base}/ok"), {"hello": "world"})

    def test_temporary_failure_is_retried_until_it_works(self):
        calls["flaky"] = 0
        result = get_json(f"{self.base}/flaky", retries=3, backoff=0.05)
        self.assertEqual(result, {"recovered": True})
        self.assertEqual(calls["flaky"], 3)  # two failures plus one success

    def test_gives_up_after_the_allowed_retries(self):
        calls["always503"] = 0
        with self.assertRaises(ServiceUnavailableError):
            get_json(f"{self.base}/always503", retries=3, backoff=0.05)
        self.assertEqual(calls["always503"], 3)

    def test_client_error_is_not_retried(self):
        with self.assertRaises(ClientRequestError):
            get_json(f"{self.base}/missing", retries=3, backoff=0.05)

    def test_invalid_json_is_reported(self):
        with self.assertRaises(InvalidResponseError):
            get_json(f"{self.base}/badjson")

    def test_timeout_is_retried_then_reported(self):
        with self.assertRaises(ServiceUnavailableError):
            get_json(f"{self.base}/slow", retries=2, timeout=0.5, backoff=0.05)

    def test_unreachable_server_is_reported(self):
        with self.assertRaises(ServiceUnavailableError):
            get_json("http://127.0.0.1:1/nothing-here", retries=2, backoff=0.05)


if __name__ == "__main__":
    unittest.main()