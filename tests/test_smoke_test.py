"""Unit tests for scripts/smoke_test.py using a fake HTTP opener."""

import json
import sys
import unittest
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import smoke_test  # noqa: E402

HEALTHY = {
    "/health/live": (200, {"status": "alive"}),
    "/health/ready": (200, {"status": "Healthy"}),
    "/api/info": (200, {"name": "HelpDesk Cloud", "version": "1.0.0"}),
    "/api/tickets/stats": (200, {"total": 0, "open": 0}),
}


def fake_opener(responses):
    def opener(url, timeout):
        for path, (status, payload) in responses.items():
            if url.endswith(path):
                return status, json.dumps(payload).encode("utf-8")
        return 404, b"{}"

    return opener


class SmokeTestTests(unittest.TestCase):
    def test_all_checks_pass_on_healthy_api(self):
        results = smoke_test.run_checks(
            "http://localhost:8081/", opener=fake_opener(HEALTHY)
        )
        self.assertEqual(len(results), 4)
        self.assertTrue(all(r.ok for r in results), results)

    def test_non_200_is_a_failure(self):
        responses = dict(HEALTHY)
        responses["/health/ready"] = (503, {"status": "Unhealthy"})
        results = smoke_test.run_checks(
            "http://localhost:8081", opener=fake_opener(responses)
        )
        failed = [r for r in results if not r.ok]
        self.assertEqual([r.name for r in failed], ["readiness"])
        self.assertIn("503", failed[0].detail)

    def test_wrong_json_value_is_a_failure(self):
        responses = dict(HEALTHY)
        responses["/health/live"] = (200, {"status": "starting"})
        results = smoke_test.run_checks(
            "http://localhost:8081", opener=fake_opener(responses)
        )
        self.assertFalse(results[0].ok)
        self.assertIn("alive", results[0].detail)

    def test_invalid_json_is_a_failure(self):
        def opener(url, timeout):
            return 200, b"<html>not json</html>"

        results = smoke_test.run_checks("http://localhost:8081", opener=opener)
        self.assertTrue(all(not r.ok for r in results))

    def test_connection_error_is_a_failure_not_a_crash(self):
        def opener(url, timeout):
            raise urllib.error.URLError("connection refused")

        results = smoke_test.run_checks("http://localhost:8081", opener=opener)
        self.assertTrue(all(not r.ok for r in results))
        self.assertIn("request failed", results[0].detail)

    def test_bad_base_url_is_rejected(self):
        with self.assertRaises(ValueError):
            smoke_test.run_checks("localhost:8081", opener=fake_opener(HEALTHY))
        with self.assertRaises(ValueError):
            smoke_test.run_checks("ftp://example.com", opener=fake_opener(HEALTHY))

    def test_main_exit_codes(self):
        self.assertEqual(
            smoke_test.main(
                ["--base-url", "http://localhost:8081"],
                opener=fake_opener(HEALTHY),
            ),
            0,
        )
        self.assertEqual(
            smoke_test.main(
                ["--base-url", "http://localhost:8081"],
                opener=fake_opener({}),
            ),
            1,
        )
        self.assertEqual(smoke_test.main(["--base-url", "not a url"]), 2)


if __name__ == "__main__":
    unittest.main()
