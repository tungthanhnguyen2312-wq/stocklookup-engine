# V-OWNER D3 wiring — 2026-11-29

Task `HL-20261129-CODEX-VOWNER-D3-WIRING`, delegated by the Head Leader; base
`5eca21bd72cdaae8235569babbbf7f33d94a0eee`. Edit-only DEV implementation, pending
HL staging/review/retention/release. No Git writes, agents, Daily launch, acquisition,
credential access, Production/runtime writes or deployment occurred.

The optional retained-snapshot loader joins V-OWNER only in the valuation-local
D3 tail. Official/D2 wins, then V-OWNER, then retained VCI/KBS. Provider operands
are evaluated separately. Existing DNSE price/share/CA gates remain in force;
no new share basis is introduced. Private methods carry all D3 limits, the
V-OWNER label, attribution and vendor-date-only clock. Public values are DENY;
private AI Handoff receives derived metrics and hashes, never source rows.

## Snapshot and import

The corrected extractor is `vietstock_owner_export/1.1.0`. It preserves every
observation, includes parent hierarchy in the cell key and uses B02-CTCK 200 minus
203 for parent PAT (never 201). Bank Circular 49 parent PAT is the explicit XV
line; bank VIII and securities B01 410/418 equity mappings retain explicit NCI
limits. Missing NCI is never zero: total-equity fallback carries
`NCI_NOT_DEDUCTED`. The qualified interest-bearing-debt fact remains blocked;
EV's separate borrowings operand explicitly includes finance leases.

The combined 31-ticker normalized snapshot contains 150,765 observations and 391
facts, with **0 conflicts** (the original 1.0.0 combined snapshot reported 1,253).
It supplies 241 usable semantic rows: parent PAT TTM 31, revenue TTM 21, PBT TTM
30, CFO TTM 31, total equity 31, parent equity 27, assets 31, cash 22 and borrowings
17. PBT/CFO are retained operands; no missing EBITDA components are invented.

The [enabled pin](../../config/vietstock_owner_research_snapshot.json) binds:

- Relative retained directory: `operations-review/vietstock-owner-research-v1/bdc1d7598fb9ab3f8fa7e5eea1553e6e0aa2e53a8d56fc7d1faec7dab5b5e73f/`.
- Rows SHA-256: `bdc1d7598fb9ab3f8fa7e5eea1553e6e0aa2e53a8d56fc7d1faec7dab5b5e73f`.
- Facts SHA-256: `c6d68848103e698f2d2b08b4b4554bb29679481e0dbbf14c1bbc19906a2e4678`.
- Grant: `HL_OWNER_20261129_VIETSTOCK_OWNER_ACCOUNT_PERSONAL_RESEARCH`.
- Clock: `VENDOR_DATES_ONLY_NOT_PIT`.

The old landing snapshots are read-only and remain unchanged. Corrected output
was regenerated under `.stocklookup/scratch/vowner/normalized-final/`; its combined
source-set directory is
`da24318211b96cfe0c69549b7261f7c6318fb43093765c6041ba3dda92ae705f`.
The retention tool was run against `.stocklookup/scratch/vowner/retained-test/`
and reverified the copied payload. HL can retain that corrected normalized
directory with `tools/retain_vietstock_owner_snapshot.py --normalized-dir
<corrected-normalized-directory> --retained-root <Production-retained-evidence-root>`.
The tool refuses mismatched hashes and existing conflicting bytes. Loading an
absent or invalid snapshot returns an absent provider and never breaks Daily.
A 1.0.0 normalized directory deliberately fails the 1.1.0 pin.

## Read-only replay

Both runs used the same approved interpreter with empty HOME/USERPROFILE:

```text
<delegated-python> tools/replay_provider_research_valuation.py --evidence-root <read-only-retained-evidence-root> --session 2026-11-27 --unblock --vietstock-owner-root <Owner-landing-directory> --output .stocklookup/scratch/vowner/final-1.json
```

