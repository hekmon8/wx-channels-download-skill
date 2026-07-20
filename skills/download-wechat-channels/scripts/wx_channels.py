#!/usr/bin/env python3
"""Install and invoke ltaoo/wx_channels_download without vendoring it."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

REPO = "ltaoo/wx_channels_download"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
USER_AGENT = "download-wechat-channels-skill"
DEFAULT_HOME = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "download-wechat-channels"


def normalize_platform(system: str, machine: str) -> tuple[str, str]:
    os_name = {"Darwin": "darwin", "Linux": "linux", "Windows": "windows"}.get(system)
    arch = {
        "AMD64": "x86_64",
        "x86_64": "x86_64",
        "i386": "x86",
        "i686": "x86",
        "aarch64": "arm64",
        "arm64": "arm64",
    }.get(machine)
    if not os_name or not arch:
        raise SystemExit(f"Unsupported platform: {system} {machine}")
    return os_name, arch


def select_asset(assets: list[dict[str, object]], os_name: str, arch: str) -> dict[str, object]:
    candidates = [a for a in assets if f"_{os_name}_{arch}." in str(a.get("name", ""))]
    if os_name == "windows":
        safe = [a for a in candidates if "_safe_" in str(a.get("name", ""))]
        candidates = safe or candidates
    else:
        candidates = [a for a in candidates if "_safe_" not in str(a.get("name", ""))]
    if len(candidates) != 1:
        names = ", ".join(str(a.get("name")) for a in candidates) or "none"
        raise SystemExit(f"Expected one release asset for {os_name}/{arch}; found: {names}")
    return candidates[0]


def request_json(url: str) -> dict[str, object]:
    request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": USER_AGENT})
    with urllib.request.urlopen(request) as response:
        return json.load(response)


def download(url: str, destination: Path) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request) as response, destination.open("wb") as output:
        shutil.copyfileobj(response, output)


def expected_checksum(checksums: str, filename: str) -> str:
    for line in checksums.splitlines():
        match = re.match(r"^([0-9a-fA-F]{64})\s+\*?(.+)$", line.strip())
        if match and match.group(2) == filename:
            return match.group(1).lower()
    raise SystemExit(f"No checksum published for {filename}")


def safe_extract(archive: Path, destination: Path) -> None:
    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as bundle:
            members = bundle.infolist()
            names = [member.filename for member in members]
            has_link = any(stat.S_ISLNK(member.external_attr >> 16) for member in members)
            if has_link or any(Path(name).is_absolute() or ".." in Path(name).parts for name in names):
                raise SystemExit("Release archive contains an unsafe path")
            bundle.extractall(destination)
        return
    with tarfile.open(archive, "r:gz") as bundle:
        members = bundle.getmembers()
        names = [member.name for member in members]
        unsafe_type = any(not (member.isfile() or member.isdir()) for member in members)
        if unsafe_type or any(Path(name).is_absolute() or ".." in Path(name).parts for name in names):
            raise SystemExit("Release archive contains an unsafe path")
        bundle.extractall(destination)


def manifest_path(home: Path) -> Path:
    return home / "current.json"


def installed_binary(home: Path) -> Path:
    manifest = manifest_path(home)
    if not manifest.exists():
        raise SystemExit("Downloader is not installed. Run: wx_channels.py install")
    data = json.loads(manifest.read_text())
    binary = home / str(data["binary"])
    if not binary.is_file():
        raise SystemExit(f"Installed binary is missing: {binary}")
    return binary


def install(home: Path) -> None:
    release = request_json(API)
    assets = release.get("assets")
    if not isinstance(assets, list):
        raise SystemExit("GitHub release did not include assets")
    os_name, arch = normalize_platform(platform.system(), platform.machine())
    asset = select_asset(assets, os_name, arch)
    checksums = next((a for a in assets if str(a.get("name", "")).endswith("_checksums.txt")), None)
    if checksums is None:
        raise SystemExit("Latest release has no checksum file")

    tag = str(release["tag_name"])
    if not re.fullmatch(r"[A-Za-z0-9._-]+", tag):
        raise SystemExit(f"Unsafe release tag: {tag}")
    filename = str(asset["name"])
    home.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="wx-channels-") as temp:
        temp_dir = Path(temp)
        archive = temp_dir / filename
        checksum_file = temp_dir / str(checksums["name"])
        download(str(asset["browser_download_url"]), archive)
        download(str(checksums["browser_download_url"]), checksum_file)
        expected = expected_checksum(checksum_file.read_text(), filename)
        actual = hashlib.sha256(archive.read_bytes()).hexdigest()
        if actual != expected:
            raise SystemExit(f"Checksum mismatch for {filename}")
        target = home / f"{tag}-{actual[:12]}"
        if target.exists():
            binary_name = "wx_video_download.exe" if os_name == "windows" else "wx_video_download"
            binaries = list(target.rglob(binary_name))
            if len(binaries) != 1:
                raise SystemExit(f"Existing install is incomplete: {target}")
            binary = binaries[0]
            manifest_path(home).write_text(
                json.dumps({"tag": tag, "binary": str(binary.relative_to(home))}, indent=2) + "\n"
            )
            print(f"Already installed {tag}: {binary}")
            return
        extracted = temp_dir / "extracted"
        extracted.mkdir()
        safe_extract(archive, extracted)
        binary_name = "wx_video_download.exe" if os_name == "windows" else "wx_video_download"
        binaries = list(extracted.rglob(binary_name))
        if len(binaries) != 1:
            raise SystemExit(f"Expected one {binary_name} in release archive")
        shutil.move(str(extracted), target)

    binary = next(target.rglob(binary_name))
    binary.chmod(binary.stat().st_mode | 0o111)
    manifest_path(home).write_text(json.dumps({"tag": tag, "binary": str(binary.relative_to(home))}, indent=2) + "\n")
    print(f"Installed {tag}: {binary}")


def run_upstream(home: Path, arguments: list[str]) -> None:
    completed = subprocess.run([str(installed_binary(home)), *arguments], check=False)
    raise SystemExit(completed.returncode)


def require_security_consent(args: argparse.Namespace) -> None:
    if not args.allow_security_changes:
        raise SystemExit("Refusing: pass --allow-security-changes only after explicit user authorization")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=DEFAULT_HOME, help="installation directory")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("install", help="install or update the verified upstream release")
    subparsers.add_parser("path", help="print the installed binary path")
    subparsers.add_parser("doctor", help="check platform and installation")

    start = subparsers.add_parser("start", help="start the interactive local proxy")
    start.add_argument("--allow-security-changes", action="store_true")
    start.add_argument("upstream_args", nargs=argparse.REMAINDER)

    uninstall = subparsers.add_parser("uninstall", help="invoke the upstream cleanup command")
    uninstall.add_argument("--allow-security-changes", action="store_true")

    direct = subparsers.add_parser("download", help="download from an already captured URL and key")
    direct.add_argument("--url", required=True)
    direct.add_argument("--filename")
    direct.add_argument("--key", type=int)
    args = parser.parse_args()

    if args.command == "install":
        install(args.home)
    elif args.command == "path":
        print(installed_binary(args.home))
    elif args.command == "doctor":
        os_name, arch = normalize_platform(platform.system(), platform.machine())
        print(f"Platform: {os_name}/{arch}")
        print(f"Binary: {installed_binary(args.home)}")
    elif args.command == "start":
        require_security_consent(args)
        upstream_args = args.upstream_args
        if upstream_args[:1] == ["--"]:
            upstream_args = upstream_args[1:]
        run_upstream(args.home, upstream_args)
    elif args.command == "uninstall":
        require_security_consent(args)
        run_upstream(args.home, ["uninstall"])
    else:
        if args.filename and (Path(args.filename).name != args.filename or args.filename in {".", ".."}):
            raise SystemExit("--filename must be a file name, not a path")
        if args.key is not None and args.key <= 0:
            raise SystemExit("--key must be a positive integer")
        command = ["download", "--url", args.url]
        if args.filename:
            command.extend(["--filename", args.filename])
        if args.key is not None:
            command.extend(["--key", str(args.key)])
        run_upstream(args.home, command)


if __name__ == "__main__":
    main()
