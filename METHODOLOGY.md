# Audit methodology

## Data contract and provenance

The 3,911 rows in `data/returns.csv` are a projection of the Stage 33.1 native historical reproduction ledger. Each source row was marked valid for performance. The public projection was checked row-for-row against the source for matching exit month and return, preserving original ordering.

| Column | Meaning |
|---|---|
| `sequence` | 1-based order in the historical simulated ledger |
| `exit_month_utc` | Exit month in UTC (YYYY-MM), deliberately coarse |
| `return_r` | Recorded simulated net trade return divided by initial risk |

Exact dates, trade identifiers, direction, instruments' price levels, stop distances, source classifications, feature values, strategy thresholds, provider data and execution logic were excluded. The earlier historical report's +798.30R figure could not be reconciled to an exact source ledger; this audit consistently uses +796.329240306929R from the recovered reconstruction.

Period for annualisation: 2010-06-06 to 2026-07-01 exclusive (5,869 calendar days, 365.25-day years). This interval is fixed across omission variants; it is not inferred from compressed exit months.

## Calculations

For returns r₁ through rₙ:

- Net R = sum(rᵢ); expectancy = net R / n.
- Win rate = count(rᵢ > 0) / n.
- Profit factor = sum(positive R) / absolute sum(negative R). It is undefined without losses; the tool emits JSON null.
- With a fixed fraction f of current simulated equity at risk per trade, E₀ = 1 and Eᵢ = Eᵢ₋₁ × (1 + f × rᵢ).
- Drawdown = minimum over i of Eᵢ / max(E₀,…,Eᵢ) − 1. The initial equity is included in the peak.
- CAGR = Eₙ^(1 / years) − 1. This is hypothetical trade-close compounding with no deposits or withdrawals and should not be interpreted as an expected return.
- Best-winner omission ranks realised positive R from largest to smallest (stable tie-breaking), drops the selected rows, preserves remaining sequence and retains the original period. It is retrospective concentration analysis.
- The audit rejects a nonpositive equity factor. The original archived code used a small positive floor; the difference is not triggered by the provided ledger at the tested risk fractions.

## Moving-block bootstrap

```mermaid
flowchart TD
    A["Frozen sanitised return sequence"] --> B["Seeded random block starts"]
    B --> C["Circular consecutive blocks: 5, 20, 60"]
    C --> D["Concatenate and trim to 3,911 returns"]
    D --> E["Simulate trade-close equity"]
    E --> F["CAGR and max drawdown percentiles"]
    F --> G["Historical stability gate"]
```

Each sampled path has 3,911 trades. A circular block wraps from the final observation back to the first. Independent random starts are sampled with replacement (one seeded generator shared across successive block lengths); local ordering within blocks is retained. NumPy's default generator uses seed 380085, batch size 200, and 100,000 paths for each length in the archived confirmation. The checked-in result is rerun using that same design. A smaller iteration count is provided for quick testing. Repeated runs with pinned dependencies and identical inputs/arguments are deterministic. Other versions or sampling designs may give small numerical differences.

The historical risk gate compares the positive CAGR fraction and the p95 drawdown magnitude across **all three** methods. The software computes the gate but does not select or recommend risk settings.

## What is and is not reproduced

| Tested in this repository | Recorded from archived research only |
|---|---|
| Trade count, aggregate R, expectancy, win rate, profit factor | Earlier look-ahead forensics and corrected raw-price backtest |
| Trade-close compounding, drawdown, loss streak and winner omission | Source data alignment and futures-roll checks |
| Stage 38C bootstrap experiment from de-identified R outcomes | Full spread and commission replays; missing-interval stress |
| Schema, numerical edge cases, deterministic bootstrap | Strategy entry/exit generation, live broker fills and true forward performance |

Bootstrap sampling assumes that historical returns are informative about potential sequences. It cannot create unobserved structural breaks, eliminate selection bias, measure gaps within trades, or recreate unavailable execution conditions. Historical data used during research is not independent out-of-sample evidence. In particular, the later adverse cost scenario failed the historical risk gate even though the baseline bootstrap confirmation passed.
