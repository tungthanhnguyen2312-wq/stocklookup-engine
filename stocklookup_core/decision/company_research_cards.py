"""Pure private retrospective cards. No snapshot readers or runtime access."""
from collections import defaultdict
from decimal import Decimal as D
from itertools import product
from statistics import median
import re

from stocklookup_core.valuation import common_shareholder_book_comparison as book
from stocklookup_core.valuation import financial_institution_valuation as fiv
from stocklookup_core.valuation import long_term_earnings_productivity as ltp

from .company_research_sector_metrics import (
    FINANCIAL, REAL_ESTATE, SECTOR, cell, combine, financial, ratio, real_estate,
)


def _engines():
    # P2 imports the Excel reader transitively. Only its pure math and P5 are needed.
    from importlib.util import find_spec, module_from_spec
    from unittest.mock import patch
    from types import ModuleType
    import sys

    if find_spec("openpyxl") is not None:
        from . import vowner_fy_cash_quality, fy_opportunity_discovery
        return vowner_fy_cash_quality, fy_opportunity_discovery

    def isolated(name):
        spec = find_spec(__package__ + "." + name)
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    reader = __package__ + ".vowner_fundamental_trends"
    with patch.dict(sys.modules, {reader: ModuleType(reader)}):
        quality = isolated("vowner_fy_cash_quality")
        sys.modules[quality.__name__] = quality
        return quality, isolated("fy_opportunity_discovery")


p2, p5 = _engines()
TIER = "PRIVATE_RETROSPECTIVE_RESEARCH"
OWNER = "owner_pat_before_reserve_appropriation"
DIRECT = "UNAVAILABLE_DIRECT_METHOD"
SUBTOTAL = "Lợi nhuận từ hoạt động kinh doanh trước thay đổi vốn lưu động"
EPS_EVIDENCE = {2016: (159, 1590, "a85219e822d3", 66), 2024: (80, 800, "d83a4fd2f345", 12)}
CASH_LABELS = {31130: "các khoản phải thu", 31140: "hàng tồn kho",
               31150: "các khoản phải trả", 31160: "chi phí trả trước",
               431400: "chứng khoán kinh doanh", 31170: "lãi vay đã trả", 31180: "thuế thu nhập"}
CASH = dict(cfo=32000, cfo_before_wc=31120, reported_capex=32100, ms36=33600,
            trading_securities_change=431400, receivables_change=31130, inventory_change=31140,
            payables_change=31150, prepayments_change=31160, interest_paid=31170, cit_paid=31180,
            depreciation=22230, issuance=33100)
INCOME = dict(sales=21001, total_pat=23003, parent_pat=23000, minority=23500)
BAL = dict(total_equity=14000, nci=14240)
INDIRECT = ("receivables_change", "inventory_change", "payables_change", "prepayments_change")


def schema(form):
    flows, balances = INCOME.copy(), BAL.copy()
    if form == "NON_FINANCE":
        flows.update(CASH, gross_profit=23100, cogs=22100, selling=22110, admin=22200,
                     interest=22510, pbt=23800, tax=22070)
        balances.update(short=13110, long=13340, assets=12700, cash=11100, investments=11200,
                        associates=12520, convertible=13343, cip=12460, fixed=12200, inventory=11400,
                        wip=12450, htm=412320, advances_st=13130, advances_lt=13311,
                        unearned_st=13199, unearned_lt=13197)
    else:
        if form in ("BANK", "FINANCE_CO"):
            flows["sales"] = 421701
        extra, closing = SECTOR[form]
        flows.update({str(i): i for i in sorted(extra)})
        balances.update({str(i): i for i in sorted(closing)})
    return flows, balances


def periods(y, end):
    return [f'{y - int(q > end)}-Q{q}' for q in [*range(end+1, 5), *range(1, end+1)]]


def roll(data, keys, flows, balances, cumulative=()):
    if len(set(keys)) != 4 or any(k not in data for k in keys):
        return {}, []
    last = data[keys[-1]]
    row = {k: last.get(k) for k in balances}
    notes = []
    for k in flows:
        values = [data[q].get(k) for q in keys]
        if k == 'eps':
            row[k] = None
        elif k in cumulative:
            row[k] = values[-1]
            notes.append(k + ' YTD_CUMULATIVE_Q4 · chỉ lấy Q4')
        else:
            row[k] = None if None in values else sum(values)
    return row, notes


def zero_check(rows, replacements=()):
    suspects = defaultdict(set)
    for y, row in rows.items():
        for k, v in row.items():
            if (v == 0 and k != 'eps' and (y, k) not in replacements
                    and all(rows.get(i, {}).get(k) for i in (y-1, y+1))):
                suspects[y].add(k)
    for y, fields in suspects.items():
        for k in fields:
            rows[y][k] = None
    return suspects



def cash_basis(d, target):
    lines = {r[0]:r for r in d['lines']['rows']}
    for code, label in CASH_LABELS.items():
        if code in lines and label not in ' '.join(lines[code][1].lower().split()):
            raise ValueError(f"Unexpected cash label {code}")
    if 31120 in lines and ' '.join(lines[31120][1].split()) != SUBTOTAL:
        raise ValueError('Unexpected 31120 label')
    for i,period in enumerate(d['lines']['columns'][4:],4):
        row = target[int(period) if d['period']=='annual' else period]
        if 31120 not in lines or (not row.get('cfo_before_wc') and any(
                lines[c][i] for c in range(30100,30800,100) if c in lines)):
            row['cfo_before_wc'] = None
            row['_direct'] = True
        elif d['period']=='quarter' and row.get('cfo_before_wc') is not None:
            # Check the subtotal against standalone CFO within source rounding.
            bridge = (31120,31130,31140,31150,31160,431400,31170,31180,31190,31200)
            total = sum(D(str(lines[c][i] or 0)) for c in bridge if c in lines)
            if row.get('cfo') is None or abs(total-row['cfo']) > D('0.00055'):
                row['cfo_before_wc'] = None


def extract(files, form):
    flows, balances = schema(form)
    annual, quarters, labels = defaultdict(dict), defaultdict(dict), {}
    for st, d in files:
        target = annual if d['period'] == 'annual' else quarters
        codes = balances if st == 'balance' else flows
        if st == 'income' and target is annual and form == 'NON_FINANCE':
            codes = dict(codes, eps=23001)
        if st == 'cash':
            codes = CASH if form == 'NON_FINANCE' else {}
        elif st == 'income':
            codes = {k: v for k, v in codes.items() if k not in CASH}
        by_code = {v:k for k,v in codes.items()}
        for code, name, _, _, *values in d['lines']['rows']:
            if code not in by_code:
                continue
            k = by_code[code]
            if form in SECTOR and st!='cash':
                labels[str(code)] = (name,k)
            for p, v in zip(d['lines']['columns'][4:], values, strict=True):
                target[p if target is quarters else int(p)][k] = D(str(v)) if v is not None else None
        if form=='NON_FINANCE' and st=='cash':
            cash_basis(d,target)
    return annual, quarters, labels



