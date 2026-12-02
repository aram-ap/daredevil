"""Puts this folder on sys.path so its tests can import the local modules."""

import sys
from pathlib import Path

REALSENSE_DATA_COLLECTION_DIR = Path(__file__).resolve().parent
if str(REALSENSE_DATA_COLLECTION_DIR) not in sys.path:
    sys.path.insert(0, str(REALSENSE_DATA_COLLECTION_DIR))
