#!/usr/bin/env python3
"""
iPhone Backup Explorer
Analyze what's eating space in your iPhone backup, then selectively export.

Requirements: Python 3.9+, macOS
Permission: Terminal needs Full Disk Access (System Settings > Privacy & Security > Full Disk Access)

Usage:
  python3 iphone_backup_explorer.py                        # Interactive mode
  python3 iphone_backup_explorer.py --export Photos Videos  # Export specific categories
  python3 iphone_backup_explorer.py --output ~/Desktop/Out  # Custom output location
  python3 iphone_backup_explorer.py --analyze-only          # Just show breakdown, no export
"""

import sqlite3
import shutil
import os
import sys
import argparse
import plistlib
from pathlib import Path
from collections import defaultdict
from datetime import datetime
from typing import Optional

# ─── CONFIG ───────────────────────────────────────────────────────────────────

BACKUP_PATH = Path.home() / "Library/Application Support/MobileSync/Backup"

# Default output: Desktop folder with today's date
DEFAULT_OUTPUT = Path.home() / "Desktop" / (datetime.now().strftime("%Y%m%d") + "_iPhoneBackupExport")

# Categories with keywords matched against "domain/relativePath"
CATEGORIES = {
    "Photos":       ["CameraRollDomain/DCIM", "CameraRollDomain/PhotoData", "MediaDomain/DCIM", "MediaDomain/PhotoData"],
    "Videos":       [],  # matched by extension below
    "Audio":        [],  # matched by extension below
    "WhatsApp":     ["AppDomainGroup-group.net.whatsapp", "AppDomain-net.whatsapp"],
    "Telegram":     ["AppDomain-ph.telegra", "AppDomainGroup-group.ph.telegra"],
    "Messages":     ["HomeDomain/Library/SMS", "MediaDomain/Library/SMS"],
    "Contacts":     ["HomeDomain/Library/AddressBook"],
    "Voice Memos":  ["MediaDomain/Recordings", "com.apple.VoiceMemos"],
    "Notes":        ["AppDomainGroup-group.com.apple.notes", "NoteStore"],
    "Safari":       ["com.apple.mobilesafari", "SafariDomain"],
    "Mail":         ["com.apple.mobilemail", "HomeDomain/Library/Mail"],
    "Health":       ["com.apple.Health", "HealthDomain"],
    "Call History": ["HomeDomain/Library/CallHistoryDB"],
    "Calendars":    ["HomeDomain/Library/Calendar"],
    "App Data":     ["AppDomain-", "AppDomainGroup-"],
}

VIDEO_EXTENSIONS = {".mov", ".mp4", ".m4v", ".avi", ".mkv", ".3gp", ".webm"}
PHOTO_EXTENSIONS = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".gif", ".tiff", ".raw", ".dng", ".webp", ".cr2", ".nef"}
AUDIO_EXTENSIONS = {".m4a", ".mp3", ".wav", ".aac", ".flac", ".ogg", ".wma"}

# ─── HELPERS ──────────────────────────────────────────────────────────────────

def fmt_size(size_bytes):
    """Human-readable file size."""
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if abs(size_bytes) < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} PB"


def get_backup_info(backup_folder: Path) -> dict:
    """Read Info.plist for backup metadata."""
    info_plist = backup_folder / "Info.plist"
    info = {}
    if info_plist.exists():
        try:
            with open(info_plist, "rb") as f:
                plist = plistlib.load(f)
            info["device_name"] = plist.get("Device Name", "Unknown")
            info["product_type"] = plist.get("Product Type", "Unknown")
            info["ios_version"] = plist.get("Product Version", "Unknown")
            info["last_backup"] = plist.get("Last Backup Date", None)
            info["serial"] = plist.get("Serial Number", "")
        except Exception:
            pass
    return info


def classify_file(domain: str, relative_path: str) -> str:
    """Classify a file into a category."""
    full_path = f"{domain}/{relative_path}"
    ext = Path(relative_path).suffix.lower()

    # Media types get pulled out by extension regardless of domain
    if ext in VIDEO_EXTENSIONS:
        return "Videos"
    if ext in PHOTO_EXTENSIONS:
        return "Photos"
    if ext in AUDIO_EXTENSIONS:
        return "Audio"

    # Check each category's keywords
    for category, keywords in CATEGORIES.items():
        for kw in keywords:
            if kw.lower() in full_path.lower():
                return category

    return "Other"


