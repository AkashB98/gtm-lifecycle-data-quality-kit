# gtm-lifecycle-data-quality-kit

**Your funnel KPIs are only as honest as your lifecycle data. This kit proves it: it generates a synthetic CRM lifecycle stream over one funnel, plants four classic lifecycle defects, and prices each one — in conversion points and cycle days — by computing the dashboard readouts WITH the defects vs CLEANED.**

GTM and marketing-systems teams live on two numbers: funnel conversion and stage velocity. Both are computed from lifecycle events that reps, automations, and integrations write — and those writes go wrong in predictable ways. An account gets moved backwards. A deal jumps from MQL straight to Closed-Won. Marketing touches land on accounts that don't exist, or keep landing after the deal closed. Timestamps get swapped, so a close predates its own lead. Each defect quietly bends the KPI it touches, in a specific direction. This kit makes the bending visible, class by class, and shows that a small set of deterministic checks restores the true readouts exactly.

> **Synthetic data only.** Every account, event, and number is fabricated by a seeded generator. No real company, CRM, or customer data is used anywhere.

Stdlib-only Python. Zero network, zero API keys, zero dependencies. Deterministic: seed 42 everywhere, integer day offsets (no floats in timestamps, no wall clock), and a byte-stable eval report.

## What this proves about the author

- **GTM / marketing-systems fluency** — CRM architecture and lifecycle data modelled the way RevOps and GTM engineering teams actually argue about them: one funnel definition, current-stage semantics, conversion and velocity as derived readouts.
- **Data-quality engineering** — defect classes defined operationally, detectors that recover every planted defect exactly (not approximately), and cleaning that provably restores the truth.
- **KPI impact framing** — defects are not reported as counts alone; each one is priced in the units leadership reads: conversion percentage points and cycle days, with direction.
- **Evaluation discipline** — golden evals pin determinism, exact recovery, restoration, and even the *direction* of each distortion, so a regression in the checker fails loudly.

## The funnel and the clean stream

One funnel, the only one in this kit:

```
Lead -> MQL -> SQL -> Opportunity -> Closed-Won / Closed-Lost
```

The seeded generator (seed 42) creates **200 accounts** and **644 stage events**: every account starts at Lead, then advances with fixed seeded probabilities (85% to MQL, 70% to SQL, 65% to Opportunity, 80% to a close, 60% of closes won), each stage taking a seeded 2–9 days. Clean truth: **37 accounts convert, conversion 18.50%, mean cycle 21.81 days**.

The dashboard formulas (in `metrics.py`) are the naive ones a typical report applies: total accounts = distinct ids in *any* event; current stage = the stage event with the greatest timestamp (a later touch means no current stage); conversion = share of accounts currently at Closed-Won; cycle = mean Closed-Won day − Lead day over converted accounts.

## The headline: KPI impact per defect class

Each class is injected alone into the clean stream; the table reads the KPIs WITH defects vs after this kit's cleaning (which restores the clean values exactly, in every row):

| Defect class | Conv. WITH | Conv. CLEANED | Distortion | Cycle WITH | Cycle CLEANED | Distortion |
|---|---|---|---|---|---|---|
| stage-regression | 14.50% | 18.50% | **−4.00 pp** | 19.90 d | 21.81 d | **−1.91 d** |
| stage-skip | 23.50% | 18.50% | **+5.00 pp** | 18.72 d | 21.81 d | **−3.09 d** |
| orphan-touch | 14.62% | 18.50% | **−3.88 pp** | 23.00 d | 21.81 d | **+1.19 d** |
| timestamp-disorder | 14.50% | 18.50% | **−4.00 pp** | 23.34 d | 21.81 d | **+1.53 d** |
| **all four combined** | **11.79%** | **18.50%** | **−6.71 pp** | **18.60 d** | **21.81 d** | **−3.21 d** |

Why each direction is what it is (the injectors choose targets deliberately, so the direction is a design property the evals pin — not luck):

- **Stage-regression** (8 events): a backwards MQL event lands after close on the *longest-cycle* won accounts. They fall out of the Closed-Won bucket — conversion reads 4 points low, and because the slowest deals vanish from the average, cycle reads almost 2 days *fast*.
- **Stage-skip** (10 events): accounts stalled at MQL jump straight to Closed-Won with no SQL or Opportunity. Conversion reads 5 points *high* — the most dangerous direction, because it flatters the funnel — and the instant closes drag mean cycle down by 3 days.
- **Orphan touches** (21 events): touches for 12 account ids with no lifecycle record inflate the denominator, and post-close touches on the *shortest-cycle* won accounts knock those fast closers out of the Won bucket. Conversion reads low; cycle reads high.
- **Timestamp disorder** (8 accounts): the Lead and Closed-Won timestamps are swapped, so the close predates the lead. Sorted by timestamp the account's latest event is its Lead, so it drops out of the Won bucket — conversion low, and with the shortest-cycle accounts removed, cycle high.

