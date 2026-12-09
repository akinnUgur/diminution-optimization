"""Project-wide constants and paths (all paths relative to the repo root)."""

from pathlib import Path

SEED = 42

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "processed"
RESULTS_DIR = ROOT / "results"
FIGURES_DIR = ROOT / "figures"

TABLES_PATH = DATA_DIR / "tables.json"
EVENT_TABLES_PATH = DATA_DIR / "event_tables.json"    # event model (src/event)
THEMES_PATH = DATA_DIR / "themes.json"
DATA_STATS_PATH = RESULTS_DIR / "data_stats.csv"

TICKS_PER_MEASURE = 16          # Q = 16 (one tick = one sixteenth note)
TICKS_PER_QUARTER = 4

N_TEST = 40                     # Essen main test set size
N_BACH = 10                     # Bach chorale style-test size
TEST_MAX_MEASURES = 8           # test themes are truncated to this many measures
STORE_MAX_MEASURES = 16         # stored theme length (scaling experiment needs 16)
MIN_MEASURES = 2

ALPHA = 0.1                     # add-alpha smoothing of the pitch bigram table (and of event durations)
D_MAX = 16                      # event model: longest note or rest event, in ticks

# Pitch classes after transposition to C major / A minor.
MAJOR_SCALE = frozenset({0, 2, 4, 5, 7, 9, 11})
MINOR_SCALE = frozenset({9, 11, 0, 2, 4, 5, 7, 8})  # A natural minor + G# (leading tone)


def scale_of(mode: str) -> frozenset:
    if mode == "major":
        return MAJOR_SCALE
    if mode == "minor":
        return MINOR_SCALE
    raise ValueError(f"unknown mode: {mode!r}")
