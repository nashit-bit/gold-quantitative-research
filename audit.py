"""Public, ledger-level research audit. Adapted from TradeSquire's historical
validation routines (Stages 38/38C). No signal formation or live broker code.
All equity figures are simulated at trade closes, not executable performance.
"""
from __future__ import annotations

import argparse
import csv
from datetime import date
import hashlib
import json
import math
from pathlib import Path
import re

import numpy as np

ROOT = Path(__file__).resolve().parent
START = date(2010, 6, 6)
END = date(2026, 7, 1)
YEARS = (END - START).days / 365.25
BASELINE_RISK = 0.0085
SEED = 380085
BLOCK_LENGTHS = (5, 20, 60)
BATCH_SIZE = 200


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_returns(path: Path) -> tuple[list[str], np.ndarray]:
    """Accept only the three deliberately public fields, in original order."""
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != ["sequence", "exit_month_utc", "return_r"]:
            raise ValueError("Expected sequence,exit_month_utc,return_r")
        months, values = [], []
        for i, row in enumerate(reader, 1):
            if None in row or int(row["sequence"]) != i:
                raise ValueError(f"Invalid sequence or excess fields at row {i}")
            month = row["exit_month_utc"]
            if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
                raise ValueError(f"Invalid UTC exit month at row {i}")
            if months and month < months[-1]:
                raise ValueError(f"Exit months out of order at row {i}")
            value = float(row["return_r"])
            if not math.isfinite(value):
                raise ValueError(f"Non-finite return at row {i}")
            months.append(month)
            values.append(value)
    if not values:
        raise ValueError("Empty ledger")
    return months, np.array(values, dtype=np.float64)


def validate_risk(r: np.ndarray, risk: float) -> None:
    if r.ndim != 1 or not r.size or not np.isfinite(r).all():
        raise ValueError("Expected a nonempty 1-D finite return series")
    if not math.isfinite(risk) or not 0 < risk <= 1:
        raise ValueError("Risk must be a fraction in (0, 1]")
    # Reject a nonpositive equity factor rather than hide model insolvency.
    if (1.0 + risk * r <= 0).any():
        raise ValueError("A return would make equity nonpositive")


def equity_path(r: np.ndarray, risk: float) -> np.ndarray:
    validate_risk(r, risk)
    return np.r_[1.0, np.cumprod(1.0 + risk * r)]


def metrics(r: np.ndarray, risk: float, years: float = YEARS) -> dict:
    if not math.isfinite(years) or years <= 0:
        raise ValueError("Years must be positive")
    equity = equity_path(r, risk)
    drawdown = equity / np.maximum.accumulate(equity) - 1.0
    gross_profit = float(r[r > 0].sum())
    gross_loss = float(-r[r < 0].sum())
    streak = max_streak = 0
    for value in r:
        streak = streak + 1 if value < 0 else 0
        max_streak = max(max_streak, streak)
    return {
        "trades": int(r.size),
        "net_r": float(r.sum()),
        "mean_r": float(r.mean()),
        "win_rate_pct": float(100 * np.mean(r > 0)),
        "profit_factor": gross_profit / gross_loss if gross_loss else None,
        "risk_fraction": risk,
        "final_equity_multiple": float(equity[-1]),
        "cagr_pct": float(100 * (equity[-1] ** (1.0 / years) - 1)),
        "max_drawdown_pct": float(100 * drawdown.min()),
        "max_loss_streak": max_streak,
    }


def omit_best(r: np.ndarray, count: int) -> np.ndarray:
    """Remove winners ex post; retain chronological order, no replacement."""
    if not 0 <= count < len(r) or count > np.count_nonzero(r > 0):
        raise ValueError("Removal count must leave trades and not exceed winners")
    order = np.argsort(-r, kind="stable")
    keep = np.ones(len(r), dtype=bool)
    keep[order[:count]] = False
    return r[keep]


def circular_indices(rng: np.random.Generator, batch: int, n: int,
                     block: int) -> np.ndarray:
    """Original circular moving-block method; trim to n consecutive observations."""
    if batch < 1 or n < 1 or not 1 <= block <= n:
        raise ValueError("Invalid shape or block length")
    starts = rng.integers(0, n, size=(batch, math.ceil(n / block)), dtype=np.int32)
    offsets = np.arange(block, dtype=np.int32)
    return ((starts[:, :, None] + offsets[None, None, :]) % n).reshape(batch, -1)[:, :n]