def history(t, form, files):
    annual, q, labels = extract(files, form)
    flows, balances = schema(form)
    close = {"CTD": 2, "HSG": 3}.get(t, 4)
    rows, notes = {}, defaultdict(set)
    for y in sorted(set(annual) | {int(p[:4]) for p in q}):
        end = 4 if t == "CTD" and y <= 2022 else close
        if t == "CTD" and y == 2023:
            continue
        if close == 4 and y in annual:
            row = annual[y]
        else:
            # Only the accepted quarterly cohort has standalone evidence.
            if not 2022 <= y <= (2026 if close != 4 else 2025):
                continue
            if t not in {"CTD", "HSG", "EVF", "VCB", "SSI", "HPG", "PAN", "POW", "NVL", "HAH"}:
                continue
            keys = periods(y, end)
            cumulative = {"reported_capex"} if (t, y) == ("PAN", 2022) else set()
            row, flags = roll(q, keys, flows, balances, cumulative)
            if row:
                notes[y].update(flags)
                notes[y].add("QUARTER_ROLLUP_PROVISIONAL")
                row["_direct"] = any(q[k].get("_direct") for k in keys)
        if row.get("total_pat") is not None and row.get("sales") is not None:
            row["_close"] = end
            rows[y] = row
    return rows, notes, labels, q


RECON_FIELDS = dict(short="short", long="long", equity="total_equity", nci="nci",
                    sales="sales", income="total_pat", pat="parent_pat", eps="eps",
                    cfo="cfo", capex="reported_capex", paid="ms36")
FISCAL_FLAG = "FISCAL_YEAR_NOT_CALENDAR"
FISCAL_REASON = FISCAL_FLAG + ": Algolab annual history aggregates calendar years instead of issuer fiscal years"


def reconcile(ticker, rows, notes, decisions):
    counts = dict(replaced=0, noted=0, calendar=0)
    replacements, provenance = [], defaultdict(dict)
    calendar = any(d["verification_status"] == "VERIFIED" and
                   d["source_at_fault"] == "ALGOLAB_CALENDAR_ANNUAL" for d in decisions)
    for d in sorted(decisions, key=lambda d: (int(d["year"]), d["field"])):
        y, field = int(d["year"]), d["field"]
        key = RECON_FIELDS[field]
        fault, category = d["source_at_fault"], d["category"]
        verified = d["verification_status"] == "VERIFIED"
        if verified and fault == "ALGOLAB_CALENDAR_ANNUAL":
            counts["calendar"] += 1
            continue
        replace = (verified and fault in {"ALGOLAB", "ALGOLAB_UNAUDITED"}
                   and category not in {"VERIFIED_RESTATEMENT", "RECLASSIFICATION", "UNRESOLVED"}
                   and not category.startswith("VINTAGE_DIFF"))
        rollup = "QUARTER_ROLLUP_PROVISIONAL" in notes[y]
        if y not in rows or (replace and (calendar or rollup)):
            raise ValueError(f"No comparable annual input for {ticker} {y} {field}")
        unit = 1 if field == "eps" else BILLION
        old = D(d["algolab"]) / unit
        if not old.is_finite() or (not rollup and rows[y].get(key) != old):
            raise ValueError(f"Stale reconciliation for {ticker} {y} {field}")
        info = dict(category=category, original=old, source_at_fault=fault,
                    verification_status=d["verification_status"], evidence=d.get("evidence"))
        provenance[y][key] = info
        if replace:
            new = D(d["ref"]) / unit
            if not new.is_finite() or d["source"] != "V_OWNER_AUDITED_FY":
                raise ValueError(f"Invalid audited reference for {ticker} {y} {field}")
            rows[y][key] = new
            info["source"] = "RECONCILED_VOWNER_AUDITED"
            replacements.append(dict(field=field, fy=y, old=old, new=new, category=category))
            counts["replaced"] += 1
        else:
            notes[y].add(f"{key} · {category}")
            counts["noted"] += 1
    return dict(counts=counts, replaced_cells=replacements,
                fiscal_year_flag=FISCAL_FLAG if calendar else None), provenance


def qualify(t, form, rows, notes, q, replacements):
    suspects = zero_check(rows, replacements)
    for y, fields in suspects.items():
        notes[y].add("SUSPECT_ZERO · " + ", ".join(sorted(fields)))
    for y, row in rows.items():
        if t == "KDH" and y in EPS_EVIDENCE and row.get("eps") is not None:
            expected, audited, digest, page = EPS_EVIDENCE[y]
            if row["eps"] != expected:
                raise ValueError("Review stale EPS evidence override")
            row["eps"] = None
            row["_eps_status"] = "WITHHELD_SOURCE_CONTRADICTED"
            notes[y].add(f"EPS {expected} withheld. Audit reference only {audited} PDF {digest} p.{page}")
        if (t == "ACV" and y in (2024, 2025)) or (t, y) == ("DHG", 2024):
            for key in (("parent_pat", "total_pat") if t == "DHG" else ("parent_pat",)):
                if (y, key) not in replacements:
                    row[key] = None
                    notes[y].add("MAPPING_ERROR")
        if row.get("_direct"):
            for k in (*INDIRECT, "cfo_before_wc", "interest_paid", "cit_paid", "trading_securities_change"):
                row[k] = None
            notes[y].add(DIRECT)
        scale = 4 if "QUARTER_ROLLUP_PROVISIONAL" in notes[y] else 1
        if row.get('eps') == 0 and (y, "eps") not in replacements:
            row['eps'] = None
            notes[y].add('EPS 0 · thiếu')
        a,b,c = (row.get(k) for k in ('parent_pat','minority','total_pat'))
        tol = D('0.00015') * scale
        if form == 'SECURITIES':
            reserve = row.get('700074')
            if reserve is None and None not in (a,b,c) and abs(a+b-c)<=tol:
                notes[y].add('Đối soát trực tiếp 23000 + 23500 = 23003, không dùng 700074')
            elif reserve is None or None in (a,b,c) or abs(a+b+reserve-c)>D('0.0002')*scale:
                row['parent_pat'] = None
                notes[y].add('ẩn LNST mẹ · thiếu hoặc lệch 23000 + 23500 + 700074 so với 23003')
            elif reserve:
                sources = ', '.join(k for k in periods(y,4) if q.get(k,{}).get('700074'))
                notes[y].add(f'23000 + 23500 + trích quỹ 700074 ({sources}, {reserve} tỷ) = 23003 trong sai số làm tròn')
            if reserve is not None:
                row[OWNER] = combine(lambda x,y:x+y,row['parent_pat'],reserve)
        elif a is not None and (None in (b,c) or abs(a+b-c)>tol):
            if (y, "parent_pat") in replacements:
                notes[y].add("Audited parent PAT retained · Algolab minority does not reconcile")
            else:
                row['parent_pat'] = None
                notes[y].add('ẩn LNST mẹ · không đối soát được NCI')
        for k in ('reported_capex','ms36'):
            if (row.get(k) or 0)>0:
                row[k] = None
                notes[y].add('UNEXPECTED_OUTFLOW_SIGN · '+k)
    if rows and q:
        _, balances = schema(form)
        # Closing balances alone can anchor averages, never create an extra full FY.
        opening = q.get(f"{min(rows)-1}-Q{rows[min(rows)].get('_close', 4)}", {})
        rows[min(rows)]['_opening' if form in SECTOR else '_capital_opening'] = {k:opening.get(k) for k in balances}

    return suspects


