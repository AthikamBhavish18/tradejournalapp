# Trade Journal — Product Requirements Document

**Version** 1.1 **Markets** CME futures (GC, MGC, NQ, MNQ) + spot forex **Scope** Single user, prop/evaluation accounts **Stack** React + FastAPI + Postgres, deployed on AWS

> **Changelog (1.0 → 1.1):** added execution-quality/slippage tracking, concurrent correlated-risk exposure, scaled-exit R capture, economic calendar tagging, voided-trade handling, explicit Decimal/numeric-precision requirement, property-based testing for the grouper, full-data export, and observability/error tracking on the AWS deployment. Marked additions are tagged **[1.1]** inline.

## 1. Purpose

A trading journal that answers one question well: *which of my behaviours make money, and which ones cost me money?*

Most journals stop at "here is your P&L." That is a scoreboard, not a tool. This app is built around the gap between **process** and **outcome** — it records what you intended to do, what you actually did, and correlates the difference with results. A profitable trade taken outside your rules should look like a problem, not a win.

Secondary purpose: keep prop firm accounts alive. Drawdown and consistency violations end evaluations, and they are entirely preventable with visibility.

### Goals

1. Logging a trade takes under 30 seconds, or zero seconds via CSV import.
2. Every statistic is expressible in R-multiples, not just currency.
3. Session, playbook adherence, and account are first-class analysis dimensions.
4. Prop rule state (trailing drawdown, daily loss, consistency) is visible before it is breached.
5. The interface is calm enough to use daily without fatigue.
6. **[1.1]** Execution quality — the gap between the plan and the fill — is as visible as the P&L itself.

### Non-goals

- Live broker connectivity or order execution. Import only.
- Real-time price streaming or charting platform features.
- Multi-user, teams, sharing, billing. Single user, no auth beyond a login gate.
- Tax reporting or accounting exports.
- Backtesting. This journals what happened, it does not simulate what might.

## 2. Domain model

This section is the heart of the spec. Get it right and the rest is UI work.

### 2.1 The execution/trade split

**Never model a trade as a single row.** Scaling in and out breaks that model immediately, and every broker exports fills rather than trades.

- `execution` — one fill. Immutable, imported or manually entered.
- `trade` — a derived grouping of executions on one contract that opens from flat and returns to flat.

All trade-level values (average entry, average exit, P&L, R, hold time) are **computed**, never stored as user input. Recomputation must be idempotent — re-running the grouper over the same executions produces identical trades.

**[1.1] Voided trades.** Executions are immutable, but real fills get busted by the broker, or a user fat-fingers a manual entry. Add `trade.status` value `'voided'` (alongside `open`/`closed`) with a required `void_reason` note. Voided trades are excluded from every analytics query and stat rollup but retained in the trade log (visually de-emphasised, filterable back in) for audit purposes. Do not delete — deleting breaks the immutability guarantee the whole domain model relies on and makes the import dedupe logic unreliable on re-import.

### 2.2 Trade grouping algorithm

Per `(account_id, contract_symbol)`, walk executions in chronological order maintaining a signed running position:

```
position = 0
for each execution (signed_qty = +qty if buy else -qty):
    if position == 0:
        open a new trade, direction = sign(signed_qty)
    new_position = position + signed_qty
    if sign flips (position and new_position have opposite signs):
        split the execution: close the current trade with the
        portion that flattens, open a new trade with the remainder
    attach execution to current trade
    position = new_position
    if position == 0:
        close the trade, compute metrics
```

Edge cases that must be handled explicitly:

- **Flip in one fill** (short 2 → buy 5 → long 3): split into a closing 2 and an opening 3.
- **Still open at import time**: trade has `status = 'open'`, null exit fields, excluded from win-rate stats but included in the open-positions view.
- **Contract rollover mid-position**: treated as two separate trades. Correct, since they are separate instruments.
- **Out-of-order timestamps** from imports: sort by `(executed_at, external_id)` before grouping.

Average entry is quantity-weighted across all opening fills; average exit likewise across closing fills.

