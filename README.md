
<div align="center">
  <h1>Flarepick</h1>
</div>

**Flarepick** is a tool made to easily organize your photos into pretty galleries.

<p align="left">
  <img src="https://img.shields.io/badge/Python-3.14-blue">
  <img src="https://img.shields.io/badge/PyQt6-GUI-green">
</p>

## ✨ Features

- 📂  **Folder Browser**  -  Open a folder of JPEG or PNG photos, browse thumbnails and previews, and select multiple photos.
- 🗂️  **Collections**  -  Create, rename, and delete collections. Add photos to a collection or remove them while keeping the original files.
- 🏷️  **EXIF Metadata**  -  View camera make and model, ISO, shutter speed, aperture, focal length, and capture date.
- 🚩 **Pick & Reject** — Pick, reject, or unmark photos and filter a collection by status.
- 🖥️ **Desktop Interface**  —  Manage through a native PyQt6 application.

## ⚙️ Tech Specs

<p align="left">
  <img src="https://img.shields.io/badge/Windows-0078D4?style=for-the-badge&logo=windows&logoColor=white">
  <img src="https://img.shields.io/badge/macOS-000000?style=for-the-badge&logo=apple&logoColor=white">
  <img src="https://img.shields.io/badge/Linux-FCC624?style=for-the-badge&logo=linux&logoColor=black">
</p>


### Installation

You can run *Flarepick* directly from the source code with Python 3.14.

1. Clone the repository.
2. Create a virtual environment and install the dependencies.
   ```bash
   python3.14 -m venv .venv
   .venv/bin/python -m pip install -r requirements.txt
   ```

3. Run the application.
   ```bash
   .venv/bin/python main.py
   ```

### Usage

Click **Open Folder**, select one or more photos, and use **Add to Collection**. You can also use **Add Photos** from within a collection. Use **Previous** and **Next** to switch between photos. The **P**, **X**, and **U** keys pick, reject, and unmark the selection in the photo area.

### Data Storage

Photos remain in their original locations. *Flarepick* stores references to the files.

SQLite stores collections, paths to all added photos, and each photo’s status in a collection. The app continues to use an existing `userdata/flarepick.sqlite3`. New installations store the database in the application data directory.

### Libraries

- PyQt6 - GUI
- sqlite3 - Database
- Pillow - EXIF metadata

### Tests

```bash
.venv/bin/python -m pytest
```

### macOS Build

```bash
.venv/bin/python -m pip install PyInstaller==6.22.3
.venv/bin/python -m PyInstaller --windowed --onedir --name Flarepick \
  --osx-bundle-identifier org.flarepick \
  --specpath build/macos --workpath build/macos --distpath dist/macos main.py
open dist/macos/Flarepick.app
```