def measure(t, rows, notes):
    history = {}
    for y,row in rows.items():
        m = {k:p2._cell(row.get(k), [f'{t}.{y}.{k}']) for k in p2.LINES}
        a,b,c,e = (row.get(k) for k in ('parent_pat','total_pat','nci','total_equity'))
        if None not in (a,b,c,e) and a==b and e>0 and 20*abs(c)>=e:
            notes[y].add('SUSPECT_PARENT_PAT')
            m['parent_pat'] = p2._cell(reason='SUSPECT_PARENT_PAT')
            row['parent_pat'] = None
            if OWNER in row:
                row[OWNER] = None
        prior = history.get(y-1,{}).get('metrics',{})
        if '_opening' in row:
            opening = row['_opening']
            prior = {k:p2._cell(opening.get(k), [f'{t}.{y-1}.Q4.{k}']) for k in p2.LINES}
            p2._measure(prior,{})
        flags = p2._measure(m, prior)
        if OWNER in row:
            adjusted = dict(m, parent_pat=p2._cell(row[OWNER], [f'{t}.{y}.23000',f'{t}.{y}.700074']))
            p2._measure(adjusted, prior)
            m['average_parent_roe'] = adjusted['average_parent_roe']
        diagnostics = p2._diagnostics(m, flags, 'tỷ VND')
        notes[y].update(diagnostics)
        history[y] = dict(year=y, unit='tỷ VND', status='AVAILABLE', metrics=m,
                          flags=flags, diagnostics=diagnostics, q4_conflicts=[])
        row.update({k:v['value'] for k,v in {**m,**flags}.items()})
    return dict(ticker=t, years=list(history.values()), entity_class='corporate', status='AVAILABLE')




def cagr(rows, key, a, b):
    x, z = (rows.get(i, {}).get(key) for i in (a, b))
    if a >= b or None in (x, z):
        return cell(None, "INVALID_BASE_MISSING_PERIOD_OR_CELL")
    if min(x, z) <= 0:
        return cell(None, "INVALID_BASE_NON_POSITIVE", "NON_COMPARABLE")
    years = D(b-a) + D(rows[b].get("_close", 4)-rows[a].get("_close", 4))/4
    return cell((D(z)/x)**(1/years)-1)


def sensitivity(rows):
    latest = max(rows)
    result = {}
    for start in rows:
        if start == latest:
            continue
        pat = rows[start].get("parent_pat")
        known = sorted(y for y, r in rows.items() if r.get("parent_pat") is not None)
        prev = [y for y in known if y < start]
        nxt = [y for y in known if y > start]
        result[start] = {k: cagr(rows, k, start, latest) for k in ("sales", "parent_pat", "total_pat")}
        if pat is None or not nxt:
            flags = []
        elif not prev:
            flags = ["BASE_TROUGH_UNDETERMINED"]
        elif pat < rows[prev[-1]]["parent_pat"] and pat < rows[nxt[0]]["parent_pat"]:
            flags = ["DEPRESSED_BASE"]
        else:
            flags = []
        result[start]["flags"] = flags
    return result


def delta(a, b):
    return combine(lambda x, y: x-y, a, b)


def average(a, b):
    return combine(lambda x, y: (D(x)+y)/2, a, b)


def capital(r):
    return combine(lambda e, d, b, c, i, a: e+d+b-c-i-a, r.get("total_equity"), r.get("total_debt"),
                   r.get("convertible"), r.get("cash"), r.get("investments"), r.get("associates"))


def incremental(profits, capitals, y, k):
    start = capitals.get(y-k-1)
    change = delta(capitals.get(y-1), start)
    if change is None:
        return cell()
    if start <= 0 or change <= 0 or change < D(".05")*start:
        return cell(None, "UNQUALIFIED", "NON_COMPARABLE")
    return ratio(delta(profits.get(y), profits.get(y-k)), change, "LAGGED_IC_STATUTORY_CIT_20_PERCENT")


def cycle(rows, metrics, y, progress):
    """Maintain commissioning evidence only across consecutive complete observations."""
    r, prev = rows[y], rows.get(y-1, {})
    changes = [delta(r.get(k), prev.get(k)) for k in ("cip", "fixed", "sales", "cfo", "total_debt")]
    for k in ("capex_to_da", "asset_turnover"):
        changes.append(delta(metrics[y][k]["value"], metrics.get(y-1, {}).get(k, {}).get("value")))
    if None in changes:
        return "UNKNOWN", None
    cip, fixed, sales, cfo, debt, intensity, turnover = changes
    if cip > 0 and intensity > 0:
        return "INVESTING", None
    if cip < 0 and fixed > 0 and intensity < 0 and progress is None:
        return "AWAITING_RAMP_UP", 0
    if sales < 0 and cfo < 0 and turnover < 0 and debt > 0:
        return "DETERIORATION_RISK", None
    if progress is not None and cip <= 0:
        improving = min(sales, cfo, turnover) > 0 and debt <= 0
        progress = progress+1 if improving else 0
        return ("RECOVERY_CONFIRMED" if progress >= 2 else "AWAITING_RAMP_UP"), progress
    return "MIXED_EVIDENCE", None


