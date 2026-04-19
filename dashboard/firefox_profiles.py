import os
from pathlib import Path

# Support environment override for local development
FIREFOX_ROOT = Path(os.environ.get("FIREFOX_ROOT", "/firefox"))

# Fallback for Windows local development if /firefox doesn't exist
if not FIREFOX_ROOT.exists() and os.name == 'nt':
    # Try C:\firefox or local ./firefox
    for p in [Path("C:/firefox"), Path(__file__).parent.parent / "firefox"]:
        if p.exists():
            FIREFOX_ROOT = p
            break


def profile_mount(profile_name):
    return FIREFOX_ROOT / profile_name


def find_profile_for_mount(mount_root):
    mount_root = Path(mount_root)
    if not mount_root.exists():
        return None

    jlesage = mount_root / "profile"
    if (jlesage / "cookies.sqlite").exists():
        return jlesage

    firefox_base = mount_root / ".mozilla" / "firefox"
    if firefox_base.exists():
        profiles = [p for p in firefox_base.iterdir() if p.is_dir()]
        for pattern in ("*.default-release", "*.default"):
            for profile in profiles:
                if profile.match(pattern) and (profile / "cookies.sqlite").exists():
                    return profile
        for profile in profiles:
            if (profile / "cookies.sqlite").exists():
                return profile

    for db in mount_root.rglob("cookies.sqlite"):
        return db.parent

    return None
