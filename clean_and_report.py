#!/usr/bin/env python3
"""
Data Cleaning & Reporting Automation
------------------------------------
Usage:  python clean_and_report.py --input input/raw_orders.csv --outdir output

Pipeline:  load -> profile (before) -> clean -> validate (after) -> report (Excel + HTML + PNG charts + audit log)
Every cleaning decision is recorded in the audit log so the process is transparent and repeatable.
"""
import argparse, base64, io, re, sys, time
from datetime import datetime
from pathlib import Path
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

NULL_TOKENS = ["", "n/a", "na", "null", "none", "nan", "-", "?"]
CITY_MAP = {"madras": "Chennai", "bangalore": "Bengaluru", "new delhi": "Delhi", "hyd": "Hyderabad"}
CAT_MAP = {"electronic": "Electronics", "clothes": "Clothing", "apparel": "Clothing", "grocery": "Groceries", "furnitures": "Furniture", "sport": "Sports"}
DATE_FORMATS = ["%Y-%m-%d", "%d/%m/%Y", "%d-%b-%Y", "%d.%m.%Y", "%d-%m-%Y", "%m-%d-%Y"]   # first match wins (dd-mm preferred over mm-dd)
EMAIL_RE = re.compile(r"^[\w.+-]+@[\w-]+\.[\w.-]+$")
VALID_STATUS = {"Delivered", "Shipped", "Cancelled", "Returned", "Pending"}


def parse_date(v):
    if pd.isna(v): return pd.NaT
    for f in DATE_FORMATS:
        try: return datetime.strptime(str(v).strip(), f)
        except ValueError: pass
    return pd.NaT


def profile(df):
    return pd.DataFrame({"missing": df.isna().sum(), "missing_%": (df.isna().mean() * 100).round(1), "unique": df.nunique()})


def clean(raw, log):
    def note(step, issue, count, action):
        log.append({"step": step, "issue": issue, "records_affected": int(count), "action": action})

    df = raw.copy()
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]
    # 1. normalise text + null tokens
    for c in df.columns:
        df[c] = df[c].astype("string").str.strip()
        df.loc[df[c].str.lower().isin(NULL_TOKENS), c] = pd.NA
    # 2. duplicates
    d = df.duplicated().sum(); df = df.drop_duplicates()
    note("Duplicates", "Exact duplicate rows", d, "Removed")
    d = df.duplicated("order_id").sum(); df = df.drop_duplicates("order_id", keep="first")
    note("Duplicates", "Repeated order_id with different values", d, "Kept first occurrence")
    # 3. dates
    df["order_date"] = df["order_date"].map(parse_date)
    bad = df.order_date.isna().sum(); df = df.dropna(subset=["order_date"])
    note("Dates", "Missing / unparseable order_date (5 mixed formats standardised to YYYY-MM-DD)", bad, "Rows dropped (date cannot be inferred)")
    # 4. names
    m = df.customer_name.isna().sum(); df["customer_name"] = df.customer_name.str.title().fillna("Unknown")
    note("Text", "Missing customer_name (names also trimmed + Title Case)", m, "Filled with 'Unknown'")
    # 5. city / category / status standardisation
    df["city"] = df.city.str.title(); chg = df.city.str.lower().isin(CITY_MAP).sum()
    df["city"] = df.city.str.lower().replace(CITY_MAP).str.title().fillna("Unknown")
    note("Standardise", "City aliases (Madras, Bangalore, hyd, New Delhi...) + case/whitespace", chg, "Mapped to canonical names")
    m = df.category.isna().sum(); df["category"] = df.category.str.lower().replace(CAT_MAP).str.title().fillna("Unknown")
    note("Standardise", "Category spelling variants; missing category", m, "Mapped to 5 canonical categories; missing -> 'Unknown'")
    df["status"] = df.status.str.title(); inv = (~df.status.isin(VALID_STATUS)).sum()
    df.loc[~df.status.isin(VALID_STATUS), "status"] = "Unknown"
    note("Standardise", "Status case variants / invalid values", inv, "Title-cased; invalid -> 'Unknown'")
    # 6. contact details
    ok = df.email.str.lower().fillna("").map(lambda s: bool(EMAIL_RE.match(s))); n = (~ok).sum()
    df["email"] = df.email.str.lower().where(ok); df["email_valid"] = ok
    note("Validation", "Invalid or missing email", n, "Set to blank + flagged in email_valid")
    digits = df.phone.fillna("").str.replace(r"\D", "", regex=True).str[-10:]
    okp = digits.str.len().eq(10); df["phone"] = digits.where(okp)
    note("Validation", "Phone numbers in mixed formats (+91-, spaces)", (~okp).sum(), "Standardised to 10 digits; invalid -> blank")
    # 7. numerics
    df["unit_price"] = pd.to_numeric(df.unit_price.str.replace(r"[^\d.]", "", regex=True), errors="coerce")
    df["quantity"] = pd.to_numeric(df.quantity, errors="coerce")
    neg = (df.quantity < 0).sum(); df["quantity"] = df.quantity.abs()
    note("Numeric", "Negative quantity (sign entry error)", neg, "Converted to absolute value")
    med = df.groupby("category").unit_price.transform("median")
    out = (df.unit_price > 5 * med) | (df.unit_price <= 0)
    df.loc[out, "unit_price"] = np.nan
    note("Outliers", "Unit price > 5x category median (e.g. 999999)", out.sum(), "Set to missing, then imputed")
    m = df.unit_price.isna().sum(); df["unit_price"] = df.unit_price.fillna(df.groupby("category").unit_price.transform("median")).fillna(df.unit_price.median())
    note("Missing values", "Missing unit_price (incl. outliers above)", m, "Imputed with category median")
    m = df.quantity.isna().sum(); df["quantity"] = df.quantity.fillna(df.quantity.median()).astype(int)
    note("Missing values", "Missing quantity", m, "Imputed with overall median")
    df["total_amount"] = (df.quantity * df.unit_price).round(2)
    df["month"] = df.order_date.dt.to_period("M").astype(str)
    df["order_date"] = df.order_date.dt.strftime("%Y-%m-%d")
    return df.sort_values("order_date").reset_index(drop=True)


