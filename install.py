#!/usr/bin/env python3
"""Install this release without copying any user credentials or settings."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prefix", type=Path, default=Path.home() / ".local/share/agy/1.5.18-oceanct.1")
    parser.add_argument("--bin-dir", type=Path, default=Path.home() / ".local/bin")
    parser.add_argument("--native-only", action="store_true", help="Skip Manager compatibility dependencies")
    parser.add_argument("--force", action="store_true", help="Back up and replace an existing agy command")
    args = parser.parse_args()
    if sys.version_info < (3, 11):
        parser.error("Python 3.11 or newer is required")
    apple_silicon = platform.machine() in ("arm64", "aarch64")
    if platform.system() == "Darwin" and not apple_silicon:
        # An Intel Python running under Rosetta reports x86_64 on an ARM Mac.
        result = subprocess.run(["/usr/sbin/sysctl", "-n", "hw.optional.arm64"],
                                capture_output=True, text=True)
        apple_silicon = result.returncode == 0 and result.stdout.strip() == "1"
    if platform.system() != "Darwin" or not apple_silicon:
        parser.error("This release contains a macOS Apple Silicon binary only")
    native = ROOT / "bin/agy-native"
    metadata = json.loads((ROOT / "upstream.json").read_text())
    if not native.is_file() or hashlib.sha256(native.read_bytes()).hexdigest() != metadata["native_sha256"]:
        parser.error("Native binary missing or checksum mismatch; download the complete release archive")
    prefix = args.prefix.expanduser().resolve()
    bin_dir = args.bin_dir.expanduser().resolve()
    entry = bin_dir / "agy"
    if prefix.exists():
        parser.error(f"Install directory already exists: {prefix}. Choose a new --prefix.")
    if (entry.exists() or entry.is_symlink()) and not args.force:
        parser.error(f"Command already exists: {entry}. Use --force to back it up, or choose another --bin-dir.")
    prefix.parent.mkdir(parents=True, exist_ok=True)
    prefix.mkdir()
    for name in ("agy", "install.py", "requirements.txt", "config.example.json", "upstream.json", "README.md", "THIRD_PARTY.md"):
        shutil.copy2(ROOT / name, prefix / name)
    for name in ("bin", "lib", "docs"):
        shutil.copytree(ROOT / name, prefix / name, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    if not args.native_only:
        subprocess.run([sys.executable, "-m", "venv", str(prefix / "venv")], check=True)
        subprocess.run([str(prefix / "venv/bin/python"), "-m", "pip", "install", "--disable-pip-version-check",
                        "-r", str(prefix / "requirements.txt")], check=True)
    bin_dir.mkdir(parents=True, exist_ok=True)
    if entry.exists() or entry.is_symlink():
        backup = entry.with_name(f"agy.before-{time.time_ns()}")
        entry.rename(backup)
        print(f"Previous command saved at: {backup}")
    entry.symlink_to(prefix / "agy")
    subprocess.run([str(entry), "--version"], check=True)
    print(f"Installed: {entry}")
    print(f"Add {bin_dir} to PATH if needed. See README.md to configure your own API or Manager.")


if __name__ == "__main__":
    main()
