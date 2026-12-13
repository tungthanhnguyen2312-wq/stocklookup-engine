"""Private sector calculations for retrospective annual statements."""
from decimal import Decimal as D

# Frozen broad industry labels from the accepted screener projection export.
REAL_ESTATE = frozenset("BCM DIG DXG HDG IDC KBC KDH NLG NVL".split())
FINANCIAL = {"BANK", "FINANCE_CO", "SECURITIES"}
BANK_LINES = ({421900, 423200, 422900}, {12700, 13000, 413200, 412100, 412200, 413220, 413300, 413600})
SECTOR = {
    "BANK": BANK_LINES,
    "FINANCE_CO": BANK_LINES,
    "SECURITIES": ({21000, 700039, 700044, 621110, 700041, 700048, 23800, 700074},
                   {700001, 13110, 13340}),
}


def cell(value=None, reason=None, status=None):
    return {"value": value, "status": status or ("UNAVAILABLE" if value is None else "VALID"),
            "reason": reason or ("MISSING_INPUT" if value is None else None)}


def combine(fn, *values):
    return None if None in values else fn(*values)


def ratio(x, base, proxy=None):
    if None in (x, base):
        return cell()
    if base <= 0:
        return cell(None, "NON_POSITIVE_DENOMINATOR", "NON_COMPARABLE")
    return cell(D(x) / base, proxy, "PROXY" if proxy else "VALID")


def financial(form, r, prev):
    roe = r.get("average_parent_roe")
    result = {"parent_roe": cell(roe)}
    if roe is None and all(v is not None for v in (
            r.get("parent_pat"), r.get("parent_equity"), prev.get("parent_equity"))):
        result["parent_roe"] = cell(None, "NON_POSITIVE_EQUITY", "NON_COMPARABLE")
    if form == "SECURITIES":
        eq = r.get("total_equity")
        result["LOANS_INCL_MARGIN_TO_EQUITY"] = ratio(r.get("700001"), eq, "INCLUDES_OTHER_LOANS")
        debt = combine(lambda a, b: a+b, r.get("13110"), r.get("13340"))
        result["debt_to_equity"] = ratio(debt, eq)
        for code in ("700039", "700044", "621110"):
            result["GROSS_COMPOSITION_" + code] = ratio(r.get(code), r.get("21000"))
        net = combine(lambda a, b: a-b, r.get("700041"), r.get("700048"))
        result["net_fvtpl_to_pbt"] = ratio(net, r.get("23800"))
        result["available_capital_ratio"] = cell(None, "REGULATORY_DISCLOSURE_REQUIRED")
    else:
        loans, prior = r.get("412100"), prev.get("412100")
        result["gross_loan_growth"] = ratio(combine(lambda a, b: a-b, loans, prior), prior)
        total = r.get("13000")
        parts = [r.get(k) for k in ("413200", "413300", "413600")]
        other = combine(lambda x, *v: x-sum(v), total, *parts)
        for key, x in zip(("institutions", "customers", "papers", "other"), [*parts, other]):
            result["funding_" + key] = (ratio(x, total) if other is None or other >= 0
                                        else cell(None, "NEGATIVE_RESIDUAL", "NON_COMPARABLE"))
        avg = combine(lambda a, b: (D(a)+b)/2, r.get("12700"), prev.get("12700"))
        result["NII_TO_AVG_ASSETS"] = ratio(r.get("421900"), avg, "TOTAL_ASSETS_NOT_EARNING_ASSETS")
        result["ALLOWANCE_TO_GROSS_LOANS"] = ratio(combine(abs, r.get("412200")), loans)
        for key in ("NPL", "CAR", "liquidity"):
            result[key] = cell(None, "REGULATORY_DISCLOSURE_REQUIRED")
    return result


def real_estate(rows, y):
    r = rows[y]

    def add(*keys):
        return combine(lambda *xs: sum(xs), *(r.get(k) for k in keys))

    def trailing(key, n):
        return combine(lambda *xs: sum(xs), *(rows.get(i, {}).get(key) for i in range(y-n+1, y+1)))

    def unearned(row):
        return combine(lambda a, b: a+b, row.get("unearned_st"), row.get("unearned_lt"))

    stock = add("inventory", "wip")
    liquid = add("cash", "htm")
    net = combine(lambda a, b: a-b, add("short", "long", "convertible"), liquid)
    result = {
        "presales_coverage": ratio(add("advances_st", "advances_lt"), stock),
        "inventory_years": ratio(stock, combine(lambda a: D(a)/3, trailing("cogs", 3))),
        "net_debt_to_equity": ratio(net, r.get("total_equity")),
        "liquidity_12m": ratio(liquid, r.get("short")),
        "unearned_revenue": cell(unearned(r)),
        "delta_unearned_revenue": cell(combine(lambda a, b: a-b, unearned(r), unearned(rows.get(y-1, {})))),
        "interest_capitalisation": cell(None, "NOTES_ONLY"),
    }
    for n in (3, 5):
        result[f"cfo_to_pat_{n}y"] = ratio(trailing("cfo", n), trailing("total_pat", n))
    return result
