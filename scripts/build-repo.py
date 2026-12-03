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
FEATURES_FILE = REPO / "features.json"

FEATURE_GROUPS = [
    (
        "Ads & content filtering",
        [
            "Hide all ads and TikTok referral ads",
            "Enhanced ad-block filtering (Following, DMs, Profiles)",
            "Block MovieTok, AI-generated and App Store content",
            "Block location and movie ads",
            "Block specific TikTok sounds",
            "Remove sticker recommendations",
            "Skip creator commission posts",
            "Skip friend recommendation posts",
        ],
    ),
    (
        "Downloads & media",
        [
            "Download photos and videos from posts and stories",
            "Download photos, stickers and GIFs from comments",
            "Hold to download comment photos and stickers",
            "Download live photos as videos (posts and comments)",
            "Download DM media",
            "HD downloads up to 4K 60FPS HDR",
            "HD private video downloading",
            "Save photos and videos with sound",
            "Save photos and videos without watermarks",
            "Save drafts and posts without watermarks",
            "Save profile pictures",
            "Copy embedded TikTok links",
            "Custom share sheet with save location",
            "Custom share panel (downloads, links, post info, playback)",
            "Customizable download menu (hide and reorder)",
            "Custom photo and video default download actions",
            "Quick download actions (hold for menu)",
            "New media download progress style",
            "Custom offline download limit",
            "Download haptic feedback",
        ],
    ),
    (
        "Stories",
        [
            "Auto story downloads",
            "Story browsing and export by creator",
            "Story player with pinch and double-tap zoom",
            "Story save queue with retry",
            "Mark stories as seen or viewed locally",
            "Disable story photo auto-advance",
            "Story video looping",
            "Story like confirmation",
            "Anonymous story viewing",
        ],
    ),
    (
        "Feed & navigation",
        [
            "Custom feed rules",
            "Feed layout controls (likes, comments, share, favorites, avatar, music, username, caption, audio title, Tako, top bar)",
            "Hide feed tabs and reorder swipe tabs",
            "Hide tab bar tabs (Home, Friends/Discover, Inbox, Profile)",
            "Hide + / camera button and Friends/Inbox badges",
            "Remove Shop videos, Find Similar and Tako AI buttons",
            "Disable double-tap on feed and stories",
            "Disable live streams from FYP",
            "Start in Following tab",
            "Stop auto-repeat and auto-play next video",
            "Show post progress bar (pie style)",
            "Native auto-scroll with toggle for unsupported regions",
            "Change live button's function",
            "Show usernames instead of nicknames",
            "Hide UI buttons",
            "Transparent comments",
        ],
    ),
    (
        "Comments",
        [
            "Comment photos and stickers",
            "GIF and photo buttons in comments",
            "Copy comments without usernames",
            "Disable comment tooltips",
            "Translation button under all comments",
            "Add comment as post or story",
            "Multi emoji bar",
            "Hide emoji bar",
            "Comment liking and dislike confirmations",
        ],
    ),
    (
        "Profiles & stats",
        [
            "Post stats (resolution, play/like/comment/favorite/share counts, upload region)",
            "Copy profile bio",
            "View video like count, upload date and user post count",
            "Expanded profile information (region, counts, dates)",
            "Profile backgrounds",
            "Profile layout (Default / New / Old UI)",
            "Show upload region flags",
            "Account region info in Video Info",
            "Spoof follower/following count",
            "Fake likes count",
            "Spoof verified profile",
            "Detailed device info in TikTok settings",
            "Show all hidden TikTok settings",
            "American date format and upload date in FYP",
        ],
    ),
    (
        "DMs & chats",
        [
            "Voice messages in DMs",
            "Upload custom voice messages",
            "View DMs anonymously",
            "Anonymous activity status",
            "Mark as read upon reply",
            "Inbox mark all as read",
            "Mark as seen button in DMs and group chats",
            "Chat streak information",
            "Enable streaks and pets",
            "Hatch a streak pet",
            "Disable typing indicator",
            "Disable AI-generated replies",
            "Call confirmation",
            "Hide call button in chats",
            "Hide favorites star in chats",
            "Exact last seen time",
            "Keep deleted messages with indicators",
            "Remove report flag in DMs",
        ],
    ),
    (
        "Privacy & security",
        [
            "Anonymous profile viewing",
            "Hide RX elements in screenshots",
            "Disable screenshot and screen recording detection in DMs",
            "Disable sensitive content warning",
            "Disable warnings and surveys",
            "App passcode / Face ID / Touch ID lock",
            "Erase all TikTok data",
        ],
    ),
    (
        "Playback",
        [
            "Always-on Picture in Picture",
            "Playback speed up to 3x",
            "Remember playback speed",
            "Audio-only playback with screen off",
            "Play in native player",
            "Persistent clear display",
        ],
    ),
    (
        "Confirmations",
        [
            "Post liking confirmation",
            "Comment liking confirmation",
            "Dislike comment confirmation",
            "Profile follow confirmation",
            "Confirmation for quick sharing",
            "Confirmation for quick reposting",
            "Customizable repost text",
        ],
    ),
    (
        "Region & system",
        [
            "Region changing",
            "Bypass Russia ban (Belarus, no VPN)",
            "Bypass TikTok force-login restriction",
            "Bypass follow count search limit (5k)",
            "Import, export and reset RX settings",
            "Save RX config to Keychain",
            "IPA update checker",
            "Auto-fetch new localizations",
            "Localization support (13 languages)",
            "Instant settings language change",
            "Auto-clear history (60s)",
            "Open TikTok links in-app",
        ],
    ),
    (
        "Interface & personalization",
        [
            "Liquid Glass styling for iOS 26",
            "Custom fonts and font library (.ttf/.otf/.ttc)",
            "Accent color override",
            "OLED keyboard",
            "Enable Flex debugging mode",
        ],
    ),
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


def load_feature_groups() -> list[tuple[str, list[str]]]:
    """Feature groups from repo/features.json (the tweak's settings), with fallback."""
    if FEATURES_FILE.exists():
        data = json.loads(FEATURES_FILE.read_text(encoding="utf-8"))
        groups = [
            (group["name"], group["features"])
            for group in data.get("groups", [])
            if group.get("features")
        ]
        if groups:
            return groups
    return FEATURE_GROUPS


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

    features_html = ""
    for group, features in load_feature_groups():
        items = "".join(f"<li>{html.escape(feature)}</li>" for feature in features)
        features_html += f"<p><strong>{html.escape(group)}</strong></p><ul>{items}</ul>"

    details_markdown = (
        "<style>"
        ".rx{line-height:1.5}"
        ".rx p{margin:.7rem 0 .3rem}"
        ".rx ul{margin:.2rem 0 .6rem 1.1rem;padding:0}"
        ".rx li{margin:.15rem 0}"
        "</style>"
        '<div class="rx">'
        "<p>The most awesome TikTok tweak for iOS.</p>"
        "<p><strong>Features</strong></p>"
        f"{features_html}"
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
                "text": "rootful + rootless",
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
    """Package description shown by Sileo/Cydia: summary + feature points."""
    if control.get("Package") != "com.raulsaeed.rxtiktok":
        return control.get("Description", "")

    lines = [
        "The most awesome TikTok tweak for iOS.",
        " .",
        " Features:",
    ]
    for group, features in load_feature_groups():
        lines.append(f" * {group}")
        lines.extend(f"   - {feature}" for feature in features)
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