def industrial(rows):
    metrics, profits, capitals = {}, {}, {}
    progress = None
    opening = rows[min(rows)].get("_capital_opening", {})
    if opening:
        # Opening balances anchor new capital ratios only, preserving P2's FY series.
        m = {k: p2._cell(opening.get(k)) for k in p2.LINES}
        p2._measure(m, {})
        capitals[min(rows)-1] = capital(dict(opening, total_debt=m["total_debt"]["value"]))
    for y, r in rows.items():
        prev = rows.get(y-1, opening if y == min(rows) else {})
        assets = average(r.get("assets"), prev.get("assets"))
        ebit = combine(lambda gp, s, a: gp-s-a, r.get("gross_profit"), r.get("selling"), r.get("admin"))
        profits[y] = combine(lambda x: x*D(".8"), ebit)
        capitals[y] = capital(r)
        margin = ratio(r.get("gross_profit"), r.get("sales"))
        turnover = ratio(r.get("sales"), assets)
        metrics[y] = values = {
            "pure_wc_cash_impact": cell(combine(lambda *xs: sum(xs), *(r.get(k) for k in INDIRECT))),
            "reconciliation_cfo_minus_l08": cell(delta(r.get("cfo"), r.get("cfo_before_wc"))),
            "cash_flow_accruals": ratio(delta(r.get("total_pat"), r.get("cfo")), assets),
            "gross_profitability": ratio(r.get("gross_profit"), assets),
            "gross_margin": margin, "asset_turnover": turnover,
            "operating_ebit": cell(ebit, "GP_LESS_SELLING_ADMIN", "PROXY") if ebit is not None else cell(),
            "ebit_to_interest": ratio(ebit, r.get("interest"), "OPERATING_EBIT_PROXY"),
            "capital": cell(capitals[y], "ALL_CASH_EXCLUDED", "PROXY") if capitals[y] is not None else cell(),
            "nopat": cell(profits[y], "STATUTORY_CIT_20_PERCENT", "PROXY") if profits[y] is not None else cell(),
            "roic": ratio(profits[y], average(capitals.get(y-1), capitals[y]), "ALL_CASH_EXCLUDED_CIT_20_PERCENT"),
            "capex_to_da": ratio(combine(abs, r.get("reported_capex")), r.get("depreciation"), "FIXED_ASSET_DA"),
        }
        for k in ("trading_securities_change", "interest_paid", "cit_paid"):
            values[k] = cell(r.get(k))
        for k in ("gross_margin", "asset_turnover"):
            values["delta_"+k] = cell(delta(values[k]["value"], metrics.get(y-1, {}).get(k, {}).get("value")))
        for k in (3, 5):
            values[f"incremental_roic_{k}y"] = incremental(profits, capitals, y, k)
        state, progress = cycle(rows, metrics, y, progress)
        values["investment_cycle"] = cell(state, "HEURISTIC_UNVALIDATED", "PROXY")
    return metrics


def aggregate(rows):
    result = {}
    first = min(rows)
    opening = rows[first].get("_capital_opening", {})
    for name, keys, fn in (
        ("cfo_to_pat", ("cfo", "total_pat"), lambda r: r["cfo"]),
        ("after_capex_to_pat", (p2.AFTER, "total_pat"), lambda r: r[p2.AFTER]),
        ("before_wc_to_pat", ("cfo_before_wc", "total_pat"), lambda r: r["cfo_before_wc"]),
        ("cash_flow_accruals", ("cfo", "total_pat", "assets"), lambda r: r["total_pat"]-r["cfo"]),
        ("issuance_dependence", ("issuance", "total_equity"), lambda r: r["issuance"]),
    ):
        base = keys[-1]
        years = [y for y, r in rows.items() if all(r.get(k) is not None for k in keys)]
        if base != "total_pat":
            years = [y for y in years if rows.get(y-1, opening if y == first else {}).get(base) is not None]
        numerator = sum(fn(rows[y]) for y in years)
        if base == "total_pat":
            denominator = sum(rows[y][base] for y in years)
        else:
            denominator = sum(average(rows[y][base], rows.get(y-1, opening)[base]) for y in years)
            if base == "total_equity" and years:
                denominator /= len(years)
        result[name] = dict(ratio(numerator, denominator) if years else cell(), years=years)
    return result


AUDIT_CLASSES = {
    "Chấp nhận toàn phần": "UNMODIFIED",
    "Chấp nhận toàn phần - Có đoạn ghi thêm ý kiến": "UNMODIFIED_WITH_EMPHASIS",
    "Chấp nhận từng phần - Ngoại trừ": "QUALIFIED_EXCEPT_FOR",
    "Có kiểm toán nhưng thiếu ý kiến kiểm toán": "AUDITED_OPINION_MISSING",
}


def opinion_class(status, opinion):
    if opinion is None:
        if status == "Chưa kiểm toán":
            return "NOT_AUDITED"
        if status in ("Kiểm toán", "Soát xét"):
            return "AUDITED_OPINION_MISSING"
    return AUDIT_CLASSES.get(opinion, "UNKNOWN")


def audit_block(ticker, observations=()):
    """Keep distinct vendor tuples together so conflicting disclosures remain attributable."""
    groups = defaultdict(lambda: defaultdict(set))
    for row in observations:
        label = row["period_label"]
        if row["ticker"] != ticker or not re.fullmatch(r"(Năm|6 tháng)/[0-9]{4}", label):
            continue
        key = (row["audit_status"], row["audit_opinion"], row["auditor"], row["vendor_audit_sign_date"])
        groups[label][key].add(row["source_sha256"])

    entries = []
    for label in sorted(groups, key=lambda s: (s[-4:], s), reverse=True):
        variants = []
        for key, hashes in sorted(groups[label].items(), key=lambda item: repr(item[0])):
            status, opinion, auditor, signed = key
            variants.append(dict(audit_status=status, audit_opinion=opinion, auditor=auditor,
                                 vendor_audit_sign_date=signed, source_sha256=sorted(hashes),
                                 opinion_class=opinion_class(status, opinion)))
        opinions = {(v["audit_opinion"], v["opinion_class"]) for v in variants}
        classification = variants[0]["opinion_class"] if len(opinions) == 1 else "CONFLICT"
        entries.append(dict(period_label=label, opinion_class=classification, observations=variants))

    annual = [e["opinion_class"] for e in entries if e["period_label"].startswith("Năm/")]
    review = [e["opinion_class"] for e in entries if e["period_label"].startswith("6 tháng/")]
    flags = []
    if annual and annual[0] == "QUALIFIED_EXCEPT_FOR":
        flags.append("LATEST_ANNUAL_QUALIFIED")
    if review and review[0] == "QUALIFIED_EXCEPT_FOR":
        flags.append("LATEST_REVIEW_QUALIFIED")
    if "UNMODIFIED_WITH_EMPHASIS" in annual[:2] + review[:1]:
        flags.append("EMPHASIS_OF_MATTER_RECENT")
    if not entries:
        flags.append("NO_VOWNER_COVERAGE")
    return dict(audit_evidence=dict(source_tier="VOWNER_PRIVATE_VENDOR_METADATA", entries=entries,
                                    latest_annual_opinion_class=annual[0] if annual else None),
                audit_flags=flags)


