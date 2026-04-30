import importlib
import json
import os
import sys
import tempfile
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
        self.assertIn("AI Account Intelligence", html)
        self.assertIn("renderTokenStatsPage", html)

    def test_dashboard_route_uses_fit_to_screen_layout(self):
        client = server.app.test_client()

        response = client.get("/")

        html = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("overflow-hidden", html)
        self.assertIn("fitDashboardToViewport", html)

    def test_dashboard_route_contains_account_vault_controls(self):
        client = server.app.test_client()

        response = client.get("/")

        html = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("Account Vault", html)
        self.assertIn("openAccountVault", html)
        self.assertIn("copyAccountField", html)
        self.assertIn("openPurchaseLink", html)
        self.assertIn("scheduleAccountDetailsSave", html)
        self.assertIn("data-save-status", html)
        self.assertIn("saveAccountDetails", html)
        self.assertIn("openFirefoxProfile", html)
        self.assertIn("firefoxProfileUrl", html)
        self.assertIn("/api/account-details/", html)

    def test_dashboard_refreshes_after_returning_from_firefox(self):
        client = server.app.test_client()

        response = client.get("/")

        html = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("scheduleLoginReturnRefresh", html)
        self.assertIn("window.addEventListener('focus'", html)
        self.assertIn("document.addEventListener('visibilitychange'", html)

    def test_dashboard_marks_http_401_accounts_as_inactive(self):
        client = server.app.test_client()

        response = client.get("/")

        html = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("isUnauthorizedAccount", html)
        self.assertIn("account-inactive", html)
        self.assertIn("Inactive", html)
        self.assertIn("HTTP 401", html)

    def test_dashboard_renders_date_plan_and_title_in_one_header_row(self):
        client = server.app.test_client()

        response = client.get("/")

        html = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("account-card-heading", html)
        self.assertIn("added-date-badge", html)
        self.assertIn("plan-tier-badge", html)
        self.assertIn("planTierBadgeClass", html)
        self.assertIn("plan-tier-plus", html)
        self.assertIn("plan-tier-pro", html)
        self.assertIn("formatAddedDate", html)
        self.assertIn("${escapeHtml(addedDateLabel)}", html)
        self.assertIn("${escapeHtml(planLabel)}", html)
        self.assertIn("${accountTitle}", html)
        self.assertIn("<h3 class=\"account-title-inline", html)
        self.assertLess(html.index("<h3 class=\"account-title-inline"), html.index("<span class=\"added-date-badge\""))
        self.assertLess(html.index("<span class=\"added-date-badge\""), html.index("<span class=\"plan-tier-badge"))
        self.assertNotIn("Added ${value}", html)

    def test_dashboard_does_not_repeat_provider_account_label_on_cards(self):
        client = server.app.test_client()

        response = client.get("/")

        html = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("${providerLabel} Account", html)

    def test_favicon_route_returns_no_content(self):
        client = server.app.test_client()

        response = client.get("/favicon.ico")

        self.assertEqual(response.status_code, 204)

    def test_api_refresh_accepts_post_from_dashboard_button(self):
        client = server.app.test_client()
        original_do_fetch = server._do_fetch
        calls = []
        server._do_fetch = lambda: calls.append("refresh")
        with server._lock:
            server._cache.update(
                {
                    "accounts": [],
                    "config_error": None,
                    "last_fetch": None,
                    "next_refresh_at": None,
                }
            )
        try:
            response = client.post("/api/refresh")
        finally:
            server._do_fetch = original_do_fetch

        self.assertEqual(response.status_code, 200)
        self.assertEqual(calls, ["refresh"])

    def test_api_data_includes_saved_account_details(self):
        client = server.app.test_client()
        with tempfile.TemporaryDirectory() as tmp:
            server.ACCOUNT_DETAILS_PATH = Path(tmp) / "account-details.json"
            server.ACCOUNT_DETAILS_PATH.write_text(
                json.dumps(
                    {
                        "accounts": {
                            "codex_1": {
                                "email": "owner@example.com",
                                "password": "secret",
                                "added_date": "2026-04-30",
                                "purchase_link": "https://seller.example",
                            }
                        }
                    }
                ),
                encoding="utf-8",
            )
            with server._lock:
                server._cache.update(
                    {
                        "accounts": [{"id": "codex_1", "label": "Codex 1"}],
                        "config_error": None,
                        "last_fetch": None,
                        "next_refresh_at": None,
                    }
                )

            response = client.get("/api/data")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(
            payload["accounts"][0]["details"],
            {
                "email": "owner@example.com",
                "password": "secret",
                "added_date": "2026-04-30",
                "purchase_link": "https://seller.example",
            },
        )

    def test_account_details_route_saves_known_account(self):
        client = server.app.test_client()
        with tempfile.TemporaryDirectory() as tmp:
            server.ACCOUNT_DETAILS_PATH = Path(tmp) / "account-details.json"
            original_loader = server._load_enabled_accounts
            server._load_enabled_accounts = lambda: [
                types.SimpleNamespace(id="codex_1"),
            ]
            try:
                response = client.put(
                    "/api/account-details/codex_1",
                    json={
                        "email": "owner@example.com",
                        "password": "secret",
                        "added_date": "2026-04-30",
                        "purchase_link": "seller.example/order/1",
                    },
                )
            finally:
                server._load_enabled_accounts = original_loader

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json()["details"]["purchase_link"],
            "https://seller.example/order/1",
        )


if __name__ == "__main__":
    unittest.main()