**[1.1] Scaled-exit R capture.** `avg_exit` collapses a multi-leg exit into a single blended number, which is enough for P&L but throws away the shape of the exit — a trader who takes 50% off at +1R and lets the rest run to +3R has a fundamentally different process from one who exits everything at +2R, and today both produce an identical trade row. Store a derived, read-only `exit_legs` view per trade: for each closing execution, the running R at that fill (`(fill_price - entry_price) × direction / risk_per_unit`), quantity closed, and % of position closed. Computed from existing execution data — no new user input required. Surface it as a small inline sparkline/table on trade detail and feed "average R captured on first exit leg vs. final leg" into the edge report as one more slice.

### 2.3 Instruments and the unified P&L formula

One formula covers both futures and forex:

```
gross_pnl = (exit_price - entry_price) × direction × point_value × quantity
net_pnl   = gross_pnl - fees - commissions
```

Where `point_value` is the value of a 1.0 price move for one unit of quantity, denominated in the instrument's currency.

**[1.1] Planned entry and slippage.** `trade.initial_stop` and `trade.planned_target` already exist, but there is no `planned_entry` — so nothing compares what the trader intended to pay against what they actually paid. Add `planned_entry` (nullable, same as `initial_stop`) captured at manual-entry time or left null on import. Where present, compute and store `entry_slippage_ticks` and `entry_slippage_r` (using the trade's own `risk_per_unit`, so it's comparable across instruments). This is frequently a larger, more fixable P&L leak than "edge" itself, and no journal surfaces it by default — it deserves a dedicated tile on the dashboard and its own edge-report slice (slippage by session, by instrument, by hold-time bucket).

**Seed data:**

| Symbol | Kind | Point value | Tick size | Tick value | Currency | Qty unit |
|---|---|---|---|---|---|---|
| GC | futures | 100 | 0.10 | $10.00 | USD | contract |
| MGC | futures | 10 | 0.10 | $1.00 | USD | contract |
| NQ | futures | 20 | 0.25 | $5.00 | USD | contract |
| MNQ | futures | 2 | 0.25 | $0.50 | USD | contract |
| EURUSD | forex | 100,000 | 0.00001 | — | USD | lot |
| GBPUSD | forex | 100,000 | 0.00001 | USD | USD | lot |
| USDJPY | forex | 100,000 | 0.001 | — | JPY | lot |
| XAUUSD | forex | 100 | 0.01 | — | USD | lot |

A standard forex lot is 100,000 units, so a 1.0000 move on EURUSD is $100,000 → `point_value = 100000`, and one pip (0.0001) works out to $10. Same equation as futures, different constant. Mini and micro lots are expressed as `quantity = 0.1` and `0.01`.

**Currency conversion.** When `instrument.currency != account.currency` (JPY pairs, crosses), store three fields: `pnl_native`, `fx_rate_used`, `pnl_account`. Rate is taken at trade close. For USD-quoted instruments on a USD account the rate is `1.0` and the code path is identical — do not special-case it.

**Instrument reference data is user-editable.** Exchanges change contract specs. Do not hardcode the table above in Python; seed it into the database via migration and expose a settings screen.

### 2.4 Contract rollover

Brokers report `NQH26`, `NQM26`, `NQU26` across a year. Grouping analytics by raw symbol shatters your statistics into four unrelated buckets.

Store `root_symbol` (NQ) separately from `contract_symbol` (NQH26). Parse the month code on import:

```
F=Jan G=Feb H=Mar J=Apr K=May M=Jun
N=Jul Q=Aug U=Sep V=Oct X=Nov Z=Dec
```

NQ and MNQ roll quarterly (H, M, U, Z). GC and MGC are more active in G, J, M, Q, V, Z. **All analytics group by `root_symbol`.** Only position tracking and the grouping algorithm use `contract_symbol`.

Parser must tolerate the format variations across the three import sources: `NQH26`, `NQ 03-26`, `NQH2026`, `NQ MAR26`. Unrecognised symbols go to an import review queue rather than failing the batch.

### 2.5 R-multiple

```
risk_per_unit = |entry_price - initial_stop| × point_value
total_risk    = risk_per_unit × quantity
r_multiple    = net_pnl / total_risk
```