The second command changes only the output to `final-2.json`. The landing manifest
and every workbook hash are checked; the corrected normalized output is rebuilt
in temporary scratch and checked against the pin. Retained raw/evaluated/semantic
input identities and hashes are verified, and their bytes are checked unchanged
after replay. This is the D3 materialization tail over the 27/11 retained session,
using vendor dates; it is **not** a full Daily rerun or historical-PIT evidence.

The outputs are byte-identical: **5,817,763 bytes**, SHA-256
`a5d4386d6d948b6945b597f6d77eb4b3f1571ca0b0ac57ee03437865361d1234`. Denominator: **1,683**.
There are **0 public numeric leaks**; V-OWNER projection checks deny the whole
metric subtree, including numeric freshness/operands. Official/D2 precedence is
asserted during the replay. `367` existing methods change under
V-OWNER/legacy-sector fallback rules. No qualified Official/D2 method is replaced.

## Per-metric coverage

Cells are READY / RESEARCH_USABLE / blocked / N/A. These are dated replay counts,
not a fresh Production Daily measurement.

| Metric | Before (retained baseline + D3) | After (+ V-OWNER) |
|---|---:|---:|
| market_cap | 0 / 818 / 865 / 0 | 0 / 818 / 865 / 0 |
| P/E | 0 / 0 / 1683 / 0 | 0 / 0 / 1683 / 0 |
| P/E_TTM | 0 / 0 / 1683 / 0 | 0 / 24 / 1659 / 0 |
| P/B | 0 / 327 / 1342 / 14 | 0 / 334 / 1336 / 13 |
| P/B_CURRENT_RESEARCH | 0 / 691 / 978 / 14 | 0 / 691 / 978 / 14 |
| P/S | 0 / 6 / 1594 / 83 | 0 / 6 / 1594 / 83 |
| P/S_TTM | 0 / 0 / 1600 / 83 | 0 / 19 / 1581 / 83 |
| EPS | 0 / 0 / 1683 / 0 | 0 / 24 / 1659 / 0 |
| EPS_TTM_PROXY_CURRENT_SHARES | 0 / 0 / 1683 / 0 | 0 / 24 / 1659 / 0 |
| EPS_TTM_WEIGHTED_AVG | 0 / 0 / 1683 / 0 | 0 / 0 / 1683 / 0 |
| BVPS | 0 / 415 / 1268 / 0 | 0 / 423 / 1260 / 0 |
| EBITDA | 0 / 0 / 1600 / 83 | 0 / 0 / 1600 / 83 |
| EV | 0 / 333 / 1267 / 83 | 0 / 334 / 1266 / 83 |
| EV/EBITDA | 0 / 0 / 1600 / 83 | 0 / 0 / 1600 / 83 |
| EV/Sales | 0 / 6 / 1594 / 83 | 0 / 16 / 1584 / 83 |
| earnings_yield | 0 / 0 / 1683 / 0 | 0 / 24 / 1659 / 0 |
| earnings_yield_TTM | 0 / 0 / 1683 / 0 | 0 / 24 / 1659 / 0 |
| ROE | 0 / 0 / 1683 / 0 | 0 / 31 / 1652 / 0 |
| ROA | 0 / 0 / 1683 / 0 | 0 / 31 / 1652 / 0 |
| ROE_TTM | 0 / 0 / 1683 / 0 | 0 / 31 / 1652 / 0 |
| ROA_TTM | 0 / 0 / 1683 / 0 | 0 / 31 / 1652 / 0 |

## Private cohort values

Values are ratios, VND per current share, or VND (EV). ROE/ROA use ending equity/
assets proxies. `B` means blocked, `NA` sector-not-applicable. P/B values supplied
by existing Official/D2 inputs remain unchanged, even when V-OWNER has newer equity.

