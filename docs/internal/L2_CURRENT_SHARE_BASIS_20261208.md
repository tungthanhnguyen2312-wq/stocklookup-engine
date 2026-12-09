# L1 / L2 — personal scope, LOCAL valuation index and current share basis (2026-12-08)

## Owner scope decision (2026-12-08)

The Owner chose **scope A: personal/family use**. Stock Lookup must let the Owner analyse
stocks **without an AI**: the private LOCAL surface is the primary reading surface, AI research
is optional. Investment-first priorities follow; release breadth, public Dashboard values and
new commercial sources are not goals of this scope. Daily/PIT stay passive (Owner-launched only).

## L1 — private LOCAL valuation index (RELEASED, #332 / `ef03d4d5`)

Post-handoff private surface streams the retained `current_research_valuation_context_artifact.json`
and writes a LOCAL-only valuation table (P/E, P/B, EPS, BVPS, ROE, ROA, EV/Sales) with per-method
source, period, share-basis date, warnings and screen eligibility. Display/filter/sort only.
`LIVE_ACCEPTED` is pending the next Owner Daily.

## L2 — current share basis recovery (RELEASED, #333 / `e6bb276e`; live acceptance pending next Owner Daily)

**Problem (08/12 retained session).** Provider (VCI) share counts dated 14/08 were withheld for
the large caps: BID, HDB, TCB, VPB, FPT, MSN `PROVIDER_REPORTED_STALE` (HOSE 08/12 outstanding
volume contradicts VCI), SSI and VCB `UNVERIFIABLE_FRESHNESS` (undated ISS event). PNJ was held in
the L1 index for an apparent ~275M vs 511.7M share conflict.

**Change (reuses the existing VSDC/HOSE share resolver; no new registry or acquirer).**

1. `vsdc_hose_share_staleness_prototype` activated (`config/official_source_registry.json`; VSDC
   admitted 2026-11-24). Retained VSDC registration notices can supply
   `official_registered_shares` (includes treasury shares; labelled) when published after the
   provider observation.
2. Exact corroboration, only where the provider count is already withheld: the latest VSDC
   registration is used when it equals **to the share** the session-known HOSE row (outstanding or
   listed volume). The HOSE witness is never the count.
3. Parser supports the older VSDC "Chứng nhận điều chỉnh ... lần thứ N" certificate (VCB),
   reconciled by par-value arithmetic or blocked.
4. Share basis `observation_date` is the ISO publication date (a full timestamp had blocked the
   D3 EPS proxy with `PROVIDER_SHARE_BASIS_DATE_UNRESOLVED`).
5. PNJ hold removed: 511,721,959 = HOSE outstanding 08/12 = VCI; HOSE listed 511,891,518 = VSDC
   26/05/2026 after the 1:2 bonus. The ~275M figure was a sum of quarterly EPS on mixed share bases.
   Resolving the share count does not resolve the price: independent PNJ price correctness
   remains unproven (2026-12-02 closeout), so a separate `UNRESOLVED_PRICE_BASIS_REVIEW` keeps
   PNJ's price-based columns (P/E, P/B, EV/Sales) observe-only (`PRICE_BASIS_UNPROVEN_OBSERVE_ONLY`).

**Share sources.** VSDC `vsdc.vn/vi/ad/<id>`: BID 200382 (7,778,229,473), HDB 202038
(6,506,859,219), VPB 201785 (10,000,000,000), FPT 202030 (1,885,727,648), SSI 200444
(3,003,293,801 = HOSE listed), TCB 203456 (10,629,355,539), MSN 197714 (1,534,951,081, ESOP),
VCB 181754 (8,355,675,094, certificate 16/04/2025), PNJ 196108 (511,891,518). TCB/MSN/VCB/PNJ were
retained on 2026-12-08 by `tools/retain_vsdc_share_notices.py` into the
`official-evidence-vsdc/share-notices-20261208` landing root.

**FPT/MSN `ERR_GAP_QUARTER`.** Only the V-OWNER operating-cash-flow TTM standalone-quarter
cross-check; common to all tickers; does not block P/E, P/B, EPS or BVPS.

**Offline replay (08/12 retained inputs, flag OFF vs ON).** OFF reproduces the retained artifact
(0 differing records). ON: +81 stale and +2 unverifiable become registered; 40 lagged become
registered (median change 0 %); 6 lagged become stale (CCC, CMV, PDV, SJS, SMC, VBB — fail-closed
from VSDC record-date notices). Tiers ON: registered 123, lagged 1,342, stale 41, unverifiable 1.

| Ticker | P/E | P/B | EPS | BVPS | Screen note |
|---|---|---|---|---|---|
| BID | 5.50 | 0.97 | 4,452.64 | 25,348.10 | eligible |
| HDB | 6.94 | 1.49 | 2,966.91 | 13,787.24 | eligible |
| TCB | 7.74 | 1.18 | 2,694.39 | 17,600.97 | eligible |
| VCB | 9.57 | 1.57 | 4,985.98 | 30,358.85 | eligible |
| VPB | 6.32 | 1.05 | 3,118.41 | 18,696.30 | eligible |
| SSI | 12.18 | 1.37 | 1,482.18 | 13,026.30 | P/E observe-only (non-recurring warning) |
| FPT | 8.77 | 2.10 | 5,455.51 | 22,735.83 | P/E observe-only (non-recurring warning) |
| MSN | 10.81 | 2.35 | 6,199.43 | 28,487.57 | eligible |
| PNJ | 3.36 | 0.43 | 3,302.05 | 25,760.69 | still LAGGED (VCI); price basis unproven → P/E, P/B observe-only; EPS/BVPS eligible |

All eight targets: `OFFICIAL_REGISTERED_SHARES`, valuation consistency COHERENT (gaps 0.0).

LOCAL index coverage (eligible in brackets), L1 published → L2 replay: rows 760 → 817;
P/E 24 (16) → 32 (22); P/B 645 (642) → 711 (708); EPS 23 (20) → 31 (29); BVPS 419 (418) → 462 (462);
ROE/ROA 31/31 unchanged; EV/Sales 16 → 18. All 31 V-OWNER tickers now carry a P/E.

**Capacity.** Standard successor `l2_current_share_basis_corrective` (archive
`tests/fixtures/l2_current_share_basis_v1_sources/`); no new capacity measurement.

**Release prerequisites (not done; no push/merge/release in L2).** Daily reads VSDC events only
from governed roots. Production retained-evidence has no VSDC manifest, so the flag alone has no
Daily effect: release must place the retained VSDC notices (20261124 + 20261208 sets) into a
governed root (e.g. retained-evidence `data/official-evidence/`) under the existing acquirer
manifest contract, then the next Owner Daily measures LIVE coverage.
