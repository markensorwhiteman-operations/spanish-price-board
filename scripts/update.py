"""Refresh data/prices.json. Standard library only.

Automatic: European Commission olive oil and pig prices, Andalusia's table olive prices, ECB euro rate.
By hand:   data/exchanges.csv (Salamanca, Albacete and Mercolleida prices, one row per product per session)
           data/retail.csv (UK shop prices, one row per product, with the date each was checked).

If a source can't be reached, its existing prices are kept and the problem is recorded
in data/prices.json, so the page can say so.
"""
import csv, html, json, re, sys, urllib.parse, urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
EU = "https://api.tech.ec.europa.eu/agrifood/api/oliveOil/prices"
EU_PIGS = "https://api.tech.ec.europa.eu/agrifood/api/pigmeat/prices"
AND = ("https://ws142.juntadeandalucia.es/agriculturaypesca/observatorio/servlet/FrontController"
       "?action=UltimosPrecios&subsector=946728&producto=60001&posicion=0")
ECB = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
FIRST_YEAR = 2023


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "spanish-price-board/1.0", "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=60) as r:
        raw, charset = r.read(), r.headers.get_content_charset()
    for enc in filter(None, (charset, "utf-8", "latin-1")):
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue


def iso(d):
    day, month, year = d.strip().split("/")
    return date(int(year) + (2000 if len(year) == 2 else 0), int(month), int(day)).isoformat()


def eu_prices(products):
    """Spain's average national price, EUR per 100 kg in the feed, stored as EUR per kg."""
    out = {p["id"]: {} for p in products}
    today = date.today()
    for year in range(FIRST_YEAR, today.year + 1):
        end = min(today, date(year, 12, 31))
        q = urllib.parse.urlencode({
            "memberStateCodes": "ES", "markets": "Average national price",
            "beginDate": f"01/01/{year}", "endDate": end.strftime("%d/%m/%Y")}, quote_via=urllib.parse.quote)
        for r in json.loads(get(f"{EU}?{q}")):
            if "national" not in r["market"].lower():
                continue
            if "100" not in r.get("unit", "100"):
                raise ValueError(f"unexpected unit {r['unit']}")
            for p in products:
                if r["product"].startswith(p["match"] + " ("):
                    price = float(re.sub(r"[^\d.]", "", str(r["price"]))) / 100
                    out[p["id"]][iso(r["endDate"])] = [round(price, 4)]
    if not all(out.values()):
        raise ValueError("no prices returned for " + ", ".join(k for k, v in out.items() if not v))
    return out


def eu_pig_prices(products):
    """Spain's pig carcase price by grade, EUR per 100 kg in the feed, stored as EUR per kg."""
    out = {p["id"]: {} for p in products}
    today = date.today()
    for year in range(FIRST_YEAR, today.year + 1):
        end = min(today, date(year, 12, 31))
        q = urllib.parse.urlencode({"memberStateCodes": "ES", "beginDate": f"01/01/{year}",
                                    "endDate": end.strftime("%d/%m/%Y")}, quote_via=urllib.parse.quote)
        for r in json.loads(get(f"{EU_PIGS}?{q}")):
            for p in products:
                if r["pigClass"] == p["match"]:
                    if "100" not in r["unit"]:
                        raise ValueError(f"unexpected unit {r['unit']}")
                    out[p["id"]][iso(r["endDate"])] = [round(float(re.sub(r"[^\d.]", "", str(r["price"]))) / 100, 4)]
    if not all(out.values()):
        raise ValueError("no pig prices returned")
    return out


def andalusia_prices(products, page=None):
    """The observatory shows the last eight weeks, so each run adds to the history already held."""
    page = page or get(AND)
    weeks = []
    text = html.unescape(re.sub(r"<[^>]+>", " ", page)).replace("\xa0", " ")
    for d in re.findall(r"\d+/\d+/\d+\s*[-\u2013\u2014a]\s*(\d+/\d+/\d+)", text):
        if iso(d) not in weeks:
            weeks.append(iso(d))
    if not weeks:
        at = text.find("Semana")
        print("No weeks found near:", repr(re.sub(r"\s+", " ", text[at:at + 400])))
    out = {p["id"]: {} for p in products}
    for tr in re.findall(r"<tr\b.*?</tr>", page, re.S | re.I):
        cells = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in
                 re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", tr, re.S | re.I)]
        for p in products:
            if p["match"] not in [c.upper() for c in cells]:
                continue
            at = [c.upper() for c in cells].index(p["match"]) + 1
            values = [c for c in cells[at:] if re.fullmatch(r"-+|\d+[.,]\d+", c)]
            if len(values) != len(weeks):
                raise ValueError(f"{p['id']}: {len(values)} prices for {len(weeks)} weeks")
            for w, v in zip(weeks, values):
                if v[0] != "-":
                    out[p["id"]][w] = [float(v.replace(",", "."))]
    if not any(out.values()):
        raise ValueError("no table olive prices found on the page")
    return out