def detect_google_drive() -> Optional[Path]:
    """Auto-detect Google Drive mount point."""
    cloud_storage = Path.home() / "Library/CloudStorage"
    if not cloud_storage.exists():
        return None
    for folder in cloud_storage.iterdir():
        if folder.name.startswith("GoogleDrive-") and folder.is_dir():
            my_drive = folder / "My Drive"
            if my_drive.exists():
                return my_drive
    return None


def resolve_output_path(user_output: Optional[str]) -> Path:
    """Pick the best output location."""
    if user_output:
        output = Path(user_output)
        print(f"\n  Output: {output}")
        return output

    # Try Google Drive first
    gdrive = detect_google_drive()
    if gdrive:
        output = gdrive / (datetime.now().strftime("%Y%m%d") + "_iPhoneBackupExport")
        print(f"\n  Google Drive detected: exporting to cloud (saves local disk)")
        print(f"  -> {output}")
        return output

    print(f"\n  No Google Drive found, will export to Desktop")
    print(f"  -> {DEFAULT_OUTPUT}")
    return DEFAULT_OUTPUT


# ─── CORE FUNCTIONS ───────────────────────────────────────────────────────────

def list_backups():
    """Find all iPhone backups."""
    backups = []
    if not BACKUP_PATH.exists():
        return backups

    for folder in sorted(BACKUP_PATH.iterdir()):
        if not folder.is_dir():
            continue
        manifest = folder / "Manifest.db"
        if manifest.exists():
            info = get_backup_info(folder)
            backups.append({"path": folder, "info": info})
    return backups


def pick_backup() -> Path:
    """Let user pick a backup."""
    backups = list_backups()

    if not backups:
        print("\n  No backups found.")
        print("  Possible reasons:")
        print("    1. Terminal doesn't have Full Disk Access")
        print("       -> System Settings > Privacy & Security > Full Disk Access > enable Terminal")
        print("    2. No local backups exist (maybe using iCloud backup)")
        print(f"    3. Backups are in a different location than: {BACKUP_PATH}")
        sys.exit(1)

    print("\n  Found iPhone Backups:\n")
    for i, b in enumerate(backups):
        info = b["info"]
        name = info.get("device_name", "Unknown Device")
        ios = info.get("ios_version", "?")
        last = info.get("last_backup")
        last_str = last.strftime("%Y-%m-%d %H:%M") if last else "unknown date"
        short_id = b["path"].name[:12] + "..."
        print(f"  [{i+1}] {name} (iOS {ios}) — backed up {last_str}")
        print(f"      ID: {short_id}")

    if len(backups) == 1:
        print(f"\n  Using the only backup found.")
        return backups[0]["path"]

    choice = input(f"\n  Pick a backup [1-{len(backups)}]: ").strip()
    try:
        idx = int(choice) - 1
        if 0 <= idx < len(backups):
            return backups[idx]["path"]
    except ValueError:
        pass
    print("  Invalid choice.")
    sys.exit(1)