**If no initial stop was recorded, `r_multiple` is null.** Do not estimate it, do not substitute a default. A journal that silently invents risk numbers produces confidently wrong statistics. Instead, surface an "N trades missing stop data" prompt on the dashboard — the nag is the feature, because it trains the habit of recording the stop.

R is the default display unit throughout the app, with a global R/$ toggle persisted in user settings.

### 2.6 Time, sessions, and the trading day

This is where journals quietly break. Both markets run nearly 24 hours, so calendar date is not session date.

**Rules:**

- Store every timestamp as UTC `timestamptz`. No exceptions, no naive datetimes.
- Convert to exchange timezone for all grouping and display.
- **CME futures trading day runs 18:00 ET → 17:00 ET next day.** A trade at 19:00 Monday belongs to Tuesday's session.
- **Forex day rolls at 17:00 ET.**
- `session_date` is a stored, indexed column on `trade`, computed at close. Do not derive it in queries.

Use `zoneinfo` from the standard library, not `pytz`.

**Session tagging** — auto-assigned from entry time, configurable, times in ET:

| Session | Window (ET) |
|---|---|
| Asia | 19:00 – 03:00 |
| London | 03:00 – 08:00 |
| London/NY overlap | 08:00 – 09:30 |
| NY AM | 09:30 – 12:00 |
| NY PM | 12:00 – 17:00 |

For a gold and Nasdaq trader this is the highest-value slice in the application. Session is a first-class dimension on every analytics view, not a user-typed tag.

**[1.1] Economic calendar tagging.** Session alone doesn't capture the single biggest behavioral driver for NQ/gold traders: high-impact releases (FOMC, NFP, CPI, PPI). Add an `econ_event(id, name, category, impact[high|medium|low], scheduled_at timestamptz)` table, seeded manually or via a periodic import (a static CSV is enough for v1 — this does not need to be live). On trade close, tag the trade with `near_econ_event_id` if `entry_at` falls within a configurable window (default ±15 min) of a high-impact event. Feed it into the edge report as another slice ("performance within 15 min of high-impact news" vs. not) — cheap to build off data you already have to seed, disproportionately useful for exactly this instrument mix.

### 2.7 Schema

```
account(id, name, broker, kind[eval|funded|live|demo], currency,
        starting_balance, prop_ruleset_id, is_active)

prop_ruleset(id, name, firm, trailing_dd_amount, trailing_dd_basis[intraday|eod],
             trailing_locks_at_breakeven, daily_loss_limit, profit_target,
             consistency_pct, max_contracts, notes)

instrument(id, root_symbol, name, kind[futures|forex], exchange, currency,
           point_value, tick_size, qty_unit, session_tz, day_roll_time)

execution(id, account_id, instrument_id, contract_symbol, side[buy|sell],
          quantity, price, executed_at, fee, commission, external_id,
          import_batch_id, trade_id)

trade(id, account_id, instrument_id, root_symbol, contract_symbol, direction,
      status[open|closed|voided], void_reason, opened_at, closed_at, session_date, session,
      max_quantity, avg_entry, avg_exit, planned_entry, initial_stop, planned_target,
      entry_slippage_ticks, entry_slippage_r,
      gross_pnl, fees, pnl_native, fx_rate_used, pnl_account, r_multiple,
      mfe_price, mae_price, hold_seconds, playbook_id, confidence,
      near_econ_event_id, notes)

playbook(id, name, description, market, is_active)
playbook_rule(id, playbook_id, text, sort_order, is_active)
trade_rule_check(trade_id, rule_id, followed)

tag(id, name, kind[setup|mistake|condition], color)
trade_tag(trade_id, tag_id)

attachment(id, trade_id, s3_key, kind[entry|exit|context], caption, sort_order)

journal_entry(id, account_id, entry_date, kind[daily|weekly], content,
              mood, market_conditions)

import_batch(id, source, filename, uploaded_at, row_count,
             imported_count, skipped_count, status, error_log)

econ_event(id, name, category, impact[high|medium|low], scheduled_at)
-- [1.1] seed table for economic calendar tagging

daily_stat(account_id, session_date, net_pnl, net_r, trade_count, win_count,
           gross_win, gross_loss, high_water_mark, dd_remaining)
-- rollup table, PK (account_id, session_date)
```

