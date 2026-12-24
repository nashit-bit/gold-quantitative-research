# Gold quantitative research

**A forensic backtest audit and reproducible portfolio-risk analysis for XAUUSD & COMEX gold futures.**

By Nashit Javed · TradeSquire Labs · Historical research, not a live trading product

This repository isolates the **validation layer** of a systematic gold research project. It provides the actual, sanitised return ledger of a reconstructed historical portfolio, executable Python analysis, a seeded moving-block bootstrap, concentration stress tests and the accompanying research report.

The original strategy, market-data feeds, exact trade times, prices, execution logic and credentials are deliberately excluded. No broker is connected.

<p align="center">
  <img src="results/concentration.png" alt="Cumulative simulated net risk units across 3,911 trades, versus the same series excluding the best 41 outcomes" width="850">
</p>

## Executive findings

| Historical baseline | Result |
|---|---:|
| Simulated trades | 3,911 |
| Research interval | June 2010 – June 2026 |
| Net return in initial-risk units | +796.33R |
| Mean return per trade | +0.20361R |
| Win rate | 51.65% |
| Profit factor | 1.448 |
| Max trade-close drawdown, at 0.85% simulated equity risk | −19.14% |

**The critical finding is fragility, not just return.** The best 41 outcomes account for 50.26% of net R; omitting the best 150 turns total net R negative. Historical simulation does not establish future profitability.

## Research process

![Research workflow: causal-timing audit, corrected benchmark, sanitised ledger and reproducible validation](docs/research-workflow.png)

The diagram distinguishes the private raw-price research from public ledger-level reproducibility. The [editable diagram source](docs/research-workflow.dot) is included.

1. **Reproduce before correcting.** The first replay reproduced 8,133 trades and +2,622.48R, but reproduced two look-ahead errors as well.
2. **Audit causality.** A pullback was sometimes credited before the decision candle completed; the four-hour filter could read the eventual close of an unfinished bar. Correcting timing and scanner behaviour brought the earlier diagnostic to −14.31R across 7,291 trades. That model was rejected.
3. **Rebuild the benchmark.** Completed bars, explicitly available inputs and verified spot/futures alignment were used. Contract-roll discontinuities and missing observations were examined.
4. **Freeze portfolio decisions.** Signal priorities were fixed before replay. The reconstructed ledger contains 3,911 completed simulated trades at the historical baseline spread assumption of $0.40.
5. **Stress the result.** Evaluate winner concentration, compounding, moving-block resampling, transaction costs and missing-bar sensitivity. Retain failed tests rather than report only favourable outcomes.

The earlier rejected model and the final reconstructed portfolio are distinct research experiments. The full sequence of raw-price experiments is documented in the [research report](reports/Gold-Research-Report.pdf); only ledger-level calculations are executable here.

## Concentration stress

At the historical study's 0.85% simulated equity risk, removing the largest realised winners after the fact produces:

| Winners omitted | Remaining trades | Net R | Max drawdown |
|---:|---:|---:|---:|
| 0 | 3,911 | +796.33 | −19.14% |
| 41 | 3,870 | +396.09 | −29.05% |
| 100 | 3,811 | +123.77 | −49.41% |
| 150 | 3,761 | −35.55 | −78.27% |

This counterfactual holds other outcomes unchanged, uses future knowledge to rank winners, and assumes no replacement trades. It is a sensitivity diagnostic, not a trading rule.

## Monte Carlo & execution stress

The historical research used circular moving-block bootstrap resampling to preserve short-range return dependence. Its gate required a positive-compounded-growth fraction of at least 95% and a 95th-percentile maximum drawdown magnitude no greater than 30% for **each** block length.

| Historical experiment | Paths per block | Block 5 p95 DD | Block 20 p95 DD | Block 60 p95 DD | Gate |
|---|---:|---:|---:|---:|---|
| 1.00% simulated risk | 10,000 | 34.10% | 32.45% | 32.88% | Fail |
| 0.85% fresh confirmation | 100,000 | 29.68% | 28.49% | 28.57% | Pass |

The 0.85% setting was a historical research candidate, not a recommendation. Subsequent cost stress at $0.70 effective spread plus $0.10/oz round-trip commission still produced positive expectancy (+0.12010R), but drawdown was −34.38%: **the cost-stress risk gate failed.** For the 29 trades exposed to an incomplete historical interval, a conservative stress reduced net R to +755.14R. These additional experiments are archived aggregate results, not independently runnable with the sanitised ledger.

See [archived Monte Carlo outcomes](reports/archived-monte-carlo.csv), [archived stress results](reports/archived-stress.json) and the [newly reproduced confirmation](results/bootstrap.csv).

## Run the audit locally

Python 3.12+ (NumPy and Matplotlib). The audit performs no network calls, reads no secrets, and submits no orders.

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python audit.py --iterations 1000 --chart
```

For the historical confirmation's full 300,000-path design:

```bash
python audit.py --iterations 100000 --risk 0.0085 --seed 380085 --chart
```

Outputs are written to `local-results/` and do not overwrite the checked-in results. The full run uses 200-path batches and can take several minutes depending on the device. The small run is for workflow verification, so its percentiles differ from the full run. No market-data subscription is required.

## Repository structure

| File | Purpose |
|---|---|
| [audit.py](audit.py) | Ledger validation, trade-close equity, metrics, concentration and seeded block bootstrap |
| [data/returns.csv](data/returns.csv) | Actual sanitised chronological return ledger |
| [tests/test_audit.py](tests/test_audit.py) | Regression and edge-case tests |
| [results/baseline.json](results/baseline.json) | Verified baseline, period and public ledger SHA-256 |
| [results/concentration.csv](results/concentration.csv) | Omission stress calculations |
| [results/bootstrap.csv](results/bootstrap.csv) | Recomputed 300,000-path confirmation |
| [reports/Gold-Research-Report.pdf](reports/Gold-Research-Report.pdf) | Five-page research report and evidence boundary |
| [METHODOLOGY.md](METHODOLOGY.md) | Formulas, reproducibility and limitations |

## Evidence boundary and status

This repository verifies calculations on recorded **simulated outcomes**. It does not regenerate trading signals, rerun the raw-price backtest, establish an untouched out-of-sample edge, measure executable spread/slippage, or validate live trading. It uses realised trade-close equity and does not reflect intratrade drawdown. The TradingView/Python prototype was paused before live validation.

The public analysis adapts the project's original historical validation routines; the original trading engine and commercially sensitive inputs remain private. No open-source license has been granted.

**Author:** Nashit Javed · [LinkedIn](https://www.linkedin.com/in/nashitvalor/) · [GitHub profile](https://github.com/nashit-bit)

Research and engineering portfolio material only; not a strategy recommendation.
