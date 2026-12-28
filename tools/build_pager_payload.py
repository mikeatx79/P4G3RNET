"""Build the standard P4G3RNET Pager Games payload, with no private data."""
from pathlib import Path
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "client" / "pager"
DIST = ROOT / "dist"
TARGET = DIST / "P4G3RNET"

# Explicit allowlist; never copy server.conf, __pycache__ or local files.
FILES = (
    "payload.sh", "pagerbbs_client.py", "vt.py", "bitmap.py", "pagerctl.py",
    "README.md", "LICENSE", "LICENSE-pagerctl.txt", "THIRD_PARTY.md",
)

def main():
    TARGET.mkdir(parents=True, exist_ok=True)
    # Refuse unexpected files rather than accidentally sending local config.
    extras = set(p.name for p in TARGET.iterdir()) - set(FILES)
    if extras:
        raise SystemExit(f"Unexpected output files: {sorted(extras)}; use a clean output directory")
    for name in FILES:
        dest = TARGET / name
        shutil.copyfile(SOURCE / name, dest)
        dest.chmod(0o755 if name == "payload.sh" else 0o644)
    archive = DIST / "P4G3RNET.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as out:
        for name in FILES:
            info = zipfile.ZipInfo(f"P4G3RNET/{name}", (2026, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = ((0o100755 if name == "payload.sh" else 0o100644) << 16)
            info.compress_type = zipfile.ZIP_DEFLATED
            out.writestr(info, (TARGET / name).read_bytes())
    print(f"Built {TARGET} and {archive}")

if __name__ == "__main__":
    main()