def build_card(ticker, form, annual, *, quarters=None, notes=None, labels=None,
               index_row=None, assumptions=None, session=None, audit_rows=(), reconciliation=None,
               audit_adjustments=None):
    """Accept normalized, complete FY rows keyed by integer year. Never mutate caller data."""
    if form not in FINANCIAL | {"NON_FINANCE"}:
        raise ValueError(form)
    rows = {y: {k: D(str(v)) if type(v) in (int, float) and not k.startswith("_") else v
                for k, v in r.items()} for y, r in sorted(annual.items())
            if r.get("_months", 12) == 12 and r.get("sales") is not None and r.get("total_pat") is not None
            and (ticker, y) != ("CTD", 2023)}
    if not rows:
        raise ValueError(f"{ticker}: no full FY")
    notes = defaultdict(set, {y: set(v) for y, v in (notes or {}).items()})
    overlay, provenance = reconcile(ticker, rows, notes, reconciliation or ())
    replacements = {(v["fy"], RECON_FIELDS[v["field"]]) for v in overlay["replaced_cells"]}
    suspects = qualify(ticker, form, rows, notes, quarters or {}, replacements)
    engine = measure(ticker, rows, notes)
    finance = form in FINANCIAL
    re = not finance and ticker in REAL_ESTATE
    na = cell(None, "FINANCIAL_TEMPLATE", "NOT_APPLICABLE")
    if finance:
        # Obtain the common field set without applying industrial formulas to financial data.
        blank = {0: {}}
        fields = industrial(blank)[0].keys()
        metrics = {y: dict.fromkeys(fields, na) for y in rows}
        summary = dict.fromkeys(aggregate(blank), na)
    else:
        metrics = industrial(rows)
        summary = aggregate(rows)
    roes = [r["average_parent_roe"] for r in rows.values() if r["average_parent_roe"] is not None]
    summary["median_parent_roe"] = cell(median(roes) if roes else None)
    latest = max(rows)
    for field in ("sales", "parent_pat", "total_pat"):
        prior = [y for y in rows if y < latest and rows[y].get(field) is not None]
        starts = {"3y": latest-3, "5y": latest-5, "longest": min(rows)}
        for name, pick in (("peak", max), ("trough", min)):
            starts[name] = pick(prior, key=lambda y: rows[y][field]) if prior else latest
        for name, start in starts.items():
            summary[f"{field}_cagr_{name}"] = dict(cagr(rows, field, start, latest), start=start)
    years = {}
    for item in engine["years"]:
        y = item["year"]
        r = rows[y]
        prev = rows.get(y-1, r.get("_opening", {}))
        sector = financial(form, r, prev) if finance else real_estate(rows, y) if re else {}
        core = {}
        for key, value in {**item["metrics"], **item["flags"]}.items():
            reason = value["reason"]
            core[key] = cell(value["value"], reason, "NON_COMPARABLE" if reason == "INELIGIBLE_BASE" else None)
            if finance and key not in {"total_equity", "nci", "parent_equity", "parent_pat",
                                       "total_pat", "average_parent_roe"}:
                core[key] = na
        for key in ("sales", "eps", "cfo_before_wc", OWNER):
            if key == OWNER and form != "SECURITIES":
                continue
            if key == OWNER:
                core[key] = cell(r.get(key, r.get("parent_pat")))
            elif finance and key != "sales":
                core[key] = na
            else:
                core[key] = cell(r.get(key), r.get("_eps_status") if key == "eps" else None)
        if "700074" in r:
            core["700074"] = cell(r["700074"])
        for key in suspects.get(y, ()):
            if key in core:
                core[key] = cell(None, "SUSPECT_ZERO")
        for key, info in provenance.get(y, {}).items():
            core[key] = dict(core[key], provenance=info)
        discovery = {} if finance else {lens: p5._evaluate(engine, [y-1, y], lens) for lens in p5.RULES}
        years[y] = dict(core=core, metrics=metrics[y], sector=sector, discovery=discovery,
                        inputs={k: v for k, v in r.items() if k not in item["flags"]},
                        notes=sorted(notes[y]), suspect=sorted(suspects.get(y, ())))
    card = dict(schema="company_research_cards/v1", ticker=ticker, template=form, source_tier=TIER,
                vintage="LATEST_RESTATED_NOT_PIT", parent_basis="PROVISIONAL", unit="VND billion, EPS VND",
                sector_assignment="SCREENER_MASTER_PROJECTION_SNAPSHOT" if re else form,
                cash_context="RE_CYCLE_CONTEXT" if re else "NOT_APPLICABLE" if finance else "INDUSTRIAL",
                labels=labels or {}, years=years, summary=summary, start_years=sensitivity(rows))
    card.update(audit_block(ticker, audit_rows))
    card["valuation"] = valuation_lens(card, index_row, assumptions, session)
    if reconciliation is not None:
        card["reconciliation"] = overlay
        if overlay["fiscal_year_flag"]:
            withhold_history(card)
    if audit_adjustments is not None:
        card["audit_adjustment_evidence"] = audit_adjustments
    return card


def from_statements(ticker, files, *, index_row=None, assumptions=None, session=None, audit_rows=(),
                    reconciliation=None, audit_adjustments=None):
    form, = {d["form"] for _, d in files}
    rows, notes, labels, q = history(ticker, form, files)
    return build_card(ticker, form, rows, quarters=q, notes=notes, labels=labels,
                      index_row=index_row, assumptions=assumptions, session=session, audit_rows=audit_rows,
                      reconciliation=reconciliation, audit_adjustments=audit_adjustments)


# Frozen sectors in the accepted retrospective profile. Template governs financials.
PEER_SECTORS = {
    "Industrial goods and services": "ACV GEX GMD HAH",
    "Food and beverage": "ANV FMC KDC MSN PAN",
    "Real estate": " ".join(sorted(REAL_ESTATE)),
    "Construction and materials": "BMP CTD CTR FCN HHV HT1",
    "Oil and gas": "BSR", "Utilities": "CHP GAS POW",
    "Chemicals": "CSV DCM DGC DPM DPR GVR", "Healthcare": "DBD DHG IMP",
    "Retail": "DGW FRT MWG", "Automobiles and parts": "DRC",
    "Technology": "FPT", "Basic resources": "HPG HSG NKG",
    "Personal and household goods": "MSH",
}
CYCLICAL = {"Industrial goods and services", "Construction and materials", "Oil and gas",
            "Chemicals", "Automobiles and parts", "Basic resources"}
BILLION = D(10)**9