`daily_stat` is a materialised rollup refreshed on trade close and import. The calendar heatmap and prop drawdown tracker both read it directly — computing them from raw trades on every page load will not stay fast past a few thousand trades.

Indexes: `trade(account_id, session_date)`, `trade(root_symbol)`, `trade(session)`, `execution(account_id, contract_symbol, executed_at)`.

**[1.1] Numeric precision.** Every monetary and price column (`price`, `fee`, `commission`, `gross_pnl`, `net_pnl`, `pnl_native`, `pnl_account`, `r_multiple`, `avg_entry`, `avg_exit`, `planned_entry`, `initial_stop`, `planned_target`, `mfe_price`, `mae_price`) is Postgres `numeric`, never `float`/`double precision`. Mirror this with Pydantic `condecimal` (or plain `Decimal`) in every schema that touches these fields, and never round-trip them through JS `number` in the frontend for calculation — only for display. This is the kind of decision that looks pedantic until a few hundred thousand executions in, `pnl_account` is off by fractions of a cent somewhere and nobody can find where the float drift entered. State it once here so it isn't rediscovered the hard way in code review.

## 3. Prop account rule engine

Prop firm parameters change frequently and differ per firm and account size. **Model them as configurable data, never as hardcoded logic.** Ship seed presets the user can edit, and let them create custom rulesets.

### Rule types to support

**Trailing maximum drawdown.** A floor that follows the account's high-water mark upward but never descends. The critical variant is `trailing_dd_basis`:

- `intraday` — the peak tracks unrealised equity, so an open position that ran +$800 before closing at +$200 raises the floor by $800.
- `eod` — the peak only updates on closing balance.

Many futures firms use intraday. Some lock the floor once it reaches the starting balance plus a buffer (`trailing_locks_at_breakeven`).

> **Known limitation.** A post-hoc journal cannot reconstruct true intraday equity from closed trades alone. Approximate the peak using per-trade MFE where recorded, and **label the figure as an estimate in the UI**. Showing an authoritative-looking drawdown number that is silently wrong is worse than showing nothing. Add a manual "actual drawdown from broker" override field so the user can reconcile.

**Daily loss limit.** Absolute or percentage, evaluated against the session date, not the calendar date. Warn at 50% and 75% consumed.

**Profit target.** Progress bar toward evaluation pass.

**Consistency rule.** No single session may exceed X% of total profit. Compute the current worst-offending day and show the additional profit required to bring it back into compliance — that number is far more useful than a pass/fail badge.

**Contract limits.** Maximum position size; flag violating trades.

**[1.1] Concurrent correlated exposure.** None of the rules above catch a trader who is within their daily-loss and contract limits per-instrument but is carrying, say, a full GC position and a full MGC position in the same direction at the same time — effectively more risk than any single limit implies, and easy to miss because each leg looks compliant alone. Add a lightweight `instrument_correlation_group` (e.g. `GC`+`MGC`, `NQ`+`MNQ`) and, on the account health screen, a "concurrent open risk" figure that sums `total_risk` across simultaneously-open trades within a correlation group. This is a warning surface, not a hard rule — prop firms don't typically enforce it, but the trader should see it before the firm's risk desk does.

### Presentation

A dedicated account health screen and a persistent compact strip in the header when a prop account is selected: distance to trailing floor, daily loss consumed, target progress. Colour escalates only in the final quartile — a permanently red dashboard stops carrying information.

## 4. Import pipeline

Three sources with different formats and different concepts of a "trade." An adapter per source, all normalising to the same `Execution` shape.

```
backend/app/importers/
├── base.py          # ImporterAdapter protocol, Execution dataclass
├── registry.py       # source string → adapter
├── tradovate.py
├── ninjatrader.py
├── mt5.py
├── tradingview.py
└── generic_csv.py    # user-mapped columns, the fallback
```

