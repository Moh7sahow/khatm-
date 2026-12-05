"""Settings. Thresholds come from the home test (17 Nov 2026): genuine back-collar matches
scored 27-358 inliers across lighting and devices, other zones scored at most 15.
Recalibrate them with engine/evaluate.py after the Qaisariya data comes in."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("KHATM_DATA", ROOT.parent / "khatm_runtime"))
DB_PATH = DATA_DIR / "khatm.sqlite3"
IMAGES_DIR = DATA_DIR / "images"
FEATURES_DIR = DATA_DIR / "features"

# Public base URL printed in the QR code, e.g. http://192.168.1.20:8000
# If empty, the URL the admin page was opened from is used.
BASE_URL = os.environ.get("KHATM_BASE_URL", "").rstrip("/")

# Decision thresholds (geometric inliers after RANSAC)
MATCH_MIN_INLIERS = int(os.environ.get("KHATM_MATCH", 25))
RETAKE_MIN_INLIERS = int(os.environ.get("KHATM_RETAKE", 15))   # between this and MATCH -> ask for a retake
MIN_COVERAGE = float(os.environ.get("KHATM_COVERAGE", 0.2))  # genuine: 0.34+, shifted repeats: <= 0.14
EARLY_STOP_INLIERS = 80                                         # good enough, skip remaining references

# Cohort check (field test 27 Nov): different bishts reached up to 54 inliers on shared generic
# texture (comb-teeth edges, satin stitches). A match between MATCH and STRONG must also beat every
# other known bisht by COHORT_RATIO, because that shared texture matches all bishts about equally.
STRONG_INLIERS = int(os.environ.get("KHATM_STRONG", 150))
COHORT_RATIO = float(os.environ.get("KHATM_COHORT_RATIO", 2.5))
MIN_COVERAGE_COHORT = float(os.environ.get("KHATM_COVERAGE_COHORT", 0.1))  # narrow-strip matches need the cohort
COHORT_FLOOR = 5            # treat tiny cohort scores as this, so 12 vs 2 is not "6x better"
COHORT_MAX_BISHTS = 8       # at most this many other bishts are compared (keeps it to a few seconds)
SEED_DIR = Path(os.environ.get("KHATM_SEED", ROOT.parent / "deploy" / "cohort" / "images"))
COHORT_DIR = Path(os.environ.get("KHATM_COHORT", ROOT.parent / "deploy" / "cohort" / "features"))

# Quality gate
MIN_BLUR = 120.0          # Laplacian variance; home photos were 840-2700
MAX_GLARE = 0.08          # fraction of saturated pixels; home photos were < 0.01
MIN_ZARI_FRACTION = 0.06  # at least this share of the frame must be gold zari
