#!/usr/bin/env python3
"""
Build the RXTikTok APT repository used by Sileo, Cydia and Zebra.

Scans repo/debs/*.deb, reads each package's control metadata and
regenerates:

    repo/Packages
    repo/Packages.gz
    repo/Packages.bz2
    repo/Packages.xz
    repo/Release

Run from anywhere:

    python3 scripts/build-repo.py

Requires dpkg-deb (preferred) or ar + tar, all standard on macOS/Linux.
Compression uses Python's built-in gzip/bz2/lzma modules.
"""

from __future__ import annotations

import bz2
import gzip
import hashlib
import html
import json
import lzma
import subprocess
import sys
import tarfile
import tempfile
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT / "repo"
DEBS = REPO / "debs"

ORIGIN = "RXTikTok"
LABEL = "RXTikTok"
SUITE = "stable"
CODENAME = "ios"
COMPONENTS = "main"
ARCHITECTURES = ["iphoneos-arm", "iphoneos-arm64"]
DESCRIPTION = "RXTikTok tweak repository - rootful and rootless packages"
ICON_URL = "https://rxtiktok.github.io/icons/RXLogo.jpg"
DEPICTION_URL = "https://rxtiktok.github.io/repo.html"
SILEO_DEPICTION_URL = "https://rxtiktok.github.io/repo/sileo-depiction.json"
CHANGELOG_FILE = REPO / "changelog.json"

FEATURES = [
    "Auto story downloads, browsing and export",
    "Custom feed rules and filters",
    "Feed layout controls, hide tabs and top bar items",
    "Liquid Glass styling for iOS 26",
    "Custom fonts, accent color and profile backgrounds",
    "Always-on Picture in Picture",
    "Playback speed up to 3x and audio-only mode",
    "Save photos and videos with sound",
    "Custom voice notes for comments and DMs",
    "Inbox mark all as read",
    "Anonymous story viewing",
    "Region bypass and region changing",
    "Ad, sticker and content blocking",
    "Keep deleted messages and DM tools",
]

# Preferred field order in Packages (others are appended in control order).
FIELD_ORDER = [
    "Package",
    "Name",
    "Version",
    "Architecture",
    "Description",
    "Maintainer",
    "Author",
    "Section",
    "Depends",
    "Pre-Depends",
    "Conflicts",
    "Replaces",
    "Provides",
    "Homepage",
    "Depiction",
    "SileoDepiction",
    "Icon",
    "Filename",
    "Size",
    "SHA256",
]


def parse_control(text: str) -> dict[str, str]:
    """Parse an RFC822-style debian control file into a dict."""
    fields: dict[str, str] = {}
    last_key: str | None = None
    for raw in text.splitlines():
        if not raw.strip():
            continue
        if raw[0] in " \t":
            if last_key:
                fields[last_key] += "\n" + raw
            continue
        if ":" not in raw:
            continue
        key, value = raw.split(":", 1)
        last_key = key.strip()
        fields[last_key] = value.strip()
    return fields


def control_from_dpkg(deb: Path) -> dict[str, str] | None:
    try:
        out = subprocess.run(
            ["dpkg-deb", "-f", str(deb)],
            capture_output=True,
            text=True,
            check=True,
        )
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None
    return parse_control(out.stdout)


def control_from_archive(deb: Path) -> dict[str, str]:
    """Fallback for systems without dpkg-deb: unpack the control archive."""
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["ar", "-x", str(deb)], cwd=tmp, check=True)
        candidates = sorted(Path(tmp).glob("control.tar*"))
        if not candidates:
            raise RuntimeError(f"no control archive inside {deb.name}")
        control_tar = candidates[0]

        # Python's tarfile handles .gz/.bz2/.xz natively.
        try:
            with tarfile.open(control_tar) as tf:
                member = next(
                    m for m in tf.getmembers() if Path(m.name).name == "control"
                )
                text = tf.extractfile(member).read().decode("utf-8", "replace")
        except (tarfile.TarError, OSError):
            # .zst and other formats: let the system tar autodetect.
            out = subprocess.run(
                ["tar", "-xOf", str(control_tar), "./control"],
                capture_output=True,
                text=True,
                check=True,
            )
            text = out.stdout

    return parse_control(text)


def read_control(deb: Path) -> dict[str, str]:
    return control_from_dpkg(deb) or control_from_archive(deb)


def format_release_date(value: str) -> str:
    try:
        parsed = datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        return value
    return f"{parsed.strftime('%B')} {parsed.day}, {parsed.year}"