**Adapter contract:** `detect(headers) -> bool`, `parse(file) -> list[RawExecution]`, `source_name`.

**Pipeline:** upload → detect source (or user selects) → parse → normalise symbols and timestamps → dedupe against `external_id` → stage for review → user confirms → insert executions → run grouper → refresh `daily_stat`.

**Source-specific notes:**

- **Tradovate** exports fills with symbol, buy/sell, qty, price, timestamp. Straightforward. Timestamps often lack timezone — must ask the user once and store per-source.
- **NinjaTrader** — use the *Executions* export, not *Trade Performance*. The latter has already grouped trades using its own logic, which will conflict with yours.
- **MT5** exports deals, which map cleanly to executions. Respect `DEAL_ENTRY` values: `IN` opens, `OUT` closes, `INOUT` reverses. Also carries swap and commission columns — swap must be captured, since overnight forex holds accumulate meaningful cost.
- MT4 is order-based rather than deal-based; support it only if needed.
- **TradingView** — either broker-connected fills or the strategy tester's list of trades. The latter is already grouped; treat it as a lower-fidelity source.

**Deduplication is mandatory.** Users re-import overlapping date ranges constantly. Unique constraint on `(account_id, external_id)` where `external_id` exists; fall back to a hash of `(account, symbol, side, qty, price, timestamp)`.

**Always show a review screen before committing.** Row count, date range, detected instruments, unrecognised symbols, duplicates skipped. Never silently import.

## 5. Features

### 5.1 Must have (v1)