def result(value=None, reason=None, *, kind="HISTORICAL_DERIVED", status="VALID", **context):
    if value is None:
        kind = "NOT_APPLICABLE" if status == "NOT_APPLICABLE" else "UNQUALIFIED"
        if status in ("VALID", "PROXY"):
            status = kind
    return {**cell(value, reason, status), "class": kind, **context}


def number(x):
    if isinstance(x, (D, float, int)) and not isinstance(x, bool):
        value = D(str(x))
        if value.is_finite():
            return value


def positive(x):
    value = number(x)
    return value if value is not None and value > 0 else None


def _books(row, latest, fy):
    metrics = row.get("metrics", {})
    pb = metrics.get("pb", {})
    period = pb.get("reporting_period")
    basis = pb.get("calculation_basis")
    multiple = positive(pb.get("value")) if (
        pb.get("status") == "RESEARCH_USABLE" and period and not row.get("review_hold")
        and basis in {"current_market_cap / reported_equity",
                      "research_usable_market_cap / VCI_total_owners_equity"}) else None
    comparison = book.compare(proxy_pb=float(multiple) if multiple else None,
                              proxy_equity_definition=basis, proxy_book_period=period)
    shares = positive(row.get("current_share_count"))
    bv = metrics.get("bvps", {})
    equity = positive(pb.get("reported_equity_vnd"))
    if (pb.get("reported_equity_vnd") is None and shares and positive(bv.get("value"))
            and bv.get("status") == "RESEARCH_USABLE" and bv.get("reporting_period") == period
            and bv.get("share_basis_date") and bv["share_basis_date"] == pb.get("share_basis_date")
            and pb.get("provider") and bv.get("provider") == pb.get("provider")
            and bv.get("calculation_basis") == "reported_equity / current_share_count_NOT_COMMON_EQUITY_ADJUSTED"
            and basis == "current_market_cap / reported_equity"):
        equity = shares * positive(bv["value"])
    cap = multiple * equity / BILLION if multiple and equity else None
    parent = positive(latest["parent_equity"])
    total = positive(latest["total_equity"])
    fraction = latest["nci"] / total if total and latest["nci"] is not None else None
    method = "INDEX_PB_TIMES_REPORTED_EQUITY"
    if not cap and multiple and total and parent and fraction is not None and fraction < 1:
        # HL 2026-12-13: index exposes the consolidated multiple but no equity amount.
        # Scale by the FY equity mix: parent P/B = P/B / (1 - NCI share); cap ~ P/B x FY total equity.
        # Both assume the FY-end NCI share and equity level hold at the index period (labelled).
        cap = multiple * total
        method = f"INDEX_PB_TIMES_FY{fy}_TOTAL_EQUITY_PERIOD_MISMATCH"
    failure = ("MISSING_INDEX_ROW" if not row else "INDEX_PB_UNQUALIFIED" if not multiple
               else "INDEX_EQUITY_MISSING_OR_NONPOSITIVE" if not cap else None)
    reason = failure or ("FY_EQUITY_OR_NCI_UNQUALIFIED" if not parent or fraction is None
                         else "PROVISIONAL_PARENT_EQUITY")
    if cap and parent and fraction is not None and period != f"FY{fy}":
        reason += " PROXY_AND_PARENT_PERIODS_DIFFER"
    return dict(
        consolidated_pb=result(multiple, failure if not multiple else comparison["proxy_pb"]["scope"],
                               kind="OBSERVED", period=period, basis=basis, tier=pb.get("tier"),
                               provider=pb.get("provider"), source_status=pb.get("status"),
                               share_basis_date=pb.get("share_basis_date"), warnings=pb.get("warnings", [])),
        parent_pb=result(cap / parent if cap and parent and fraction is not None else None,
                         reason, status="PROXY", index_period=period, parent_fy=fy,
                         label=comparison["label"], cheapness_claim=comparison["cheapness_claim"]),
        nci_equity_share=result(fraction, fy=fy),
        implied_market_cap=result(cap, failure or method, status="PROXY"),
    )


def _position(values, latest):
    sample = [v for v in values if v is not None]
    n = len(sample)
    if n < 5 or latest is None:
        return result(None, "NEED_LATEST_AND_FIVE_OBSERVATIONS", status="INSUFFICIENT_HISTORY", n=n)
    rank = 1 + sum(v > latest for v in sample)
    return result(rank, "REPORTED_EARNINGS_HIGH_IN_OWN_HISTORY" if rank <= 2 else "OUTSIDE_TOP_TWO",
                  n=n, latest=latest)


def _mean(values):
    return sum(values) / len(values) if values and None not in values else None


def _annual_inputs(year):
    core, inputs = year["core"], year["inputs"]
    values = {key: number(core[key]["value"]) for key in (
        "average_parent_roe", "parent_pat", "parent_equity", "nci", "total_equity", "sales", "eps")}
    if OWNER in core:
        values["parent_pat"] = number(core[OWNER]["value"])
    ebit = number(year["metrics"]["operating_ebit"]["value"])
    sales = positive(values["sales"])
    values["operating_margin"] = ebit / sales if sales and ebit is not None else None
    for key, numerator, denominator in (("interest_sales", "interest", "sales"),
                                        ("tax_pbt", "tax", "pbt"), ("nci_pat", "minority", "total_pat")):
        base, amount = number(inputs.get(denominator)), number(inputs.get(numerator))
        values[key] = amount / base if base and amount is not None else None
    return values


def _normalise(records, cap, shares, financial, full):
    latest = records[-1]
    na = result(None, "FINANCIAL_TEMPLATE", status="NOT_APPLICABLE")
    def avg(key):
        return _mean([r[key] for r in records])

    roes = [r["average_parent_roe"] for r in records]
    offset = int(full and roes[0] is None)
    roe = _mean(roes[offset:])
    eps = avg("eps")
    missing = "INCOMPLETE_OR_UNQUALIFIED_WINDOW"
    out = dict(mean_parent_roe=result(roe, missing if roe is None else None, n=len(roes)-offset),
               mean_parent_eps=na if financial else result(eps, missing if eps is None else "NOMINAL_EPS"))
    out["ni_eps"] = na if financial else result(
        eps * shares / BILLION if shares and eps is not None else None,
        missing if eps is None else "CURRENT_SHARES_UNAVAILABLE" if not shares else "CURRENT_SHARES_PROXY",
        status="PROXY")
    out["ni_roe"] = result(combine(lambda a, b: a*b, roe, positive(latest["parent_equity"])),
                           missing if roe is None else "MEAN_ROE_TIMES_POSITIVE_PARENT_EQUITY", status="PROXY")
    for key in ("operating_margin", "interest_sales", "tax_pbt", "nci_pat"):
        value = avg(key)
        out[key] = na if financial else result(value, missing if value is None else None)
    sales = positive(latest["sales"])
    ebit = combine(lambda m, s: m*s, avg("operating_margin"), sales)
    out["normalised_ebit"] = na if financial else result(ebit, "MEAN_MARGIN_TIMES_LATEST_SALES", status="PROXY")
    ni = combine(lambda e, i, t, n: (e-i*sales)*(1-t)*(1-n), ebit, avg("interest_sales"),
                 avg("tax_pbt"), avg("nci_pat"))
    out["ni_margin"] = na if financial else result(
        ni, missing if ni is None else "EBIT_LESS_INTEREST_THEN_TAX_AND_NCI", status="PROXY")
    for method in ("eps", "roe", "margin"):
        income = out["ni_"+method]
        base = positive(income["value"])
        out["pe_"+method] = na if income == na else result(
            cap/base if cap and base else None, income["reason"] if income["value"] is None
            else "NONPOSITIVE_PARENT_NI" if not base else "MARKET_CAP_UNQUALIFIED" if not cap
            else "IMPLIED_CAP_OVER_NORMALISED_PARENT_NI", status="PROXY")
    return out


