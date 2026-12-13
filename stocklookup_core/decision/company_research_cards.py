"""Pure private retrospective cards. No snapshot readers or runtime access."""
from collections import defaultdict
from decimal import Decimal as D
from statistics import median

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
        flows.update(CASH, gross_profit=23100, cogs=22100, selling=22110, admin=22200, interest=22510)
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


def zero_check(rows):
    suspects = defaultdict(set)
    for y, row in rows.items():
        for k, v in row.items():
            if v == 0 and k != 'eps' and all(rows.get(i, {}).get(k) for i in (y-1, y+1)):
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


def qualify(t, form, rows, notes, q):
    suspects = zero_check(rows)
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
            row["parent_pat"] = None
            if t == "DHG":
                row["total_pat"] = None
            notes[y].add("MAPPING_ERROR")
        if row.get("_direct"):
            for k in (*INDIRECT, "cfo_before_wc", "interest_paid", "cit_paid", "trading_securities_change"):
                row[k] = None
            notes[y].add(DIRECT)
        scale = 4 if "QUARTER_ROLLUP_PROVISIONAL" in notes[y] else 1
        if row.get('eps') == 0:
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


def build_card(ticker, form, annual, *, quarters=None, notes=None, labels=None):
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
    suspects = qualify(ticker, form, rows, notes, quarters or {})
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
        discovery = {} if finance else {lens: p5._evaluate(engine, [y-1, y], lens) for lens in p5.RULES}
        years[y] = dict(core=core, metrics=metrics[y], sector=sector, discovery=discovery,
                        inputs={k: v for k, v in r.items() if k not in item["flags"]},
                        notes=sorted(notes[y]), suspect=sorted(suspects.get(y, ())))
    return dict(schema="company_research_cards/v1", ticker=ticker, template=form, source_tier=TIER,
                vintage="LATEST_RESTATED_NOT_PIT", parent_basis="PROVISIONAL", unit="VND billion, EPS VND",
                sector_assignment="SCREENER_MASTER_PROJECTION_SNAPSHOT" if re else form,
                cash_context="RE_CYCLE_CONTEXT" if re else "NOT_APPLICABLE" if finance else "INDUSTRIAL",
                labels=labels or {}, years=years, summary=summary, start_years=sensitivity(rows))


def from_statements(ticker, files):
    form, = {d["form"] for _, d in files}
    rows, notes, labels, q = history(ticker, form, files)
    return build_card(ticker, form, rows, quarters=q, notes=notes, labels=labels)