def make_charts(df, outdir):
    net = df[~df.status.isin(["Cancelled", "Returned"])]
    paths = {}
    def save(name, fig):
        p = outdir / f"chart_{name}.png"; fig.tight_layout(); fig.savefig(p, dpi=120); plt.close(fig); paths[name] = p
    fig, ax = plt.subplots(figsize=(9, 3.8)); m = net.groupby("month").total_amount.sum(); ax.plot(m.index, m.values, marker="o", color="#2347c5"); ax.set_title("Monthly net revenue"); ax.tick_params(axis="x", rotation=45); ax.yaxis.set_major_formatter(lambda v, _: f"₹{v/1e6:.1f}M"); ax.grid(alpha=.3); save("monthly", fig)
    fig, ax = plt.subplots(figsize=(6, 3.8)); c = net.groupby("category").total_amount.sum().sort_values(); c.plot.barh(ax=ax, color="#1fa971"); ax.set_title("Net revenue by category"); ax.xaxis.set_major_formatter(lambda v, _: f"₹{v/1e6:.0f}M"); ax.set_ylabel(""); save("category", fig)
    fig, ax = plt.subplots(figsize=(6, 3.8)); c = net.groupby("city").total_amount.sum().sort_values().tail(8); c.plot.barh(ax=ax, color="#f5a623"); ax.set_title("Top cities by net revenue"); ax.xaxis.set_major_formatter(lambda v, _: f"₹{v/1e6:.0f}M"); ax.set_ylabel(""); save("city", fig)
    fig, ax = plt.subplots(figsize=(5, 3.8)); s = df.status.value_counts(); ax.pie(s, labels=s.index, autopct="%1.0f%%", startangle=90, wedgeprops=dict(width=.5)); ax.set_title("Order status mix"); save("status", fig)
    return paths


def build_excel(path, df, log, before, after, kpis, charts):
    net = df[~df.status.isin(["Cancelled", "Returned"])]
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        pd.DataFrame(kpis.items(), columns=["KPI", "Value"]).to_excel(xw, sheet_name="Summary", index=False)
        pd.DataFrame(log).to_excel(xw, sheet_name="Cleaning Log", index=False)
        before.join(after, lsuffix="_before", rsuffix="_after", how="outer").reset_index().rename(columns={"index": "column"}).to_excel(xw, sheet_name="Quality Profile", index=False)
        net.groupby("month").agg(orders=("order_id", "count"), revenue=("total_amount", "sum")).round(0).reset_index().to_excel(xw, sheet_name="Monthly", index=False)
        net.groupby("category").agg(orders=("order_id", "count"), revenue=("total_amount", "sum"), avg_order=("total_amount", "mean")).round(0).sort_values("revenue", ascending=False).reset_index().to_excel(xw, sheet_name="By Category", index=False)
        net.groupby("city").agg(orders=("order_id", "count"), revenue=("total_amount", "sum")).round(0).sort_values("revenue", ascending=False).reset_index().to_excel(xw, sheet_name="By City", index=False)
        df.to_excel(xw, sheet_name="Cleaned Data", index=False)
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.drawing.image import Image as XLImage
        for ws in xw.book.worksheets:
            for cell in ws[1]:
                cell.font = Font(bold=True, color="FFFFFF"); cell.fill = PatternFill("solid", fgColor="2347C5"); cell.alignment = Alignment(horizontal="center")
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = min(max(len(str(c.value)) if c.value is not None else 0 for c in col[:60]) + 3, 70)
            ws.freeze_panes = "A2"
        ws = xw.book["Summary"]
        for i, p in enumerate(charts.values()):
            img = XLImage(str(p)); img.width, img.height = 480, 290; ws.add_image(img, f"D{2 + i * 16}")


