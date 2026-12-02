import sys
from pathlib import Path

OBJECT_DETECTION_DIR = Path(__file__).resolve().parent
if str(OBJECT_DETECTION_DIR) not in sys.path:
    sys.path.insert(0, str(OBJECT_DETECTION_DIR))