- **Trade log** — virtualised table, filterable by account, date range, instrument, session, playbook, tag, outcome. Saved filter views. Column visibility and density toggle. Inline expand for a quick preview without navigating away.
- **Trade detail** — full execution breakdown, screenshots, playbook checklist, tags, notes, computed metrics. **[1.1]** Includes the exit-legs R sparkline (§2.2) and entry slippage (§2.3) where available.
- **Manual entry** — keyboard-first modal. Symbol autocomplete, side, qty, entry, stop, target. Tab order must be correct; Enter submits. Stop field is prominent because it gates R. **[1.1]** Planned-entry field alongside stop/target, used for slippage computation.
- **Screenshot attachment** — clipboard paste as the primary path, file picker secondary. Traders screenshot charts constantly; making them save-then-upload is what kills journaling habits. Upload direct to S3 via presigned URL.
- **CSV import** — as specified in section 4.
- **Dashboard** — metric tiles (net R, net P&L, win rate, expectancy, profit factor, max drawdown), equity curve with drawdown segments highlighted, session breakdown, calendar heatmap. **[1.1]** Add an "avg entry slippage (R)" tile — see §2.3.
- **Calendar heatmap** — month grid shaded by daily net R, click to drill into that session's trades. Uses `session_date`.
- **Prop account health** — section 3, including **[1.1]** concurrent correlated-risk exposure.
- **Playbooks** — define setups with explicit rule checklists. Tag trades to a playbook, tick rules at review time.
- **Analytics: edge report** — performance sliced by session, instrument, day of week, hold-time bucket, playbook, tag, direction, **[1.1]** proximity to high-impact econ events, and entry slippage bucket. Each slice shows trade count, win rate, avg R, total R, expectancy. **Grey out any slice with fewer than 20 trades and label it low-confidence** — small-sample noise presented as insight is actively harmful.
- **Rule adherence analysis** — average R for rule-following vs rule-breaking trades, per playbook and per individual rule. The headline feature.
- **Journal entries** — daily and weekly review notes with prompts.
- **[1.1] Full data export** — a single "export everything" action producing JSON (and CSV per table) of every account-scoped table. Non-goals explicitly exclude tax/accounting exports, and this isn't that — it's data-ownership insurance. The 7-day RDS backup window (§8) protects against infrastructure failure, not against "I want my data out to look at in a spreadsheet" or the more important case of the user simply wanting a copy of years of irreplaceable journal history they own. Cheap to build (it's a set of `SELECT * WHERE account_id = ...` calls), and it belongs in v1, not deferred as a nice-to-have.

### 5.2 Should have (v1.5)

- **Mistake cost accounting** — tag trades with `moved stop`, `oversized`, `no setup`, `chased`, `revenge`. Show cumulative cost per mistake type in R and currency. Attaching a number is what makes it register.
- **Tilt detection** — automatically flag trades entered within N minutes of a loss at above-average size, and trades taken after X consecutive losses. Pure computed insight from existing data; cheap to build, disproportionately useful.
- **What-if simulator** — recompute the equity curve with a filter removed. "Your curve excluding Asia session." "Your curve excluding rule-breaking trades." Non-destructive, comparative overlay against actual.
- **R-distribution histogram** — reveals whether the edge comes from a few outliers or a consistent base.
- **Streak and session-count tracking** — trades per session vs performance. Overtrading shows up here immediately.

### 5.3 Could have (v2)

- MFE/MAE analysis with real intraday price data, to evaluate stop and target placement objectively. Requires a market data source; scope separately.
- Read-only shareable link for a mentor.
- Weekly emailed summary via SES.
- Tag auto-suggestion from note text.

## 6. UI specification

The interface is the primary quality bar for this project. Specifics, not vibes.

### Palette

Dark-first. Light mode is a v2 concern.

| Token | Value | Use |
|---|---|---|
| `--bg-canvas` | #0B0D10 | Page background |
| `--bg-surface` | #151A1F | Cards, panels |
| `--bg-elevated` | #1C2229 | Modals, popovers |
| `--border` | rgba(255,255,255,0.06) | Hairlines |
| `--border-strong` | rgba(255,255,255,0.12) | Hover, emphasis |
| `--text-primary` | #E8EAED | Body |
| `--text-secondary` | #9BA3AE | Labels |
| `--text-muted` | #5F6B77 | Metadata |
| `--win` | #4ADE80 at ~70% sat | Profit |
| `--loss` | #F87171 at ~70% sat | Loss |
| `--accent` | #60A5FA | Single interactive accent |

**Rules:**

- **Never pure black.** #000 against light text causes halation and is genuinely tiring over long sessions.
- **Elevation via borders, not shadows.** Shadows read as noise on dark surfaces.
- **Desaturate the semantics.** #00C853 / #FF1744 are the instinct and they are exhausting. Pull saturation back roughly 30%.
- **One accent hue.** Win/loss already carries the semantic load; a second competing colour is what makes dashboards feel loud.
- **Ship a colourblind palette toggle** (blue/amber instead of green/red). Around 8% of men cannot reliably distinguish the default, and it is a CSS variable swap.

### Typography

- UI: Inter or Geist, weights 400 and 500 only. Never 600+.
- Numbers: `font-variant-numeric: tabular-nums` everywhere a number appears. Non-tabular figures make decimal points jitter row-to-row in a P&L column and it looks amateur instantly. This is the single highest-leverage detail in the whole spec.
- Price columns specifically: JetBrains Mono or Geist Mono.
- Scale: 12 / 13 / 14 / 16 / 22 / 28. Line height 1.5 body, 1.2 headings.

### Layout and interaction

- Persistent left sidebar, collapsible. Account switcher pinned at the top, since every number is account-scoped.
- Content max-width 1440px; tables may go full-bleed.
- Density toggle (comfortable / compact) on all tables, persisted.
- Command palette (`Cmd+K`) for navigation and quick trade entry.
- Skeleton loaders, never spinners, on data views.
- Empty states name the action ("Import your first trades"), never apologise.
- Respect `prefers-reduced-motion` on all chart animations and transitions.
- Chart tooltips follow the cursor with a crosshair; no animated entry on hover.
- Keyboard focus visible on every interactive element.

### Copy

Sentence case throughout. No exclamation marks. No "successfully". Numbers always carry their unit (`+2.4R`, `−$168.00`), and negative values use a proper minus sign (U+2212), not a hyphen.

## 7. Technical architecture

### Repository layout

Feature-folders on the frontend, not type-folders. It scales far better past ~40 components.

```
trade-journal/
├── frontend/
│   ├── src/
│   │   ├── features/       # trades, analytics, playbook, import,
│   │   │                    # accounts, journal, dashboard
│   │   ├── components/ui/  # shadcn primitives
│   │   ├── lib/             # api client, formatters, date utils
│   │   ├── hooks/
│   │   └── styles/tokens.css
│   ├── index.html
│   └── vite.config.ts
├── backend/
│   ├── app/
│   │   ├── api/v1/          # routers
│   │   ├── models/          # SQLAlchemy
│   │   ├── schemas/         # Pydantic
│   │   ├── services/        # grouping, pnl, prop rules
│   │   ├── analytics/       # pandas computations
│   │   ├── importers/
│   │   ├── core/            # config, db, deps
│   │   └── main.py
│   ├── alembic/
│   ├── tests/
│   └── pyproject.toml
├── infra/                    # AWS CDK (Python)
├── docker-compose.yml         # postgres + minio for local dev
└── README.md
```

### Stack

**Frontend** — React 18, Vite, TypeScript, Tailwind, shadcn/ui, TanStack Query (server state), TanStack Table (virtualised grid), Recharts (analytics), `lightweight-charts` (any candle view), `date-fns-tz`, Zod.

Generate the API client from FastAPI's OpenAPI schema (`openapi-typescript`). Free end-to-end types without a monorepo.

**Backend** — Python 3.12, FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2, pandas + numpy for analytics, `zoneinfo`, pytest.

**Database** — Postgres 16. Window functions do the equity curve and drawdown series; pandas handles the slicing and aggregation.

### Testing priorities

Coverage effort should be concentrated, not uniform. The three things that must have thorough unit tests:

1. **Trade grouping** — including flips, partial fills, rollovers, out-of-order timestamps.
2. **P&L and R computation** — one test per instrument in the seed table, both directions, with fees.
3. **Session date assignment** — around the 17:00/18:00 ET boundary and across DST transitions in both hemispheres.

If those three are correct the app is trustworthy. If any is wrong, every number in the UI is wrong and it will not be obvious.

**[1.1] Property-based testing for the grouper.** Example-based tests catch the edge cases you already thought of (flip-in-one-fill, rollover, out-of-order). The grouper's real risk is the edge case nobody thought of. Use `hypothesis` to generate random sequences of signed fills (varying quantity, price, and out-of-order timestamps) against invariants that must hold regardless of input: sum of signed quantities across all resulting trades equals the sum of input signed quantities; every trade's position path touches zero exactly at open and close; recomputation from the same executions is byte-identical (idempotency, already required in §2.1). This is a natural fit given how combinatorial the flip/partial-fill/rollover interactions are, and it's a few hours of work on top of the example-based suite already planned.

## 8. AWS deployment

Single user, so optimise for cost and simplicity rather than scale.

```
Route 53 → CloudFront ─┬→ S3 (React static build)
                         └→ Lambda Function URL (FastAPI via Mangum)
                                ↓
                          RDS Postgres (t4g.micro, private subnet)
                                ↓
                          S3 (screenshots, presigned URLs)
```

**Backend as a Lambda container image**, not a zip. pandas + numpy + SQLAlchemy pushes uncomfortably close to the 250MB unzipped limit; the ECR container path allows 10GB and removes the problem entirely. Wrap FastAPI with Mangum. Cold starts of 1–3s are irrelevant for a single user, and the function scales to zero between sessions.

**Alternative if cold starts annoy you:** ECS Fargate or App Runner, roughly $9–15/month, always warm. Not recommended initially.

**Database.** RDS `db.t4g.micro` is free-tier eligible for the first 12 months, then roughly $12–15/month. Aurora Serverless v2 can scale to zero ACUs, which may work out cheaper for intermittent use — verify current pricing before choosing, as this changed relatively recently.

**Screenshots.** S3 with presigned PUT URLs so uploads bypass Lambda entirely (avoiding the 6MB payload limit). Serve via CloudFront with signed URLs. Lifecycle rule to Intelligent-Tiering after 90 days.

**Auth.** "Single user, no auth" is fine locally, but this will be on the public internet with your complete P&L history on it. Minimum viable: Cognito user pool with exactly one user, JWT verified in a FastAPI dependency. Free at this volume, roughly half a day of work, and it means adding a second user later is a config change. The `user_id` column should exist on all tables from day one with a default, even while unused.

**[1.1] Observability.** A Lambda that scales to zero between sessions is also a Lambda that can fail silently for weeks with a single user who isn't watching logs proactively — a broken import parser, a mis-migrated schema, a cron-refreshed `daily_stat` job silently erroring, and nothing surfaces it until the numbers look wrong. Minimum viable: CloudWatch Alarms on Lambda error rate and 5xx rate wired to an SNS topic emailing the one user, plus a lightweight error tracker (Sentry's free tier is enough at this volume) for stack-trace-level visibility into exceptions that CloudWatch logs alone make tedious to dig through. This is a few hours of setup in Phase 7 (§9), not a new phase.