def build_sileo_depiction() -> None:
    """Write a native Sileo depiction with a Details and Changelog tab."""
    if not CHANGELOG_FILE.exists():
        print(f"  (skipping Sileo depiction: {CHANGELOG_FILE.name} not found)")
        return

    data = json.loads(CHANGELOG_FILE.read_text(encoding="utf-8"))
    releases = data.get("releases", [])
    latest_version = releases[0]["version"] if releases else ""

    features_html = "".join(f"<li>{html.escape(feature)}</li>" for feature in FEATURES)
    details_markdown = (
        "<style>"
        ".rx{font-size:.85em;line-height:1.5}"
        ".rx p{margin:0 0 .6rem}"
        ".rx ul{margin:.2rem 0 .5rem 1.1rem;padding:0}"
        ".rx li{margin:.15rem 0}"
        "</style>"
        '<div class="rx">'
        "<p>The most awesome TikTok tweak for iOS.</p>"
        "<p><strong>Features</strong></p>"
        f"<ul>{features_html}</ul>"
        "</div>"
    )

    details_tab = {
        "class": "DepictionStackView",
        "tabname": "Details",
        "views": [
            {
                "class": "DepictionMarkdownView",
                "useRawFormat": True,
                "markdown": details_markdown,
            },
            {"class": "DepictionSeparatorView"},
            {
                "class": "DepictionTableTextView",
                "title": "Version",
                "text": latest_version,
            },
            {
                "class": "DepictionTableTextView",
                "title": "Architectures",
                "text": "iphoneos-arm (rootful) · iphoneos-arm64 (rootless)",
            },
            {
                "class": "DepictionTableTextView",
                "title": "License",
                "text": "$4.00 · lifetime",
            },
        ],
    }

    changelog_views: list[dict] = []
    for release in releases:
        changelog_views.append(
            {
                "class": "DepictionLayerView",
                "views": [
                    {
                        "class": "DepictionLabelView",
                        "text": release["version"],
                        "fontWeight": "bold",
                        "fontSize": 16,
                    },
                    {
                        "class": "DepictionLabelView",
                        "text": format_release_date(release["date"]),
                        "fontWeight": "semibold",
                        "fontSize": 16,
                        "textColor": "#696969",
                        "alignment": 2,
                    },
                ],
            }
        )

        lines: list[str] = []
        for group in ("added", "fixed", "changed", "removed"):
            items = release.get("groups", {}).get(group) or []
            if not items:
                continue
            lines.append(f"**{group.capitalize()}**")
            lines.extend(f"- {item}" for item in items)
            lines.append("")

        changelog_views.append(
            {
                "class": "DepictionMarkdownView",
                "markdown": "\n".join(lines).strip(),
            }
        )

    depiction = {
        "class": "DepictionTabView",
        "minVersion": "0.4",
        "tintColor": "#fa500f",
        "tabs": [
            details_tab,
            {
                "class": "DepictionStackView",
                "tabname": "Changelog",
                "views": changelog_views,
            },
        ],
    }

    (REPO / "sileo-depiction.json").write_text(
        json.dumps(depiction, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def description_for(control: dict[str, str]) -> str:
    """Package description shown by Sileo/Cydia: summary + small feature points."""
    if control.get("Package") != "com.raulsaeed.rxtiktok":
        return control.get("Description", "")

    lines = [
        "The most awesome TikTok tweak for iOS.",
        " .",
        " Features:",
    ]
    lines.extend(f" * {feature}" for feature in FEATURES)
    return "\n".join(lines)


def render_entry(entry: dict[str, str]) -> str:
    keys = [k for k in FIELD_ORDER if k in entry]
    keys += [k for k in entry if k not in keys]
    return "\n".join(f"{k}: {entry[k]}" for k in keys)


def build_packages() -> bytes:
    if not DEBS.is_dir():
        raise SystemExit(f"missing directory: {DEBS}")

    debs = sorted(DEBS.glob("*.deb"))
    if not debs:
        raise SystemExit(f"no .deb files found in {DEBS}")

    entries: list[dict[str, str]] = []
    for deb in debs:
        control = read_control(deb)
        data = deb.read_bytes()

        entry = dict(control)
        entry.pop("Installed-Size", None)
        entry["Description"] = description_for(control)
        entry["Depiction"] = DEPICTION_URL
        entry["SileoDepiction"] = SILEO_DEPICTION_URL
        entry["Filename"] = f"./debs/{deb.name}"
        entry["Size"] = str(len(data))
        entry["SHA256"] = hashlib.sha256(data).hexdigest()
        entry.setdefault("Icon", ICON_URL)
        entries.append(entry)

        arch = control.get("Architecture", "?")
        print(f"  {control.get('Package', deb.stem):<28} {control.get('Version', '?'):<8} {arch}")

    entries.sort(key=lambda e: (e["Package"].lower(), e.get("Architecture", ""), e["Version"]))
    body = "\n\n".join(render_entry(e) for e in entries) + "\n"
    return body.encode("utf-8")


def build_release(index_files: list[str]) -> bytes:
    now = format_datetime(datetime.now(timezone.utc), usegmt=True)
    lines = [
        f"Origin: {ORIGIN}",
        f"Label: {LABEL}",
        f"Suite: {SUITE}",
        "Version: 1.0",
        f"Codename: {CODENAME}",
        f"Architectures: {' '.join(ARCHITECTURES)}",
        f"Components: {COMPONENTS}",
        f"Description: {DESCRIPTION}",
        f"Date: {now}",
    ]

    for algorithm, header in (("md5", "MD5Sum"), ("sha1", "SHA1"), ("sha256", "SHA256")):
        lines.append(f"{header}:")
        for name in index_files:
            path = REPO / name
            if not path.exists():
                continue
            digest = hashlib.new(algorithm, path.read_bytes()).hexdigest()
            lines.append(f" {digest} {path.stat().st_size} {name}")

    return ("\n".join(lines) + "\n").encode("utf-8")


def main() -> None:
    REPO.mkdir(parents=True, exist_ok=True)

    print("Reading packages:")
    packages = build_packages()
    build_sileo_depiction()

    (REPO / "Packages").write_bytes(packages)
    (REPO / "Packages.gz").write_bytes(gzip.compress(packages, compresslevel=9, mtime=0))
    (REPO / "Packages.bz2").write_bytes(bz2.compress(packages, compresslevel=9))
    (REPO / "Packages.xz").write_bytes(lzma.compress(packages, preset=9))

    (REPO / "Release").write_bytes(
        build_release(["Packages", "Packages.gz", "Packages.bz2", "Packages.xz"])
    )

    print("\nWrote:")
    for name in (
        "Packages",
        "Packages.gz",
        "Packages.bz2",
        "Packages.xz",
        "Release",
        "sileo-depiction.json",
    ):
        path = REPO / name
        print(f"  {name:<22} {path.stat().st_size:>8} bytes")


if __name__ == "__main__":
    sys.exit(main())
