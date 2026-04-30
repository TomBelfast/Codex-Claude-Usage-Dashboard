import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from firefox_profiles import find_profile_for_mount, profile_mount


class ProfileMountTests(unittest.TestCase):
    def test_profile_mount_builds_distinct_roots(self):
        self.assertEqual(profile_mount("firefox_1"), Path("/firefox/firefox_1"))
        self.assertEqual(profile_mount("firefox_10"), Path("/firefox/firefox_10"))


class FindProfileForMountTests(unittest.TestCase):
    def test_prefers_jlesage_profile_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            profile = root / "profile"
            profile.mkdir(parents=True)
            (profile / "cookies.sqlite").write_text("db", encoding="utf-8")

            result = find_profile_for_mount(root)

        self.assertEqual(result, profile)

    def test_falls_back_to_mozilla_profile_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            firefox_base = root / ".mozilla" / "firefox"
            profile = firefox_base / "abcd.default-release"
            profile.mkdir(parents=True)
            (profile / "cookies.sqlite").write_text("db", encoding="utf-8")

            result = find_profile_for_mount(root)

        self.assertEqual(result, profile)


if __name__ == "__main__":
    unittest.main()
