#!/usr/bin/env python3
"""Build a release from an allowlist and the verified official binary archive."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile
import urllib.request

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream-archive", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    metadata = json.loads((ROOT / "upstream.json").read_text())
    if args.upstream_archive:
        payload = args.upstream_archive.read_bytes()
    else:
        with urllib.request.urlopen(metadata["url"], timeout=180) as response:
            payload = response.read()
    if hashlib.sha512(payload).hexdigest() != metadata["sha512"]:
        raise SystemExit("Official archive SHA512 mismatch")
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as archive:
        native = archive.extractfile("antigravity").read()
    if hashlib.sha256(native).hexdigest() != metadata["native_sha256"]:
        raise SystemExit("Native executable SHA256 mismatch")
    names = ["agy", "install.py", "build_release.py", "requirements.txt", "config.example.json",
             "upstream.json", "README.md", "THIRD_PARTY.md", "docs/VALIDATION.md",
             "lib/agy_compat.py", "lib/agy-browser-bin/npx",
             "tests/test_agy_compat.py", "tests/test_agy_browser.py", "tests/test_launcher.py"]
    files = {name: (ROOT / name).read_bytes() for name in names}
    files["bin/agy-native"] = native
    prefix = f"agy-{metadata['package_version']}-macos-arm64"
    args.output.mkdir(parents=True, exist_ok=True)
    dest = args.output / (prefix + ".tar.gz")
    with dest.open("wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", filename="", mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode="w") as archive:
            for name, data in sorted(files.items()):
                info = tarfile.TarInfo(prefix + "/" + name)
                info.size = len(data)
                info.mode = 0o755 if name in ("agy", "install.py", "build_release.py", "bin/agy-native", "lib/agy-browser-bin/npx") else 0o644
                archive.addfile(info, io.BytesIO(data))
    digest = hashlib.sha256(dest.read_bytes()).hexdigest()
    (args.output / "SHA256SUMS").write_text(f"{digest}  {dest.name}\n")
    print(f"{dest.name}: {dest.stat().st_size} bytes; SHA256={digest}")


if __name__ == "__main__":
    main()
