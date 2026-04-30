import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from account_config import AccountConfig, load_accounts, resolve_email_state


class LoadAccountsTests(unittest.TestCase):
    def test_load_accounts_returns_enabled_entries_in_declared_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "accounts.json"
            path.write_text(
                json.dumps(
                    {
                        "accounts": [
                            {
                                "id": "codex_1",
                                "provider": "codex",
                                "label": "Codex 1",
                                "profile": "firefox_1",
                                "expected_email": "one@example.com",
                                "enabled": True,
                            },
                            {
                                "id": "claude_1",
                                "provider": "claude",
                                "label": "Claude 1",
                                "profile": "firefox_1",
                                "expected_email": "two@example.com",
                                "enabled": False,
                            },
                            {
                                "id": "codex_2",
                                "provider": "codex",
                                "label": "Codex 2",
                                "profile": "firefox_2",
                                "expected_email": "three@example.com",
                                "enabled": True,
                            },
                        ]
                    }
                ),
                encoding="utf-8",
            )

            accounts = load_accounts(path)

        self.assertEqual(
            accounts,
            [
                AccountConfig(
                    id="codex_1",
                    provider="codex",
                    label="Codex 1",
                    profile="firefox_1",
                    expected_email="one@example.com",
                    enabled=True,
                ),
                AccountConfig(
                    id="codex_2",
                    provider="codex",
                    label="Codex 2",
                    profile="firefox_2",
                    expected_email="three@example.com",
                    enabled=True,
                ),
            ],
        )

    def test_load_accounts_rejects_unknown_provider(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "accounts.json"
            path.write_text(
                json.dumps(
                    {
                        "accounts": [
                            {
                                "id": "cursor_1",
                                "provider": "cursor",
                                "label": "Cursor 1",
                                "profile": "firefox_1",
                                "expected_email": "one@example.com",
                                "enabled": True,
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "Unsupported provider"):
                load_accounts(path)

    def test_load_accounts_accepts_tenth_firefox_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "accounts.json"
            path.write_text(
                json.dumps(
                    {
                        "accounts": [
                            {
                                "id": "codex_10",
                                "provider": "codex",
                                "label": "Codex 10",
                                "profile": "firefox_10",
                                "expected_email": "ten@example.com",
                                "enabled": True,
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )

            accounts = load_accounts(path)

        self.assertEqual(accounts[0].profile, "firefox_10")


class ResolveEmailStateTests(unittest.TestCase):
    def test_prefers_matching_session_email(self):
        state = resolve_email_state(
            expected_email="one@example.com",
            session_email="one@example.com",
        )

        self.assertEqual(
            state,
            {
                "email": "one@example.com",
                "email_source": "session",
                "email_verified": True,
                "email_mismatch": False,
            },
        )

    def test_falls_back_to_configured_email_when_session_email_missing(self):
        state = resolve_email_state(
            expected_email="one@example.com",
            session_email=None,
        )

        self.assertEqual(
            state,
            {
                "email": "one@example.com",
                "email_source": "configured",
                "email_verified": False,
                "email_mismatch": False,
            },
        )

    def test_marks_email_mismatch_when_runtime_email_differs(self):
        state = resolve_email_state(
            expected_email="one@example.com",
            session_email="wrong@example.com",
        )

        self.assertEqual(
            state,
            {
                "email": "wrong@example.com",
                "email_source": "session",
                "email_verified": False,
                "email_mismatch": True,
            },
        )


if __name__ == "__main__":
    unittest.main()