| Ticker | P/E TTM | EPS current-share TTM | BVPS | P/B | ROE TTM | ROA TTM | P/S TTM | EV |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| HPG | 6.121557490514818 | 3250.806682912722 | 17623.598586815453 | 1.465492536013219 | 0.18445759910491333 | 0.09683001485668337 | 0.7762285370957522 | 266898878448271.0 |
| SSI | B | B | B | B | 0.11378365732846643 | 0.047442797272023 | NA | NA |
| PAN | 3.0600632106670256 | 4918.199057959798 | 22175.968256670123 | 0.42583127943079707 | 0.2217805780128899 | 0.07427065008257325 | 0.23969104984632952 | 6775619140274.0 |
| POW | 5.781494187662238 | 2283.1468079945357 | 14060.180757225231 | 1.1676707530272354 | 0.1623838873352517 | 0.06427558409996886 | 0.6945187086302796 | 67411566560139.0 |
| EVF | 8.076767037222321 | 1306.2157112344107 | 14060.24300840179 | 0.7503426501018353 | 0.09290136098315463 | 0.01032733249827997 | NA | NA |
| ACB | 7.049808271231409 | 2773.125062106852 | 17919.63657544961 | 1.0909819469656004 | 0.15475342094304015 | 0.014575051393882174 | NA | NA |
| BID | B | B | B | B | 0.17565979639965693 | 0.009914395643679295 | NA | NA |
| CTG | 5.383726692185879 | 5479.475777033274 | 26544.71399446387 | 1.1113323732232518 | 0.2064243667562614 | 0.014417690762271505 | NA | NA |
| HDB | B | B | B | B | 0.2151927250294187 | 0.016891406107454272 | NA | NA |
| MBB | 5.630419504015191 | 3232.441203896287 | 15594.464535653722 | 1.1670807906478113 | 0.20728132065746382 | 0.017709013266824353 | NA | NA |
| TCB | 4.985669312048471 | 4041.583735067445 | 26401.442806030092 | 0.7632158646798552 | 0.15308192680077118 | 0.021726893860133167 | NA | NA |
| VCB | B | B | B | B | 0.1642346625463108 | 0.015531261269080138 | NA | NA |
| VPB | B | B | B | B | 0.166792666634967 | 0.01935952120230028 | NA | NA |

SSI, BID, HDB, VCB and VPB retain their share/ex-date vetoes. Their V-OWNER parent
PAT/equity data do not override an unqualified current share basis. All 31 tickers
can supply ROE/ROA TTM without current shares. No charter-capital share proxy or
invented treasury-share adjustment was added.

## Compatibility and verification

`vowner_d3_wiring_corrective` follows `vietstock_collection_stop_corrective`.
The receipt covers 8 changed existing pins and 5 newly included source paths
(including the three importer paths previously unpinned on this branch). Exact
prior-byte archives, LF/CRLF receipt peeling, successor lists and the E4 chain
link are tested. The E4 v2 digest remains
`788006c176614dfd2f927ce35125ba65299a380ff6cfdf289dacc9c0c719c719`.
No capacity measurement, resource threshold or release authority changes.

The post-close caller passes its existing retained-evidence root directly to the
valuation materializer. Its launcher AST pin was refreshed only after verifying
identical resolved invocation paths and unresolved subprocess sites against base.

Validation passed: 125 importer/D3 tests; all 31 layout checks (30 passed in the
broader run and the launcher-pin assertion passed after the reviewed refresh);
108 capacity/transition tests plus the 5 affected layout checks passed together
in the final focused run (113 passed, 1 platform skip, 1 explicit environment
exclusion). All 49 boundary/Owner-entrypoint checks also passed. `git diff --check` passed. No Daily was launched by these offline tests.

Tests use an
empty HOME/USERPROFILE and repository-local pytest basetemp. Capacity tests model
the planned Git source inventory by adding exactly the new snapshot config and
retention tool paths to the tracked inventory, because this task prohibits Git
writes. The actual live index-dependent capacity check remains false until the
HL stages these files; no runtime gate was bypassed. The Windows real process
inventory probe is excluded because this sandbox returns no process inventory;
its first observed failure is recorded in the scratch test log.
