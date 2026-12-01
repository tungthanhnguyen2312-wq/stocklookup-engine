# Daily December 1 resource regression recovery

Milestone: `DAILY_20261201_RESOURCE_REGRESSION_RECOVERY`. Scope ends with guarded
Production release and verification; Owner alone launches Daily.

## Diagnosis

Production `331179a8ff35901132e5bf6c81f3e198f55fe095` refused at phase 1:
available physical 10,153,132,032 bytes (9.456 GiB), legacy READY 10,685,495,343
bytes (9.952 GiB). Source fingerprint matched. The November-30 IID was
2,468,596,284 bytes, 49,880,512 above the live requalification cap 2,418,715,772.
The old measured envelope therefore correctly refused qualification and selected
the legacy 5.05-times-IID scaling model. No acquisition began.

The guarded November-30 Daily at `3a4897d5` completed, built that IID and passed
M1/handoff. Its retained result reports peak single-process RSS 6,821,167,104
bytes (6.353 GiB), versus 6,359,838,720 on November 26. Workload and peak did
increase; neither compatibility source-pin refreshes nor a successful prior
launch extend the old measured-private envelope. RSS is not private commit.
November 27 also had a genuine prospective frozen-record parsing regression,
fixed by PR298; that streamed reader remains in Production. Later source
successors preserve it. The current failure is the qualified-scale boundary,
not evidence that streaming was reverted.

## Minimal corrective and qualification

Keep the measured-peak path (8,807,153,664 physical bytes / 8.202 GiB) and its
old scale bound unchanged. Add a separate finite **tree-ceiling envelope**, at
most the exact completed November-30 IID size. Physical READY is
8 GiB enforced aggregate Job ceiling + 0.25 GiB Owner + 1 GiB reserve =
9,932,111,872 bytes (**9.25 GiB**). Commit READY remains 11,005,853,696 bytes
(10.25 GiB). This budgets the full tree ceiling instead of assuming the old
stage peak remains representative. It covers children and transient allocations.
The strict 7/8-GiB process/tree ceilings and 1/2-GiB runtime reserves remain
mandatory. There is no measured-peak extension, new benchmark claim, discarded
capability, analytical change, alternative launch path or guard bypass.

Reuse of the original completed, guarded whole-Daily evidence is appropriate
for this conservative ceiling envelope; the old requirement for a new offline
five-stage experiment remains applicable to extending the **8.202-GiB measured
envelope**. This recovery does not make that extension. A bounded read-only M1
verification at the exact new scale additionally checks all 1,683 records,
retained delivery/Brief/index identities and unchanged IID raw bytes under the
existing guard. It does not run Daily, create T0 or publish anything.

PR313 differences from the measured Daily are bounded valuation-count reporting,
PDF-parser readiness/dependency and exact source-transition checks. Analytical
counts iterate existing records; they do not duplicate the IID. The conservative
tree ceiling also covers any additional parser memory rather than relying on
unmeasured equivalence. The retained full source pins remain exact.

The receipt appends one two-source successor, retaining every older member byte
and old source archives. Historical source verification peels only the exact
reviewed successor and rejects changed live/archive bytes. It changes neither
frozen selections nor E4 digest `788006c176614dfd2f927ce35125ba65299a380ff6cfdf289dacc9c0c719c719`.

Qualification is finite: missing/mismatched pins, missing recovery receipt, or
IID **one byte above 2,468,596,284** uses legacy admission. Future workload growth
needs its own qualification; this job starts no successor milestone.

## Evidence and validation

Retained November-30 run `917c7f63d0b74d1bb73817ce896164fc`, result PASS:

- Result SHA-256 `e7746a76cf16e112969ad8a1e62660f465a2a52d0f6a21d43edc06659e36c875`.
- Progress SHA-256 `c826bd72425b0cb39caa7677b14db8db91fa6782026151d5aaeead898b25e59f`.
- Log SHA-256 `2c17a82e2adca44c88c87c98e6ea26e6003b9abf5d5f869842629efb6a3c629a`.

Local diagnostic artifacts live outside Production evidence in the operator's
`recovery-reports/daily-20261201-resource-recovery` directory. Final focused
tests, exact-head CI, post-merge CI, before/after Production heads and preserved
freeze inventory are recorded there. Host observations made with Codex open
are not launch permits. Owner closes unnecessary apps, then the canonical
launcher must freshly observe at least 9.25 GiB physical and 10.25 GiB commit,
plus READY storage/writer/provenance gates. The incident's original 9.456-GiB
baseline has about 211 MiB above that physical threshold.

Read-only M1 proof: PASS, all 1,683 records; IID raw SHA-256
`3eb31d86800076a8ad8916aefcbbac361fd1f9ac53ff23ee7bfe8484568ca336`
unchanged. The 224.86-second guarded verifier peaked at 3,887,923,200 process /
3,888,775,168 aggregate private bytes, with no limit event; immediate child and
tree reaping confirmed. This is a supplemental verifier measurement, not a new
enrichment/Producer/observer peak. Initial local tests exposed a pre-existing
D4a assertion that stopped at the older D3 digest; its proof now follows the
already-retained PE/TTM successor and the unchanged later digest links.

Focused final validation: **231 passed, 1 platform skip**, 97.34 seconds. Covers
preflight threshold boundaries, changed/missing/forged qualification, IID cap +1
byte, independent host gates, strict guard failures/reaping, streaming memory
regressions and historical source-transition parity/tampering. The original
failed host observation replays as READY with the required runtime guard under
the conservative profile; this is explicitly not a fresh host launch permit.
