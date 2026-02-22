# iPhone Backup Explorer

A macOS command-line tool to analyze and selectively export files from local iPhone backups. No dependencies beyond Python 3.9+.

## What it does

1. **Finds** local iPhone backups on your Mac
2. **Analyzes** what's in them — breaks down by category, file type, app domain, and largest files
3. **Exports** selected categories to a destination (Google Drive, Desktop, or any folder)

Files are exported with their **original names and directory structure**, not as SHA1 hashes.

## Prerequisites

- **macOS** (reads backups created by Finder/iTunes)
- **Python 3.9+** (pre-installed on macOS)
- **Full Disk Access** for Terminal — required to read backup files

### Granting Full Disk Access

1. Open **System Settings** > **Privacy & Security** > **Full Disk Access**
2. Click **+** and add **Terminal** (or your terminal app)
3. Restart Terminal

### Creating a local backup

1. Connect your iPhone to your Mac via USB
2. Open **Finder** and select your iPhone in the sidebar
3. Under "Backups", select **Back up all of the data on your iPhone to this Mac**
4. Click **Back Up Now**

## Usage

### Interactive mode (recommended for first use)

```bash
python3 iphone_backup_explorer.py
```

This will:
- Auto-detect your backup(s)
- Show a full storage breakdown
- Present a menu to export categories one at a time

### Analyze only (no export)

```bash
python3 iphone_backup_explorer.py --analyze-only
```

### Export specific categories

```bash
# Export photos and videos
python3 iphone_backup_explorer.py --export Photos Videos

# Export everything important
python3 iphone_backup_explorer.py --export Photos Videos Audio WhatsApp Notes

# Export to a specific folder
python3 iphone_backup_explorer.py --export Photos Videos --output ~/Desktop/MyExport
```

### Available categories

| Category | What's included |
|---|---|
| **Photos** | Camera roll photos (.jpg, .heic, .png, etc.) |
| **Videos** | Camera roll videos (.mov, .mp4, etc.) |
| **Audio** | Audio files (.m4a, .mp3, .wav, etc.) |
| **WhatsApp** | Chats, media, and app data |
| **Telegram** | Chats and media |
| **Messages** | iMessage / SMS data |
| **Contacts** | Address book |
| **Notes** | Apple Notes |
| **Voice Memos** | Voice recordings |
| **Calendars** | Calendar data |
| **Safari** | Bookmarks and browsing data |
| **Mail** | Email data |
| **Health** | Health app data |
| **Call History** | Phone call records |
| **App Data** | All other app data |
| **Other** | System files, databases, configs |

## Output location

The tool picks an output location in this order:

1. **`--output` flag** — if you specify one, it uses that
2. **Google Drive** — if Google Drive Desktop is installed, exports there (syncs to cloud without using extra local disk)
3. **Desktop** — fallback to `~/Desktop/YYYYMMDD_iPhoneBackupExport/`

Export folder structure:
```
YYYYMMDD_iPhoneBackupExport/
  Photos/
    DCIM/100APPLE/IMG_1234.HEIC
    ...
  Videos/
    DCIM/100APPLE/IMG_5678.MOV
    ...
  WhatsApp/
    Message/Media/...
    ...
```

## Tips

- **Google Drive export**: Files are written to the local Google Drive folder, then synced to the cloud by the Google Drive Desktop app. Once synced, you can right-click the folder > disable "Available offline" to free local space.
- **Large backups**: A typical iPhone backup is 30-100 GB. Export can take 10-30 minutes depending on disk speed.
- **Duplicate handling**: If a filename already exists at the destination, the tool appends a short hash to avoid overwriting.
- **Safe to re-run**: The tool copies files (doesn't move them). Your original backup is never modified.