Everything as CDK (Python). Same language as the backend, and it means the whole stack is reproducible and reviewable. Console-clicked infrastructure cannot be redeployed or shown in a repo.

**Set a billing alarm at $10 before deploying anything.** Also set RDS `deletion_protection` and a 7-day automated backup window — this database holds data you cannot reconstruct.

Estimated cost: near zero in year one under free tier, roughly $15–20/month after.

## 9. Build phases

**Phase 1 — Domain core.** Schema, migrations, instrument seed data, P&L engine, trade grouping algorithm, R computation, session assignment. Full test coverage on all of it, including **[1.1]** property-based tests on the grouper. No UI. This is the foundation and it is the wrong place to move fast.

**Phase 2 — Backend API.** CRUD for accounts, trades, executions, tags. Manual entry endpoints. Basic aggregate stats.

**Phase 3 — Frontend shell.** Design tokens, layout, sidebar, account switcher, trade table, manual entry modal, trade detail. Establishes the visual language everything else inherits.

**Phase 4 — Import.** Adapter framework plus Tradovate first, then NinjaTrader, then MT5. Review screen and deduplication.

**Phase 5 — Analytics.** Dashboard, equity curve, calendar heatmap, edge report, session breakdown, **[1.1]** entry-slippage and econ-event slices.