def path_stats(sampled_r: np.ndarray, risk: float, years: float = YEARS):
    factors = 1.0 + risk * sampled_r
    if (factors <= 0).any():
        raise ValueError("A bootstrap path is insolvent")
    equity = np.cumprod(factors, axis=1)
    peak = np.maximum.accumulate(np.c_[np.ones(equity.shape[0]), equity], axis=1)[:, 1:]
    dd = -100 * np.min(equity / peak - 1.0, axis=1)
    cagr = 100 * (equity[:, -1] ** (1.0 / years) - 1.0)
    return cagr, dd


def bootstrap(r: np.ndarray, risk: float, iterations: int, seed: int = SEED,
              blocks: tuple[int, ...] = BLOCK_LENGTHS) -> list[dict]:
    """One seeded RNG shared across block lengths, matching archived Stage 38C."""
    validate_risk(r, risk)
    if iterations < 1:
        raise ValueError("Iterations must be positive")
    rng = np.random.default_rng(seed)
    results = []
    for block in blocks:
        growth, drawdowns = [], []
        for done in range(0, iterations, BATCH_SIZE):
            size = min(BATCH_SIZE, iterations - done)
            indices = circular_indices(rng, size, len(r), block)
            cagr, dd = path_stats(r[indices], risk)
            growth.append(cagr)
            drawdowns.append(dd)
        cagr = np.concatenate(growth)
        dd = np.concatenate(drawdowns)
        positive = float(np.mean(cagr > 0))
        p95 = float(np.quantile(dd, .95))
        results.append({
            "block_length": block, "iterations": iterations,
            "risk_fraction": risk, "seed": seed,
            "cagr_p05_pct": float(np.quantile(cagr, .05)),
            "cagr_p50_pct": float(np.quantile(cagr, .50)),
            "cagr_p95_pct": float(np.quantile(cagr, .95)),
            "max_drawdown_p50_pct": float(np.quantile(dd, .50)),
            "max_drawdown_p95_pct": p95,
            "max_drawdown_p99_pct": float(np.quantile(dd, .99)),
            "positive_cagr_fraction": positive,
            "prob_drawdown_over_30": float(np.mean(dd > 30)),
            "historical_gate_pass": bool(positive >= .95 and p95 <= 30),
        })
    return results


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def render_chart(r: np.ndarray, path: Path) -> None:
    """Generate an evidence chart; x-axis is trade order, not prices or dates."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    removed = np.zeros(r.size, dtype=bool)
    removed[np.argsort(-r, kind="stable")[:41]] = True
    full = np.r_[0., np.cumsum(r)]
    stressed = np.r_[0., np.cumsum(np.where(removed, 0., r))]
    fig, ax = plt.subplots(figsize=(10.5, 4.7), dpi=130)
    fig.patch.set_facecolor("#f7f8fa")
    ax.set_facecolor("#f7f8fa")
    ax.plot(full, c="#123d66", lw=2.1, label=f"All trades · {full[-1]:+.2f}R")
    ax.plot(stressed, c="#997029", lw=1.7, label=f"Best 41 omitted · {stressed[-1]:+.2f}R")
    ax.set_title("Gold research | concentration of simulated returns", loc="left", weight="bold")
    ax.set_xlabel("Original chronological trade sequence")
    ax.set_ylabel("Cumulative net R")
    ax.axhline(0, color="#9da6a9", lw=.7)
    ax.grid(axis="y", alpha=.2)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    ax.legend(loc="upper left", frameon=False)
    fig.text(.12, .015, "Historical simulation; omission is hindsight stress, not a tradable strategy.", fontsize=9, color="#566274")
    fig.tight_layout(rect=(0, .04, 1, 1))
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", type=Path, default=ROOT / "data/returns.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "local-results")
    parser.add_argument("--iterations", type=int, default=1000, help="Per block; 100000 reproduces the archived confirmation")
    parser.add_argument("--risk", type=float, default=BASELINE_RISK, help="Fraction of current simulated equity (0.0085 = 0.85%%)")
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--chart", action="store_true")
    args = parser.parse_args()
    _, r = load_returns(args.ledger)
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    baseline = metrics(r, args.risk)
    manifest = {
        "ledger_sha256": sha256(args.ledger),
        "period_start": str(START), "period_end_exclusive": str(END),
        "annualization_years": YEARS, "baseline": baseline,
        "notice": "Historical trade-close simulation; not independent signal or live return validation.",
    }
    (output / "baseline.json").write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    rows = []
    for count in (0, 41, 100, 150):
        remaining = omit_best(r, count)
        rows.append({"best_winners_omitted": count, **metrics(remaining, args.risk)})
    write_csv(output / "concentration.csv", rows)
    write_csv(output / "bootstrap.csv", bootstrap(r, args.risk, args.iterations, args.seed))
    if args.chart:
        render_chart(r, output / "concentration.png")
    print(json.dumps(baseline, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