def read_manifest(backup_folder: Path) -> list[dict]:
    """Read all file entries from Manifest.db and get actual file sizes from disk."""
    manifest_db = backup_folder / "Manifest.db"
    conn = sqlite3.connect(manifest_db)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT fileID, domain, relativePath, flags
        FROM Files
        WHERE relativePath != ''
        ORDER BY domain, relativePath
    """)
    rows = cursor.fetchall()
    conn.close()

    files = []
    print(f"  Reading {len(rows):,} entries from manifest...")

    for file_id, domain, rel_path, flags in rows:
        if flags == 2:  # directory entry
            continue

        # Actual file on disk
        src = backup_folder / file_id[:2] / file_id
        size = 0
        if src.exists():
            try:
                size = src.stat().st_size
            except OSError:
                pass

        files.append({
            "file_id": file_id,
            "domain": domain,
            "path": rel_path,
            "size": size,
            "category": classify_file(domain, rel_path),
            "ext": Path(rel_path).suffix.lower(),
        })

    return files


def analyze(files: list[dict]):
    """Print a full breakdown of what's in the backup."""

    total_size = sum(f["size"] for f in files)
    total_count = len(files)

    # ── By Category ──
    cat_size = defaultdict(int)
    cat_count = defaultdict(int)
    for f in files:
        cat_size[f["category"]] += f["size"]
        cat_count[f["category"]] += 1

    print(f"\n  {'='*58}")
    print(f"  STORAGE BREAKDOWN BY CATEGORY")
    print(f"  {'='*58}")
    print(f"  {'Category':<22} {'Size':>10} {'Files':>8}  {'%':>5}")
    print(f"  {'-'*58}")

    for cat in sorted(cat_size, key=cat_size.get, reverse=True):
        pct = (cat_size[cat] / total_size * 100) if total_size else 0
        bar = "#" * int(pct / 3)
        print(f"  {cat:<22} {fmt_size(cat_size[cat]):>10} {cat_count[cat]:>8}  {pct:>4.1f}% {bar}")

    print(f"  {'-'*58}")
    print(f"  {'TOTAL':<22} {fmt_size(total_size):>10} {total_count:>8}")

    # ── By File Extension (top 15) ──
    ext_size = defaultdict(int)
    ext_count = defaultdict(int)
    for f in files:
        ext = f["ext"] if f["ext"] else "(no ext)"
        ext_size[ext] += f["size"]
        ext_count[ext] += 1

    print(f"\n  {'='*58}")
    print(f"  TOP FILE TYPES BY SIZE")
    print(f"  {'='*58}")
    print(f"  {'Extension':<15} {'Size':>10} {'Files':>8}  {'%':>5}")
    print(f"  {'-'*58}")

    for ext in sorted(ext_size, key=ext_size.get, reverse=True)[:15]:
        pct = (ext_size[ext] / total_size * 100) if total_size else 0
        print(f"  {ext:<15} {fmt_size(ext_size[ext]):>10} {ext_count[ext]:>8}  {pct:>4.1f}%")

    # ── By Domain (top 15) ──
    dom_size = defaultdict(int)
    dom_count = defaultdict(int)
    for f in files:
        domain = f["domain"]
        dom_size[domain] += f["size"]
        dom_count[domain] += 1

    print(f"\n  {'='*58}")
    print(f"  TOP APP DOMAINS BY SIZE")
    print(f"  {'='*58}")
    print(f"  {'Domain':<40} {'Size':>10}")
    print(f"  {'-'*58}")

    for dom in sorted(dom_size, key=dom_size.get, reverse=True)[:15]:
        pct = (dom_size[dom] / total_size * 100) if total_size else 0
        short = dom if len(dom) <= 40 else dom[:37] + "..."
        print(f"  {short:<40} {fmt_size(dom_size[dom]):>10}  {pct:>4.1f}%")

    # ── Largest individual files (top 20) ──
    print(f"\n  {'='*58}")
    print(f"  LARGEST FILES")
    print(f"  {'='*58}")

    biggest = sorted(files, key=lambda f: f["size"], reverse=True)[:20]
    for f in biggest:
        name = Path(f["path"]).name
        if len(name) > 35:
            name = name[:32] + "..."
        print(f"  {fmt_size(f['size']):>10}  {name:<35}  [{f['category']}]")

    return cat_size, cat_count


def export_category(files: list[dict], backup_folder: Path, category: str, output_path: Path):
    """Export files from one category."""
    cat_files = [f for f in files if f["category"] == category]
    if not cat_files:
        print(f"  No files in category '{category}'")
        return

    total_size = sum(f["size"] for f in cat_files)
    print(f"\n  Exporting {len(cat_files):,} files ({fmt_size(total_size)}) from '{category}'...")

    dest_base = output_path / category
    dest_base.mkdir(parents=True, exist_ok=True)

    copied = 0
    errors = 0

    for i, f in enumerate(cat_files):
        src = backup_folder / f["file_id"][:2] / f["file_id"]
        if not src.exists():
            errors += 1
            continue

        # Preserve directory structure under category
        dest_dir = dest_base / Path(f["path"]).parent
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_file = dest_dir / Path(f["path"]).name

        # Avoid overwriting
        if dest_file.exists():
            stem = Path(f["path"]).stem
            suffix = Path(f["path"]).suffix
            dest_file = dest_dir / f"{stem}_{f['file_id'][:6]}{suffix}"

        try:
            shutil.copy2(src, dest_file)
            copied += 1
        except Exception:
            errors += 1

        if (i + 1) % 200 == 0:
            pct = (i + 1) / len(cat_files) * 100
            print(f"    {pct:.0f}% ({i+1}/{len(cat_files)})...", end="\r")

    print(f"  Done: {copied:,} files copied, {errors} skipped        ")
    print(f"  Location: {dest_base}")