def solve_growth(fcff, ev, r, n, terminal):
    """Solve in discounted growth factor space, with a data-derived upper bound."""
    cash, target, rate, g = positive(fcff), positive(ev), number(r), number(terminal)
    if not cash or not target or type(n) is not int or n < 1 or None in (rate, g) or not -1 < g < rate:
        return result(None, "INVALID_CASH_EV_OR_GRID", status="NO_ROOT")
    scale = (1+g)/(rate-g)
    def pv(q):
        # q = (1+x)/(1+r). Horner form of sum(q^t) + terminal value.
        value = 1 + scale
        for _ in range(n-1):
            value = 1 + q*value
        return cash*q*value

    low, high = D(0), D(1)
    while pv(high) < target:
        high *= 2
    for _ in range(160):
        q = (low+high)/2
        value = pv(q)
        if abs(value-target) <= target*D("1e-16"):
            return result(q*(1+rate)-1, "TWO_STAGE_FCFF", kind="CONDITIONAL_MODEL")
        if value < target:
            low = q
        else:
            high = q
    return result(None, "NO_CONVERGENCE", status="NO_ROOT")


def reverse_grid(assumptions, financial, *, ev=None, fcff=None, latest=None):
    """Only a qualified EV and same-basis annual FCFF series may be bound."""
    if financial:
        return result(None, "FINANCIAL_TEMPLATE", status="NOT_APPLICABLE")
    if assumptions is None:
        return result(None, "OWNER_ASSUMPTIONS_REQUIRED", status="NOT_CONFIGURED")
    if not isinstance(assumptions, dict) or any(
            not isinstance(assumptions.get(k), list) or not assumptions[k] for k in ("r", "N", "g_T")):
        raise ValueError("Expected nonempty Owner lists r, N and g_T")
    fcff = fcff or {}
    scenarios = []
    for rate, n, g in product(assumptions["r"], assumptions["N"], assumptions["g_T"]):
        if type(n) is not int or n < 1 or number(rate) is None or number(g) is None:
            raise ValueError("Expected numeric rates and positive integer horizons")
        growth = (solve_growth(fcff[latest], ev, rate, n, g)
                  if positive(ev) and positive(fcff.get(latest)) else result(None, "EV_OR_FCFF_UNQUALIFIED"))
        history = [(positive(v)/positive(fcff[y-n]))**(D(1)/n)-1 for y, v in fcff.items()
                   if y <= latest and positive(v) and positive(fcff.get(y-n))
                   and all(positive(fcff.get(i)) for i in range(y-n, y+1))]
        headroom = (result(None, "FEWER_THAN_FIVE_MATCHED_WINDOWS", status="INSUFFICIENT_SAMPLE")
                    if len(history) < 5 else result(
                        combine(lambda x: median(history)-x, growth["value"]),
                        "MEDIAN_MATCHED_FCFF_CAGR_LESS_IMPLIED", kind="CONDITIONAL_MODEL"))
        scenarios.append(dict(r=rate, N=n, g_T=g, growth=growth, windows=len(history), headroom=headroom))
    solved = sum(s["growth"]["value"] is not None for s in scenarios)
    if not solved:
        return result(None, "NO_SOLVED_SCENARIOS", scenarios=scenarios)
    return result(solved, "SOLVED_SCENARIOS", kind="CONDITIONAL_MODEL", scenarios=scenarios)


def valuation_lens(card, row=None, assumptions=None, session=None):
    row = row or {}
    if row.get("ticker", card["ticker"]) != card["ticker"]:
        raise ValueError("Mismatched index ticker")
    financial = card["template"] in FINANCIAL
    sector = next((s for s, tickers in PEER_SECTORS.items() if card["ticker"] in tickers.split()),
                  card["template"]) if not financial else card["template"]
    years = {y: _annual_inputs(data) for y, data in card["years"].items()}
    fy = max(years)
    books = _books(row, years[fy], fy)
    positions = {k: _position([v[k] for v in years.values()], years[fy][k])
                 for k in ("parent_pat", "operating_margin", "average_parent_roe")}
    if financial:
        positions["operating_margin"] = result(None, "FINANCIAL_TEMPLATE", status="NOT_APPLICABLE")
    windows = {}
    for name, dates in (("5y", range(fy-4, fy+1)), ("full", sorted(years))):
        records = [years.get(y, dict.fromkeys(years[fy])) for y in dates]
        measures = _normalise(records, books["implied_market_cap"]["value"],
                              positive(row.get("current_share_count")), financial, name == "full")
        counts = [positive(card["years"].get(y, {}).get("inputs", {}).get("shares")) for y in dates]
        change = counts[-1]/counts[0]-1 if counts[0] and counts[-1] else None
        measures["share_count_change"] = result(change, "DILUTION_UNASSESSED" if change is None
                                               else "SHARE_COUNT_INCREASE" if change > 0 else "NO_NET_INCREASE")
        windows[name] = dict(years=list(dates), measures=measures)
    fi_assumptions = None
    if isinstance(assumptions, dict) and "financial_institution" in assumptions:
        fi_assumptions = assumptions["financial_institution"]
        assumptions = {k: v for k, v in assumptions.items() if k != "financial_institution"} or None
    lens = dict(session=session, sector=sector, fiscal_year=fy, books=books, positions=positions,
                hierarchy="ROE_PRIMARY" if financial else "MARGIN_PRIMARY" if sector in CYCLICAL
                else "EPS_CROSS_CHECK_IF_STABLE", windows=windows,
                reverse_dcf=reverse_grid(assumptions, financial))
    lens.update(_research_extensions(card, books, fi_assumptions, session, financial))
    return lens


