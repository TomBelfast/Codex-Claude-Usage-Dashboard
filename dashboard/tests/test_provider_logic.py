import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from provider_logic import build_cookie_header, extract_codex_email, find_email_in_payload, select_claude_org_id


class ExtractCodexEmailTests(unittest.TestCase):
    def test_extracts_email_from_user_object(self):
        email = extract_codex_email(
            {
                "user": {
                    "email": "One@Example.com",
                }
            }
        )

        self.assertEqual(email, "one@example.com")

    def test_returns_none_when_email_missing(self):
        email = extract_codex_email({"user": {}})
        self.assertIsNone(email)


class SelectClaudeOrgIdTests(unittest.TestCase):
    def test_prefers_org_with_chat_capability(self):
        org_id = select_claude_org_id(
            [
                {"uuid": "api-only", "capabilities": ["api"]},
                {"uuid": "chat-org", "capabilities": ["chat"]},
            ]
        )

        self.assertEqual(org_id, "chat-org")

    def test_falls_back_to_first_org_uuid(self):
        org_id = select_claude_org_id(
            [
                {"uuid": "first-org", "capabilities": ["api"]},
                {"uuid": "second-org", "capabilities": ["other"]},
            ]
        )

        self.assertEqual(org_id, "first-org")

    def test_handles_dict_payload_shape(self):
        org_id = select_claude_org_id(
            {
                "data": [
                    {"uuid": "wrapped-org", "capabilities": ["chat"]},
                ]
            }
        )

        self.assertEqual(org_id, "wrapped-org")


class FindEmailInPayloadTests(unittest.TestCase):
    def test_extracts_email_from_nested_string_value(self):
        email = find_email_in_payload(
            [
                {
                    "name": "tomaszpasiekauk@gmail.com's Organization",
                }
            ]
        )

        self.assertEqual(email, "tomaszpasiekauk@gmail.com")


class BuildCookieHeaderTests(unittest.TestCase):
    def test_preserves_same_cookie_name_from_different_hosts(self):
        header = build_cookie_header(
            [
                ("__cf_bm", "value-root", ".chatgpt.com"),
                ("__cf_bm", "value-ws", ".ws.chatgpt.com"),
                ("__Secure-next-auth.session-token.0", "part0", ".chatgpt.com"),
                ("__Secure-next-auth.session-token.1", "part1", ".chatgpt.com"),
            ]
        )

        self.assertEqual(
            header,
            "__cf_bm=value-root; __cf_bm=value-ws; __Secure-next-auth.session-token.0=part0; __Secure-next-auth.session-token.1=part1",
        )


if __name__ == "__main__":
    unittest.main()
