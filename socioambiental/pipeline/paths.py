"""Stable paths independent of the working directory."""
import os
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
RUN = Path(os.environ.get("JALISCO_RUN_DIR", ROOT / "runs" / "manual")).resolve()
TABLE = RUN / "final" / "analytic_table_all_layers.csv"
OOF = RUN / "final" / "oof_predictions_selected_configs.csv"
def output(name):
    path = RUN / name
    path.mkdir(parents=True, exist_ok=True)
    return path
