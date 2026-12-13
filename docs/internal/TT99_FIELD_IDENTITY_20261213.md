# DN field identity review, 13 December 2026

The supplied MOF training extract proves **no change or equivalence for these nine
line identities**. Page 34 introduces selected changes. Page 35 uses the title
“Báo cáo tình hình tài chính”. The extract contains no complete comparative
templates. Page ranges below identify the nearest material checked. No page
supports a code where the cell says UNVERIFIED.

| Form | Field | TT200/202 | TT99/43 | PDF pages checked and limits |
|---|---|---|---|---|
| B01-DN | Total equity | UNVERIFIED | UNVERIFIED | 25–26 discuss transfers of equity. 35–42 omit the total. |
| B01-DN | Equity attributable to parent owners | UNVERIFIED | UNVERIFIED | 35–42 give no parent subtotal. |
| B01-DN | Non-controlling interest | UNVERIFIED | UNVERIFIED | 35–42 give no NCI row. |
| B02-DN | Net revenue | UNVERIFIED | UNVERIFIED | 43 gives gross sales 01 and deductions 02. 44 gives 11 and 21. |
| B02-DN | Profit after tax | UNVERIFIED | UNVERIFIED | 43–44 omit PAT. The reference on 41 concerns an investment. |
| B02-DN | PAT attributable to parent | UNVERIFIED | UNVERIFIED | 43–44 omit profit attribution. |
| B02-DN | Basic EPS | UNVERIFIED | UNVERIFIED | 43–44 omit per-share measures. |
| B02-DN | Diluted EPS | UNVERIFIED | UNVERIFIED | 43–44 omit per-share measures. |
| B03-DN | Net cash from operations | UNVERIFIED | UNVERIFIED | 45 describes adjustment 05. 46 starts Part 3. |

Source is a mirror of MOF training material, with PDF page numbers from
`tt99_mof_pp25-46.txt` (SHA-256 `eee741b09cd2fa6f6ef4686de150ba85801e88e017a936d133ce96c3124f9a05`).
The local `mof-tt99-training.pdf` matches the supplied SHA-256
`f47a118807c3f90ca1ee7c7c7600a5355e7ac1207acfdf0cffa4f04413f89180`.

## Mapping boundary

The generalized observer reports the DN era separately from the printed family.
TT200 includes TT202 references and TT99 includes TT43 references. The delegated
cutoff is a fiscal start on or after 2026-01-01. A 2026 end alone cannot establish
that start. Conflicts and missing evidence suppress DN line observations.
No line override follows from this extract. Existing literal matching remains in
place, including the [valuation contract](../current_state_relative_valuation_contract.md)
distinction between parent PAT 61 and total PAT 60. Verification of any replacement
requires the relevant separate and consolidated templates for both regimes.

## Golden v0 Q3 filing diagnosis

These are filing observations from the supplied v0 records and cached OCR, not
template authority. Pages are PDF pages. Q3 and nine-month columns are distinct.
The probes used cached text without regenerating OCR or benchmark results.

| Filing | Field | Cause and evidence |
|---|---|---|
| HPG | npat_parent | p. 6 code 61 survives. A stray dash before nine-month PAT shifts the values. Q3 matches, but the observer returns PRINTED_DASH for nine months. |
| HPG | net_revenue | p. 6 values detached from corrupted label and formula 10. Q3 matches via p. 30, nine months unresolved. |
| NVL | equity_parent | Note 27 p. 73 prints a parent-only movement table. No separate face subtotal on p. 7. |
| NVL | non_controlling_interest | p. 7 row 429 loses the current value to OCR noise. Only the comparative is intact. |
| PAN | equity_parent | Note 22.1 p. 33 prints the parent-only closing balance. The face observer cannot establish that note's scope. |
| PAN | diluted_eps | p. 8 row 71 has a damaged label and corrupted comparative between Q3 and cumulative amounts. |
| POW | npat | p. 8 label and formula around 60 are mangled. The quarter header is also lost. |
| POW | total_equity | p. 6 has no usable 400 row or unit header. OCR jumps to 411. |
| POW | non_controlling_interest | p. 6 row 429 has a malformed amount ending in 763 instead of 765. |
| POW | net_revenue | p. 8 row 10 has an unreadable label and split comparative digits. |
| POW | basic_eps | p. 8 OCR merges the code into 709 and loses Q3 EPS. The remaining columns are unsafe. |
| EVF | diluted_eps | TCTD. Reviewed Note 21.4 p. 41 reads “1076 4D”, a damaged pair for nine months. The Q3-only v0 record is NOT_FOUND. |

None establishes a TT99 line change. Do not infer owner equity from the total
when NCI is printed, recover a missing column by shifting values, or extend DN
codes to another family.