def interactive_menu(files: list[dict], backup_folder: Path, cat_size: dict, cat_count: dict, output: Path):
    """Let user choose what to do after analysis."""

    categories = sorted(cat_size.keys(), key=lambda c: cat_size[c], reverse=True)

    while True:
        print(f"\n  {'='*58}")
        print(f"  ACTIONS")
        print(f"  {'='*58}")
        print(f"  [0] Exit")
        for i, cat in enumerate(categories):
            print(f"  [{i+1}] Export '{cat}' ({fmt_size(cat_size[cat])}, {cat_count[cat]:,} files)")
        print(f"  [a] Export ALL categories")
        print(f"  [p] Export Photos + Videos only")
        print(f"  [r] Re-show analysis")

        choice = input(f"\n  Choose: ").strip().lower()

        if choice == "0" or choice == "q":
            print("  Done.")
            break
        elif choice == "r":
            analyze(files)
        elif choice == "p":
            pv_size = cat_size.get("Photos", 0) + cat_size.get("Videos", 0)
            pv_count = cat_count.get("Photos", 0) + cat_count.get("Videos", 0)
            print(f"\n  Photos + Videos: {fmt_size(pv_size)}, {pv_count:,} files")
            print(f"  Destination: {output}")
            confirm = input(f"  Start export? [y/n]: ").strip().lower()
            if confirm == "y":
                if cat_count.get("Photos", 0):
                    export_category(files, backup_folder, "Photos", output)
                if cat_count.get("Videos", 0):
                    export_category(files, backup_folder, "Videos", output)
                print(f"\n  Done! Check: {output}")
        elif choice == "a":
            total = sum(cat_size.values())
            confirm = input(f"  This will copy {fmt_size(total)} to {output}. Continue? [y/n]: ").strip().lower()
            if confirm == "y":
                for cat in categories:
                    export_category(files, backup_folder, cat, output)
                print(f"\n  All done! Files at: {output}")
        else:
            try:
                idx = int(choice) - 1
                if 0 <= idx < len(categories):
                    cat = categories[idx]
                    export_category(files, backup_folder, cat, output)
                else:
                    print("  Invalid choice.")
            except ValueError:
                print("  Invalid choice.")


# ─── MAIN ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Analyze and export files from local iPhone backups on macOS.",
        epilog="Examples:\n"
               "  python3 iphone_backup_explorer.py                          # Interactive mode\n"
               "  python3 iphone_backup_explorer.py --analyze-only           # Just show breakdown\n"
               "  python3 iphone_backup_explorer.py --export Photos Videos   # Export specific categories\n"
               "  python3 iphone_backup_explorer.py --export Photos --output ~/Desktop/MyExport\n",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--export", nargs="+", metavar="CATEGORY",
        help="Export specific categories without interactive menu. "
             "Valid categories: Photos, Videos, Audio, WhatsApp, Telegram, "
             "Messages, Contacts, Notes, Safari, Mail, Health, Calendars, "
             "'Voice Memos', 'Call History', 'App Data', Other"
    )
    parser.add_argument(
        "--output", "-o", metavar="PATH",
        help="Output directory. Default: Google Drive if available, else Desktop."
    )
    parser.add_argument(
        "--analyze-only", action="store_true",
        help="Only show the backup analysis, don't export anything."
    )

    args = parser.parse_args()

    print()
    print("  " + "=" * 50)
    print("  iPhone Backup Explorer")
    print("  " + "=" * 50)

    if not BACKUP_PATH.exists():
        print(f"\n  Backup directory not found: {BACKUP_PATH}")
        print("  Make sure you have a local iPhone backup via Finder.")
        sys.exit(1)

    backup_folder = pick_backup()
    info = get_backup_info(backup_folder)
    if info:
        name = info.get("device_name", "")
        ios = info.get("ios_version", "")
        if name:
            print(f"\n  Device: {name} (iOS {ios})")

    print(f"\n  Reading backup manifest...")
    files = read_manifest(backup_folder)
    print(f"  Found {len(files):,} files")

    cat_size, cat_count = analyze(files)

    if args.analyze_only:
        print("\n  Analysis complete (--analyze-only mode).")
        return

    output = resolve_output_path(args.output)

    if args.export:
        total_size = sum(f["size"] for f in files if f["category"] in args.export)
        total_count = sum(1 for f in files if f["category"] in args.export)

        print(f"\n  Exporting {len(args.export)} categories: {', '.join(args.export)}")
        print(f"  Total: {fmt_size(total_size)}, {total_count:,} files")
        print(f"  Destination: {output}\n")

        for cat in args.export:
            export_category(files, backup_folder, cat, output)

        print(f"\n  All done! Files at: {output}")
    else:
        interactive_menu(files, backup_folder, cat_size, cat_count, output)


if __name__ == "__main__":
    main()
