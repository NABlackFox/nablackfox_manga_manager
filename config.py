"""Settings shared by the terminal app and the local web pages."""
import os
from pathlib import Path

from dotenv import load_dotenv

# Folder that holds main.py. Data files (webp_converted.json, .reader_cache) stay here.
PROJECT_ROOT = Path(__file__).resolve().parent
load_dotenv(PROJECT_ROOT / ".env")

# Mother folder: one folder per author, each holding the manga folders.
MANGA_ROOT = Path(os.getenv("MANGA_ROOT", str(PROJECT_ROOT / "manga"))).expanduser()

# The key for the Download page, a password. Taken out of the environment, so no program started from here gets it.
NHENTAI_API_KEY = os.environ.pop("NHENTAI_API_KEY", "").strip()

# Where downloaded zip files are picked up from (by Admin > Grab zip file).
ZIP_SOURCE_FOLDER = Path(
    os.getenv("ZIP_SOURCE_FOLDER", str(Path.home() / "Downloads"))
).expanduser()