def lonja_prices(products):
    out = {p["id"]: {} for p in products}
    with open(DATA / "exchanges.csv", encoding="utf-8-sig", newline="") as f:
        for n, r in enumerate(csv.DictReader(f), 2):
            if not (r.get("date") or "").strip():
                continue
            if r["id"] not in out:
                raise ValueError(f"exchanges.csv line {n}: unknown product {r['id']}")
            low, high = float(r["low"]), float(r["high"])
            if not 0 < low <= high:
                raise ValueError(f"exchanges.csv line {n}: low price must not be above high price")
            out[r["id"]][date.fromisoformat(r["date"].strip()).isoformat()] = [round((low + high) / 2, 4), low, high]
    return out


def retail_prices():
    out = []
    with open(DATA / "retail.csv", encoding="utf-8-sig", newline="") as f:
        for n, r in enumerate(csv.DictReader(f), 2):
            if not (r.get("name") or "").strip():
                continue
            amount, price = float(r["amount"]), float(r["price"])
            if r["cat"] not in ("oil", "olive", "meat", "cheese", "nut", "spice", "fish") or r["unit"] not in ("kg", "l") or amount <= 0 or price <= 0:
                raise ValueError(f"retail.csv line {n}: check cat, unit, amount and price")
            if not r["url"].startswith("https://"):
                raise ValueError(f"retail.csv line {n}: url must start with https://")
            out.append({**r, "amount": amount, "price": price, "per": round(price / amount, 2),
                        "checked": date.fromisoformat(r["checked"].strip()).isoformat()})
    return sorted(out, key=lambda r: r["per"])


def ecb_rate():
    xml = get(ECB)
    return {"gbp": float(re.search(r"currency=['\"]GBP['\"]\s+rate=['\"]([\d.]+)", xml)[1]),
            "date": re.search(r"time=['\"]([\d-]+)", xml)[1], "src": "European Central Bank"}


def main():
    products = json.loads((DATA / "products.json").read_text("utf-8"))
    path = DATA / "prices.json"
    old = json.loads(path.read_text("utf-8")) if path.exists() else {}
    series, problems = old.get("series", {}), {}
    for src, fn in (("eu", eu_prices), ("eupig", eu_pig_prices), ("and", andalusia_prices), ("lonja", lonja_prices)):
        mine = [p for p in products if p["src"] == src]
        try:
            for pid, points in fn(mine).items():
                # the hand-kept file is the whole truth for its products; the feeds add to history
                base = {} if src == "lonja" else {p[0]: p[1:] for p in series.get(pid, [])}
                base.update(points)
                series[pid] = [[d, *base[d]] for d in sorted(base)]
        except Exception as e:
            problems[src] = f"{type(e).__name__}: {e}"
    retail = old.get("retail", [])
    try:
        retail = retail_prices()
    except Exception as e:
        problems["retail"] = f"{type(e).__name__}: {e}"
    fx = old.get("fx")
    try:
        fx = ecb_rate()
    except Exception as e:
        problems["fx"] = f"{type(e).__name__}: {e}"
    new = {"fx": fx, "problems": problems, "products": products, "retail": retail,
           "series": {p["id"]: series.get(p["id"], []) for p in products}}
    if {k: old.get(k) for k in new} != new:
        new["updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
        path.write_text(json.dumps(new, ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8")
        print("prices.json updated")
    else:
        print("no change")
    for k, v in problems.items():
        print(f"::warning::{k} not refreshed: {v}")
    mine = [problems[k] for k in ("lonja", "retail") if k in problems]
    sys.exit("A file kept by hand needs fixing: " + "; ".join(mine) if mine else 0)


if __name__ == "__main__":
    main()
