#!/usr/bin/env python3
"""Build 3-platform release installers for Tavern-Hub (Linux, Windows, Android/Termux)."""

from __future__ import annotations

import argparse
import hashlib
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_FILES = [
    "README.md",
    "server.py",
    "start.sh",
    "backend/__init__.py",
    "backend/db.py",
    "backend/models_provider.py",
    "backend/memory_engine.py",
    "backend/voice_provider.py",
    "backend/app.py",
    "frontend/index.html",
    "frontend/css/style.css",
    "frontend/js/api.js",
    "frontend/js/memory3d.js",
    "frontend/js/voice.js",
    "frontend/js/app.js",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def build_tar_package(out_path: Path, prefix: str, extra_files: list[tuple[Path, str]]) -> Path:
    with tarfile.open(out_path, "w:gz") as tf:
        for rel in APP_FILES:
            src = ROOT / rel
            tf.add(src, arcname=f"{prefix}/{rel}")
        for src, arc_rel in extra_files:
            tf.add(src, arcname=f"{prefix}/{arc_rel}")
    return out_path


def build_zip_package(out_path: Path, prefix: str, extra_files: list[tuple[Path, str]]) -> Path:
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in APP_FILES:
            src = ROOT / rel
            zf.write(src, arcname=f"{prefix}/{rel}")
        for src, arc_rel in extra_files:
            zf.write(src, arcname=f"{prefix}/{arc_rel}")
    return out_path


def build_all(out_dir: Path, version: str = "1.1.0") -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    prefix = f"Tavern-Hub-{version}"

    linux_pkg = build_tar_package(
        out_dir / f"Tavern-Hub-{version}-linux.tar.gz",
        prefix,
        [(ROOT / "packaging/linux/install.sh", "install.sh")],
    )
    windows_pkg = build_zip_package(
        out_dir / f"Tavern-Hub-{version}-windows.zip",
        prefix,
        [
            (ROOT / "packaging/windows/install.bat", "install.bat"),
            (ROOT / "packaging/windows/start.bat", "start.bat"),
        ],
    )
    android_pkg = build_tar_package(
        out_dir / f"Tavern-Hub-{version}-android-termux.tar.gz",
        prefix,
        [
            (ROOT / "packaging/android/install-android.sh", "install-android.sh"),
            (ROOT / "packaging/android/start-android.sh", "start-android.sh"),
        ],
    )

    artifacts = [linux_pkg, windows_pkg, android_pkg]
    sums_lines = [f"{sha256_file(p)}  {p.name}" for p in artifacts]
    sums_path = out_dir / "SHA256SUMS.txt"
    sums_path.write_text("\n".join(sums_lines) + "\n", encoding="utf-8")
    return artifacts + [sums_path]


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Tavern-Hub 3-environment installer packages")
    parser.add_argument("--out", default=str(ROOT / "dist"), help="Output directory")
    parser.add_argument("--version", default="1.1.0", help="Package version")
    args = parser.parse_args()

    built = build_all(Path(args.out), args.version)
    for p in built:
        print(f"[BUILT] {p.name} ({p.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
