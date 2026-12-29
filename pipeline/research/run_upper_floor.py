"""A floor for the upper side of the P10-P90 band (docs/model-experiments.md, 2026-12-29).

Recalibrates the saved raw quantiles of the dense backtest (`run_dense_raw.py`) with the same online
offsets as `calibrate_online` and three ways of closing the upper bound:
    before    the P90 is only clamped on the P50 (production until 2026-12-29)
    no_shrink candidate A: the upper offset is never negative
    floor     candidate B: the upper half-width is at least MIN_UPPER_SHARE of the lower one
The "before" band must equal the stored m90, saved before the floor, and "floor" must equal what
`calibrate_online` gives now; both are asserted.

    uv run python research/run_upper_floor.py

Reads research/results/dense_raw_{price,demand}.json. Writes research/results/upper_floor.json. No
database, no network.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from voltia.features import TARGETS, TargetSpec
from voltia.models.backtest import block_bootstrap_ci, bucket_offsets, calibrate_online
from voltia.models.calibration import MIN_UPPER_SHARE, Offset

RESULTS = Path(__file__).parent / "results"
NAMES = {"price": "price_mean_cop_kwh", "demand": "demand_kwh"}
MIN_ORIGINS = 4  # BacktestConfig.min_calibration_origins
BLOCK = 6
CANDIDATES = ("before", "no_shrink", "floor")


def bands(rows: pd.DataFrame, spec: TargetSpec) -> pd.DataFrame:
    """Add p90_<candidate> and, common to the three, lo, mid and calibrated."""
    rows = rows.copy()
    for origin in sorted(rows["origin"].unique()):
        past = rows[(rows["origin"] < origin) & (rows["day"] <= origin) & rows["y"].notna()]
        enough = past["origin"].nunique() >= MIN_ORIGINS
        offsets = bucket_offsets(past, spec) if enough else {}
        here = rows["origin"] == origin
        for label in rows.loc[here, "bucket"].unique():
            sel = here & (rows["bucket"] == label)
            offset = offsets.get(label, Offset())
            q10, q50, q90 = (
                rows.loc[sel, c].to_numpy(dtype=float) for c in ("q10_log", "q50_log", "q90_log")
            )
            lo = np.minimum(q10 - offset.lower, q50)
            upper = {
                "before": np.maximum(q90 + offset.upper, q50),
                "no_shrink": np.maximum(q90 + max(offset.upper, 0.0), q50),
                "floor": np.maximum(q90 + offset.upper, q50 + MIN_UPPER_SHARE * (q50 - lo)),
            }
            rows.loc[sel, "lo"], rows.loc[sel, "mid"] = np.exp(lo), np.exp(q50)
            for name, value in upper.items():
                rows.loc[sel, f"p90_{name}"] = np.exp(value)
        rows.loc[here, "calibrated"] = enough
    return rows


def summarise(part: pd.DataFrame, name: str) -> dict[str, float]:
    error = part["y"] - part[f"p90_{name}"]
    return {
        "pinball_p90": float(np.maximum(0.9 * error, -0.1 * error).mean()),
        "coverage": float(((part["y"] >= part["lo"]) & (part["y"] <= part[f"p90_{name}"])).mean()),
        "share_upper_below_1pct": float(
            ((part[f"p90_{name}"] - part["mid"]) / part["mid"] < 0.01).mean()
        ),
    }


def paired(part: pd.DataFrame, name: str) -> dict[str, float]:
    """P90 pinball of `name` minus "before", per origin, with a block-bootstrap interval."""
    loss = {
        n: np.maximum(0.9 * (part["y"] - part[f"p90_{n}"]), -0.1 * (part["y"] - part[f"p90_{n}"]))
        for n in (name, "before")
    }
    diff = (loss[name] - loss["before"]).groupby(part["origin"]).mean().sort_index().to_numpy()
    low, high = block_bootstrap_ci(diff, BLOCK, draws=5000, seed=7)
    return {"mean_diff": float(diff.mean()), "ci95_low": low, "ci95_high": high}


def main() -> None:
    out: dict[str, object] = {"min_upper_share": MIN_UPPER_SHARE, "block": BLOCK}
    for which, name in NAMES.items():
        rows = pd.DataFrame(json.loads((RESULTS / f"dense_raw_{which}.json").read_text()))
        rows["origin"], rows["day"] = pd.to_datetime(rows["origin"]), pd.to_datetime(rows["day"])
        spec = TARGETS[name]
        frame = bands(rows, spec)

        now = calibrate_online(rows, MIN_ORIGINS, spec)
        assert np.allclose(frame["p90_before"], rows["m90"], rtol=1e-5), "before != stored m90"
        assert np.allclose(frame["p90_floor"], now["m90"], rtol=1e-9), "floor != calibrate_online"

        scored = frame[~frame["warmup"].astype(bool) & frame["y"].notna()]
        groups = {f"{lo}-{hi}": scored[scored["bucket"] == f"{lo}-{hi}"] for lo, hi in spec.buckets}
        groups["all"] = scored
        entry = {
            label: {
                "origins": int(part["origin"].nunique()),
                **{n: summarise(part, n) for n in CANDIDATES},
                "paired_vs_before": {n: paired(part, n) for n in ("no_shrink", "floor")},
            }
            for label, part in groups.items()
        }
        out[which] = entry
        for label, values in entry.items():
            print(which, label, json.dumps(values))
    path = RESULTS / "upper_floor.json"
    path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("wrote", path)


if __name__ == "__main__":
    main()