Combined, the four classes plant **47 defects** in a 683-event stream and pull reported conversion from 18.50% to 11.79% — a team reading that dashboard would conclude the funnel collapsed when nothing about the funnel changed. The detector finds all 47, and cleaning restores 18.50% / 21.81 days exactly.

## The four defect classes (and only these)

1. **stage-regression** — a stage event whose stage order is below the maximum already reached at an earlier timestamp.
2. **stage-skip** — a stage event that jumps more than one step forward from the previous stage event (e.g. MQL → Closed-Won).
3. **orphan-touch** — a touch for an account with no lifecycle record, or timestamped after the account's terminal event.
4. **timestamp-disorder** — the Lead event timestamped after the terminal event (the funnel start post-dating its own close; a Lead has no prior stage, so this signature is disjoint from regression). Repair swaps the two timestamps back.

**Deliberately NOT checked: duplicate records and routing rules.** Those are real lifecycle problems, but a separate, already-shipped kit in this portfolio owns them; this kit's scope is the four classes above, stated plainly rather than padded.

## Quickstart

```bash
python3 demo.py                      # end-to-end: inject -> detect -> clean -> restored (exit 0)
python3 cli.py table                 # the KPI impact table above
python3 cli.py table --format json   # same, machine-readable
python3 cli.py findings              # finding counts on the combined dirty stream
python3 cli.py metrics               # clean-stream headline metrics
python3 run_evals.py                 # 7/7 golden evals -> eval_report.json
python3 -m unittest discover -s tests -v   # 9 tests
```

## Evals

`python3 run_evals.py` → **7/7 golden evals**, report at `eval_report.json` (md5 `0e6aa25a3731b7f107c79e80d1cc2a66`, byte-identical across repeated runs):

- **E1** determinism — the clean stream is identical across generations
- **E2** exact planted recovery per class — detector findings equal the planting record, class by class
- **E3** cleaning restores the clean metrics exactly, per class
- **E4** distortion direction per class — every class moves conversion and cycle in its designed direction (table above)
- **E5** combined stream — all 47 findings recovered by class, metrics restored
- **E6** scope guard — the defect-class list is exactly the four classes
- **E7** hand-checked metrics — a 3-account fixture computed by hand matches the code

## Architecture

| Module | Job |
|---|---|
| `gtm_lifecycle_dq/model.py` | The funnel, stage ordering, terminal stages, the `Event` record, and the four-class list |
| `gtm_lifecycle_dq/generator.py` | Seeded clean stream + one injector per defect class, each returning its planting record |
| `gtm_lifecycle_dq/detect.py` | The four detectors and `clean_events` (drop flagged events; swap disordered timestamps back) |
| `gtm_lifecycle_dq/metrics.py` | The naive dashboard formulas and the WITH-vs-CLEANED impact table |
| `gtm_lifecycle_dq/cli.py` / `cli.py` | `table` / `findings` / `metrics` commands |
| `demo.py` | One-command proof: 47 planted, 47 found, metrics restored |
| `run_evals.py` | The 7 golden evals and the byte-stable report |

## Honest limits

- **One funnel, one shape of data.** Real CRMs have parallel funnels, re-opened deals, merged accounts, and stage histories written by a dozen integrations. The four detectors are written for this funnel's semantics; porting them means re-deciding what "regression" means when re-opening is legitimate.
- **The disorder repair is pattern-specific.** Swapping Lead/terminal timestamps back is the right repair for the swapped-timestamp pattern planted here. A real timestamp audit needs source-system evidence about which timestamp is wrong — this kit says so rather than pretending a generic fix exists.
- **Selection effects are the mechanism.** Several distortions work by knocking specific accounts out of the converted set, which is exactly how these defects hurt real dashboards — but the magnitudes here are properties of the seeded targets, not universal constants.
- **Touches are simple.** A touch is a stage-less activity event; legitimate pre-close touches on known accounts are not modelled (the clean stream has none), so every touch in the dirty stream is an orphan by construction.

## POC framing

As a proof of concept for a GTM / RevOps team, this maps directly onto a real engagement: point the four detectors at a CRM stage-history export, produce the WITH-vs-CLEANED table for the team's own funnel, and the first conversation is no longer "is our data bad?" but "our reported conversion is understated by roughly N points, and here is the class causing it." The synthetic stream stands in for the export so the method can be evaluated end-to-end without touching a real CRM.

## License

MIT — see `LICENSE`.