FI_ENTITY = {"BANK": "bank", "SECURITIES": "securities", "FINANCE_CO": "finance_company"}
FI_ALIASES = {"coe": "cost_of_equity", "g": "long_term_growth", "payout": "payout_ratio"}
FI_REQUIRED = ("cost_of_equity", "long_term_growth", "payout_ratio", "fade_years")


def _research_extensions(card, books, fi_assumptions, session, financial):
    """Long-term profile, financial-institution P/B-ROE and explicit provenance fields.

    Assumptions come only from the caller; nothing is defaulted. Panel units are billion VND.
    """
    panel, missing, proxy_sources = [], set(), set()
    consumed = ("parent_pat", "parent_equity") if financial else ("parent_pat", "parent_equity", "cfo", "reported_capex")
    for y in sorted(card["years"], key=int):
        core = card["years"][y]["core"]
        rec = dict(fy=int(y), unit="BILLION_VND", fiscal_scope="PROVIDER_PRIMARY_STATEMENT", equity_basis="PARENT",
                   evidence_id=f"{card['ticker']}:{card['source_tier']}:{card['vintage']}", use_scope="PRIVATE")
        for key in consumed:
            node = core.get(key) or {}
            value = number(node.get("value"))
            if value is None:
                missing.add(f"{key}@FY{y}")
                continue
            if node.get("status") == "PROXY":
                proxy_sources.add(f"{key}@FY{y}")
            rec["capex" if key == "reported_capex" else key] = float(abs(value) if key == "reported_capex" else value)
        sales = number((core.get("sales") or {}).get("value"))
        if sales is not None:
            rec["sales"] = float(sales)
        panel.append(rec)
    profile = ltp.long_term_profile(panel, entity_class="financial" if financial else "corporate")
    limitations = set(profile["limitations"])
    roe_status = profile["sustainable_roe"]["sustainable_roe"].get("status")
    if roe_status == "PROXY":
        proxy_sources.add("sustainable_roe")
    out = {"long_term": dict(profile, panel_fiscal_years=[r["fy"] for r in panel], panel_unit="BILLION_VND")}
    if financial:
        cap = number((books.get("implied_market_cap") or {}).get("value"))
        market = dict(unit="BILLION_VND", fiscal_scope="PROVIDER_PRIMARY_STATEMENT", equity_basis="PARENT", use_scope="PRIVATE",
                      price_date=session, evidence_id=f"{card['ticker']}:valuation_index")
        if cap is not None:
            market["market_cap"] = float(cap)
            if (books["implied_market_cap"] or {}).get("status") == "PROXY":
                proxy_sources.add("implied_market_cap")
        else:
            missing.add("market_cap")
        given = {}
        if isinstance(fi_assumptions, dict):
            given = {FI_ALIASES.get(k, k): v for k, v in fi_assumptions.items()}
        supplied = {k: v for k, v in given.items() if k in fiv.ASSUMPTION_NAMES and number(v) is not None}
        evaluation = fiv.evaluate_financial_institution(
            entity=FI_ENTITY[card["template"]], panel=panel, assumptions=supplied, market=market)
        block = dict(evaluation, configured=bool(supplied), required_assumptions=list(FI_REQUIRED))
        if not supplied:
            block["status"] = "NOT_CONFIGURED"
            block["reason"] = "CALLER_ASSUMPTIONS_REQUIRED_COE_G_PAYOUT_FADE_YEARS"
            missing.update(f"financial_institution.{k}" for k in FI_REQUIRED)
        else:
            for m in evaluation.get("methods", {}).values():
                missing.update(f"financial_institution.{k}" for k in m.get("missing") or ())
                if m.get("status") == "AVAILABLE_PROXY":
                    proxy_sources.add("financial_institution_method")
                limitations.update(m.get("limitations") or ())
        limitations.update(evaluation.get("limitations") or ())
        out["financial_institution"] = block
    years = [r["fy"] for r in panel]
    out.update(scope=dict(statement_scope="PROVIDER_PRIMARY_STATEMENT", equity_basis="PARENT",
                          statement_scope_note="CONSOLIDATED_WHERE_ISSUED_SEPARATE_ONLY_ISSUERS_CARRY_SEPARATE_NOT_VERIFIED_PER_ISSUER",
                          total_equity_role="NCI_SHARE_AND_PARENT_PB_PROXY_ONLY"),
               data_period=dict(first=min(years), last=max(years)),
               missing_inputs=sorted(missing), proxy=bool(proxy_sources),
               proxy_sources=sorted(proxy_sources), limitations=sorted(limitations))
    return out


def withhold_history(card):
    """Suppress comparisons across FY boundaries, including downstream peer inputs."""
    def block(values, keys=None):
        for k in values if keys is None else keys:
            if k in values and values[k]["status"] != "NOT_APPLICABLE":
                factory = result if "class" in values[k] else cell
                values[k] = factory(None, FISCAL_REASON, status="NON_COMPARABLE")

    lens = card["valuation"]
    block(card["summary"])
    for values in card["start_years"].values():
        values["flags"] = [FISCAL_FLAG]
        block(values, ("sales", "parent_pat", "total_pat"))
    for year in card["years"].values():
        block(year["core"], ("average_parent_roe", "PAT_UP_CFO_DOWN", "DEBT_UP_CFO_WEAK"))
        year["inputs"].pop("average_parent_roe", None)
        block(year["metrics"], ("cash_flow_accruals", "gross_profitability", "asset_turnover",
                                "delta_asset_turnover", "delta_gross_margin", "roic",
                                "incremental_roic_3y", "incremental_roic_5y", "investment_cycle"))
        block(year["sector"], ("parent_roe", "gross_loan_growth", "NII_TO_AVG_ASSETS", "inventory_years",
                               "delta_unearned_revenue", "cfo_to_pat_3y", "cfo_to_pat_5y"))
        year["discovery"] = {k: dict(status="NON_COMPARABLE", reasons=[FISCAL_REASON])
                             for k in year["discovery"]}
    block(lens["positions"])
    for window in lens["windows"].values():
        block(window["measures"])


def peer_tables(cards):
    tables = defaultdict(list)
    for card in sorted(cards, key=lambda c: c["ticker"]):
        lens = card["valuation"]
        measures = lens["windows"]["5y"]["measures"]
        tables[lens["sector"]].append(dict(ticker=card["ticker"], parent_pb=lens["books"]["parent_pb"],
                                           **{k: measures[k] for k in (
                                               "mean_parent_roe", "pe_eps", "pe_roe", "pe_margin")}))
    return dict(sorted(tables.items()))
