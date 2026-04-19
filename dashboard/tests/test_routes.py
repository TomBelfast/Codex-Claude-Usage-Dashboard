import importlib
import os
import sys
import types
import unittest
from pathlib import Path


os.environ["DISABLE_BACKGROUND_THREAD"] = "true"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
fake_curl_cffi = types.ModuleType("curl_cffi")
fake_curl_cffi.requests = types.SimpleNamespace(get=None)
sys.modules.setdefault("curl_cffi", fake_curl_cffi)
server = importlib.import_module("server")


class RouteTests(unittest.TestCase):
    def test_dashboard_route_contains_operational_card_labels(self):
        client = server.app.test_client()

        response = client.get("/")

        html = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("Reset 5h", html)
        self.assertIn("Week Reset", html)
        self.assertIn("Priority", html)
        self.assertIn("metric-surface-3d", html)
        self.assertIn("statusColorClass(wPct)", html)
        self.assertIn("statusTextColorClass(wPct)", html)
        self.assertIn("statusSurfaceClass(sPct)", html)
        self.assertIn("statusSurfaceClass(wPct)", html)
        self.assertIn("sessionBorderColor = statusBorderColor(sPct)", html)
        self.assertIn("weeklyBorderColor = statusBorderColor(wPct)", html)
        self.assertIn("providerAccentTextClass(a.provider)", html)
        self.assertIn("plan-badge", html)
        self.assertIn("agent-rail-top", html)
        self.assertIn("agent-rail-bottom", html)

    def test_dashboard_route_uses_fit_to_screen_layout(self):
        client = server.app.test_client()

        response = client.get("/")

        html = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("overflow-hidden", html)
        self.assertIn("fitDashboardToViewport", html)

    def test_favicon_route_returns_no_content(self):
        client = server.app.test_client()

        response = client.get("/favicon.ico")

        self.assertEqual(response.status_code, 204)


if __name__ == "__main__":
    unittest.main()