**Phase 6 — Playbooks and prop rules.** Playbook CRUD, rule checklists, adherence analysis, prop ruleset engine, account health screen, **[1.1]** concurrent correlated-risk exposure.

**Phase 7 — Deploy.** CDK stack, CI, Cognito, S3 uploads, **[1.1]** CloudWatch alarms and error tracking.

**Phase 8 — Refinement.** Tilt detection, mistake costing, what-if simulator, command palette, keyboard shortcuts, **[1.1]** full data export.

Phases 1 and 3 deserve disproportionate care. Phase 1 because errors there are invisible and poison everything downstream; phase 3 because the design decisions made there are the ones you will be living inside.

## 10. Open questions

1. **MFE/MAE data source.** Needed for accurate trailing drawdown estimation and stop-placement analysis. Options: manual entry, or a price data API (Databento and Polygon both cover CME; forex is easier). Defer to v2 but keep the columns in the schema.
2. **Swap and rollover fees on forex.** MT5 reports these per deal. Confirm whether they should reduce `net_pnl` or be tracked separately as a cost of carry — it affects R calculations on multi-day holds.
3. **Prop ruleset presets.** Rather than shipping firm presets that go stale, ship a blank template plus documentation, and let the user enter their account's actual parameters from their firm's dashboard.
4. **Multiple simultaneous accounts.** Does a "combined" view across all prop accounts make sense, or is per-account always the correct scope? Leaning per-account only, to avoid meaningless aggregate statistics. **[1.1]** Even under a per-account-only scope, the concurrent correlated-risk check in §3 still matters *within* a single account whenever it trades more than one correlated instrument (GC + MGC), so it isn't gated on resolving this question.
5. **[1.1] Economic calendar data source.** A static, manually-maintained CSV of scheduled high-impact releases is enough for v1 (§2.6) since the set of recurring US macro releases is small and known in advance. Confirm whether a live calendar API is worth it later, or whether manual quarterly updates stay sufficient indefinitely given the single-user scope.
