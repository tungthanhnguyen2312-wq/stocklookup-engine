# Owner Daily host preflight V1

`owner_daily_host_preflight/v1` is a read-only, point-in-time operator gate. Authority
effect is `NONE / OWNER_DAILY_HOST_PREFLIGHT_ONLY`. It does not acquire evidence,
contact providers, kill processes, clean disk, or write repository/runtime state.

Run `python -B tools/check_owner_daily_host_preflight.py` in the canonical main
checkout immediately before launch. Optional `--root` and `--retained-root` select
explicit observation roots; retained-root otherwise honors
`STOCK_LOOKUP_RETAINED_EVIDENCE_ROOT`. Output is stdout JSON only. Exit codes are
0 READY, 2 AMBER (operator action required), and 3 BLOCKED. No diagnostic-file writer
is provided. Current machine readings are observations, not durable launch permits.

| Dimension | READY | AMBER | BLOCKED |
| --- | --- | --- | --- |
| Available system commit | >=12.0 GiB | 9.2–12.0 GiB | <9.2 GiB or unknown |
| Available physical | >=6 GiB | 2.5–6 GiB; recommended amber band starts at 3.5 GiB | <2.5 GiB or unknown |
| C: free | >=25 GiB | 17–25 GiB | <17 GiB or unknown |
| Writers | None observed | — | Runtime writer, Git index lock, or unobservable writer state |