def b64(p): return base64.b64encode(Path(p).read_bytes()).decode()


def build_html(path, kpis, log, charts, before_missing, after_missing):
    k = "".join(f'<div class="k"><b>{v}</b><span>{n}</span></div>' for n, v in kpis.items())
    rows = "".join(f"<tr><td>{r['step']}</td><td>{r['issue']}</td><td>{r['records_affected']}</td><td>{r['action']}</td></tr>" for r in log)
    imgs = "".join(f'<img src="data:image/png;base64,{b64(p)}">' for p in charts.values())
    html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Data Cleaning &amp; Sales Report</title><style>
body{{font-family:Segoe UI,Arial,sans-serif;background:#f4f6fb;color:#1b2437;margin:0}}header{{background:#2347c5;color:#fff;padding:20px 30px}}h1{{margin:0;font-size:22px}}
main{{max-width:1150px;margin:auto;padding:20px}}.kp{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}}.k{{background:#fff;border:1px solid #e3e8f3;border-radius:10px;padding:14px}}
.k b{{display:block;font-size:22px;color:#2347c5}}.k span{{font-size:12px;color:#667}}h2{{margin-top:28px}}table{{width:100%;border-collapse:collapse;background:#fff;font-size:14px}}
th,td{{padding:8px 10px;border-bottom:1px solid #e3e8f3;text-align:left}}th{{background:#2347c5;color:#fff}}.im{{display:flex;flex-wrap:wrap;gap:12px}}.im img{{max-width:48%;background:#fff;border:1px solid #e3e8f3;border-radius:10px}}
</style></head><body><header><h1>Automated Data Cleaning &amp; Reporting</h1><p>Generated {datetime.now():%d %b %Y %H:%M}</p></header><main>
<h2>Key figures</h2><div class="kp">{k}</div>
<h2>Visual summary</h2><div class="im">{imgs}</div>
<h2>Data quality: what was fixed</h2><p>Missing cells: <b>{before_missing:,}</b> before &rarr; <b>{after_missing:,}</b> after cleaning.</p>
<table><tr><th>Step</th><th>Issue found</th><th>Records</th><th>Action taken</th></tr>{rows}</table></main></body></html>"""
    Path(path).write_text(html, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description="Automated data cleaning and reporting")
    ap.add_argument("--input", default="input/raw_orders.csv"); ap.add_argument("--outdir", default="output")
    a = ap.parse_args(); t0 = time.time()
    out = Path(a.outdir); out.mkdir(parents=True, exist_ok=True)
    raw = pd.read_csv(a.input, dtype=str, keep_default_na=False)
    print(f"[1/5] Loaded {len(raw):,} rows x {raw.shape[1]} columns from {a.input}")
    raw_nulls = raw.replace(r"^\s*$", pd.NA, regex=True).replace({t: pd.NA for t in NULL_TOKENS + ["N/A", "NULL"]})
    before = profile(raw_nulls)
    log = []; df = clean(raw, log)
    print(f"[2/5] Cleaned -> {len(df):,} rows ({len(raw) - len(df)} removed)")
    after = profile(df.drop(columns=["email_valid", "total_amount", "month"]))
    df.to_csv(out / "cleaned_orders.csv", index=False); pd.DataFrame(log).to_csv(out / "cleaning_log.csv", index=False)
    net = df[~df.status.isin(["Cancelled", "Returned"])]
    kpis = {"Rows (raw)": f"{len(raw):,}", "Rows (clean)": f"{len(df):,}", "Net revenue": f"₹{net.total_amount.sum()/1e6:.2f}M", "Net orders": f"{len(net):,}",
            "Avg order value": f"₹{net.total_amount.mean():,.0f}", "Top category": net.groupby('category').total_amount.sum().idxmax(), "Top city": net.groupby('city').total_amount.sum().idxmax(),
            "Cancel/Return rate": f"{df.status.isin(['Cancelled','Returned']).mean()*100:.1f}%"}
    charts = make_charts(df, out); print("[3/5] Charts created")
    build_excel(out / "sales_report.xlsx", df, log, before, after, kpis, charts); print("[4/5] Excel report written")
    bm = int(before.missing.sum()); am = int(after.missing.sum())
    build_html(out / "sales_report.html", kpis, log, charts, bm, am); print("[5/5] HTML report written")
    print(f"Done in {time.time()-t0:.1f}s. Missing cells {bm} -> {am}. Files in: {out.resolve()}")


if __name__ == "__main__":
    main()