These are evidence-backed Windows V1 operator bands, not universal requirements.
The [October-27 final corrective](owner_daily_16gb_host_and_pipeline_memory_recovery_v1_contract.md#final-admission-corrective--october-27)
capped physical READY at 9.25 GiB; the [November-2 measured-envelope corrective](owner_daily_16gb_host_and_pipeline_memory_recovery_v1_contract.md#november-2-measured-physical-admission)
replaces that with 8.202 GiB (measured private peak + Owner allowance + runtime-enforced reserve)
for the fingerprinted optimized pipeline when
the retained IID is no larger than the measured 2,394,768,092-byte artifact, or than the
bound its [live-Daily requalification](owner_daily_16gb_host_and_pipeline_memory_recovery_v1_contract.md#november-6-live-daily-iid-requalification)
entries support (at most +1 %, 2,418,715,772 bytes).
Qualified commit READY is at most 10.25 GiB: the 8 GiB aggregate Job, the
0.25 GiB Owner allowance, and the 2 GiB runtime reserve. Its floor keeps the
9.2/12 ratio beneath that cap. The 7 GiB process ceiling is unchanged. Missing
qualification or a larger IID retains the legacy scaled bands below, except for
the separate finite tree-ceiling envelope described next.

**December 1 recovery:** exact source pins and the retained guarded November-30
Daily qualify IID scale through **2,468,596,284 bytes** with physical READY
**9.25 GiB**: the enforced **8 GiB aggregate private-commit Job ceiling**,
0.25 GiB Owner allowance and 1 GiB physical reserve. Commit READY is 10.25 GiB.
This does not extend the old 8.202-GiB measured-peak envelope or extrapolate
future growth. One byte beyond the new bound, a missing receipt or changed
source falls back to legacy. The strict runtime guard (7 GiB process / 8 GiB
tree, 1/2 GiB physical/commit floors) is mandatory. Using the full tree ceiling
budgets added workload without assuming unchanged old stage peaks. See
[the recovery record](internal/DAILY_20261201_RESOURCE_REGRESSION_RECOVERY.md).

**Immediate successor, same day:** the Owner's 9.188-GiB clean baseline still
refused that 9.25-GiB profile. The measured runtime-coherence corrective removes
two full Workspace text/graph loads. A separate exact-source receipt now admits
the same finite IID scale at **8.25 GiB physical / 10.25 GiB commit**, conditional
on a **strict 7-GiB aggregate Job**, also bounded at 7 GiB per process. The Owner
launcher passes that qualified aggregate maximum to the existing kernel guard;
it cannot launch an 8-GiB tree under the smaller budget. Physical is the full
7-GiB maximum + 0.25-GiB Owner + the unchanged 1-GiB reserve. The 2-GiB runtime
commit reserve stays intact. Missing/malformed new qualification retains the
older 9.25-GiB profile; changed source or excess IID scale still refuses the
lower budget. All capabilities remain enabled. This is bounded stage evidence
and enforced conservative containment, not a new live-Daily acceptance. See
[the immediate recovery record](internal/DAILY_20261201_IMMEDIATE_RESOURCE_RECOVERY.md).
The unspecified 2.5–3.5 GiB physical band conservatively requires operator action.
Unknown pagefile state, missing IID model input, or unqualified current-main
provenance produces at least AMBER. Missing T0 is optional metadata and does not
affect host readiness or first capture-marker eligibility. No composite score exists.

Windows `GetPerformanceInfo` supplies physical RAM and system commit limit/current
commit/available commit. Local CIM supplies pagefile allocation/use and process
inventory. Only sanitized process names, PIDs, working-set sizes and writer roles
are emitted; command lines are private classification inputs. The invoking Owner
process and its launcher ancestors are excluded. Other relative Daily/Producer
entry commands and repository-bound runtime interpreters are possible writers.
Unknown runtime command lines fail closed. Git observations use local refs and
`--no-optional-locks`; no fetch, refresh write, or remote call occurs. Tracked dirty
worktrees are reported as observations, not falsely asserted to be running writers.
The existing repository cleanliness gate remains separate. This observation does
not reserve the host or eliminate the race with a writer starting afterward.

Only known IID and immutable T0 family paths are globbed at their defined depths.
Payloads are never loaded. The latest session/largest same-session IID file is used
conservatively. Its byte size is multiplied by **5.05**; `peak_basis` is
`MODELED_FROM_RETAINED_CURRENT_MAIN`. Provenance is the owner's 2026-10-04 forensic
directive on main `2c6c79224ae2a3a57b50dae7b96666bd2ec09715`. Baseline current-main
IID scaling estimate is not the Daily high end. The final real-scale retained
benchmark on main `bf881cd4cc9453d351389de87ed2312c4a9e0150`, supplied by the owner
on 2026-10-04, measured unchanged Producer `build_delivery` at approximately
**+2.88 GiB transient over ~1.98 GiB resident**; streaming T0 is no longer the peak.
It revises the Daily-child working band to **6.5–8.0 GiB**, with **8.0 GiB a floor
for the high end, not a hard ceiling**. This is retained-benchmark provenance,
not measured Monday telemetry. It tightens the baseline commit bands to 12.0/9.2 GiB.
The historical **9,853,145,088-byte** pre-streaming peak is **STALE** for this model,
retained as historical metadata, not deleted or relabeled in historical evidence.
The existing 7 GiB scaling reference is retained conservatively, not asserted as
an upper bound. Above an IID scaling estimate of 7 GiB, memory bands scale by
that estimate /7 GiB; smaller inputs
never lower the baseline bands. Disk bands stay fixed. Future code or input changes
may require renewed model qualification; the estimate is not a memory guarantee.

The [offline financial scope transition](../tests/fixtures/offline_financial_capacity_source_transition_v1.json)
excludes exactly the four private Conditional Financial Research source paths.
The ordinary Daily import and launcher closure cannot reach those paths. The
release test checks static and resolved dynamic edges, launcher targets and
references in fingerprinted source. All other tracked executable and config
paths remain subject to exact SHA-256 comparison. A change that imports or
launches one of the excluded paths from Daily changes the protected caller and
invalidates the receipt. Only the preflight source-enumeration hash changes in
the receipt. Its measured envelope and runtime safeguards retain their original
qualification.

The normal Owner launcher evaluates it inside phase 1 (Repository preflight), after the
repository preflights and before Canonical Daily is shown as started; a non-READY result is
phase 1 FAILED with step `Host preflight`, and the child is spawned right after phase 2 BEGIN.
In the owner result, nested `telemetry.status` is progress-sidecar health only (also exposed as
`telemetry_health` with `status_scope = TELEMETRY_SIDECAR_HEALTH_ONLY_NOT_RUN_OUTCOME`); the
top-level `status` is the run outcome. Results written before 2026-10-05 lack the two explicit
fields and are not reinterpreted.
BLOCKED refuses acquisition; AMBER refuses automatic launch. The reported failing
dimension must satisfy its qualified capacity rule before launch. There is no override flag. READY
continues through the existing Daily evidence/runtime gates; it does not bypass
them. Verified completed-session publication replay does not launch acquisition
and retains its existing gates. Launcher logging/journaling is separate from this
read-only tool.

Terminal implementation disposition: `OWNER_DAILY_HOST_PREFLIGHT_V1_COMPLETE`.
Monday launch requires a fresh READY result plus existing release/environment,
evidence, runtime, session/window and calendar receipt gates. Offline registration needs
HL admission under standing delegation; Daily starts only by the Owner's click or, once activated, the qualified 16:15 task, which passes this same preflight. The original pending
calendar/first-real acceptance state here is historical; see [ACTIVE_STATE](ACTIVE_STATE.md). Capture marker semantics remain
`CAPTURE_COMPLETENESS_ONLY`; T0 availability is independently exposed by Monday
acceptance. No core memory refactor or analytical capability/authority change.

### 2026-12-04 P0 streaming handoff & bounded restage qualification (`P0_RECOVERY_TREE_STATUS`)

The finite `2026-12-04` successor profile (`BOUNDED_RESTAGE_AND_STREAMING_HANDOFF_UNDER_SEVEN_GIB_TREE_20261204`)
bounds IID through **2,475,560,867 bytes** under the enforced **7 GiB** per-process and aggregate Job tree
ceiling (**8.25 GiB physical / 10.25 GiB commit**, with 1 GiB physical / 2 GiB commit runtime reserves preserved),
supported by: (a) compact streaming M1 handoff verification in `tools/run_owner_daily.py` (`resolve_m1_handoff_authority`,
3.534 GiB to 0.706 GiB commit peak under 1.5 GiB guard), (b) bounded `2,475,560,867 B` presentation + restage with
2 GiB held caller data (`7,189,733,376 B` / 6.696 GiB peak private & aggregate Job commit under 7 GiB guard, byte-identical
outputs), and (c) the retained `2026-12-04` Production guarded Daily at the exact `2,475,560,867 B` IID under 7 GiB limits.
Exceeding `2,475,560,867` bytes (even `+1` byte), missing/mismatched `p0_handoff_capacity_source_transition_v1.json`
source pins, or lowering/removing the 7 GiB tree ceiling fails closed to `LEGACY_IID_MODEL`. No release authority is implied.
