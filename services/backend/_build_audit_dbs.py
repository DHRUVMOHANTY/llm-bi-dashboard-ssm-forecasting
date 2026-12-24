"""Build adventureworks.db + olist.db from the staged CSVs so the semantic model sees
multi-table star schemas (relationship discovery + joins), not single flat files."""
import glob, os, sqlite3, pandas as pd

def load_csv(path):
    for enc in ("utf-8", "latin-1"):
        try:
            return pd.read_csv(path, encoding=enc)
        except Exception:
            continue
    return pd.read_csv(path, encoding="utf-8", on_bad_lines="skip")

# ── AdventureWorks ──────────────────────────────────────────────────────────────
aw = "/app/data/adventureworks.db"
if os.path.exists(aw): os.remove(aw)
con = sqlite3.connect(aw)
sales = pd.concat([load_csv(f) for f in sorted(glob.glob("/app/data/aw/AdventureWorks_Sales_*.csv"))],
                  ignore_index=True)
sales.to_sql("Sales", con, index=False)
mapping = {
    "AdventureWorks_Customers.csv": "Customers",
    "AdventureWorks_Products.csv": "Products",
    "AdventureWorks_Product_Categories.csv": "Product_Categories",
    "AdventureWorks_Product_Subcategories.csv": "Product_Subcategories",
    "AdventureWorks_Territories.csv": "Territories",
    "AdventureWorks_Returns.csv": "Returns",
    "AdventureWorks_Calendar.csv": "Calendar",
}
for fn, tbl in mapping.items():
    p = f"/app/data/aw/{fn}"
    if os.path.exists(p):
        load_csv(p).to_sql(tbl, con, index=False, if_exists="replace")
print("AdventureWorks tables:")
for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
    n = con.execute(f"SELECT count(*) FROM '{t}'").fetchone()[0]
    cols = [c[1] for c in con.execute(f"PRAGMA table_info('{t}')").fetchall()]
    print(f"  {t} ({n} rows): {cols}")
con.commit(); con.close()

# ── Olist ───────────────────────────────────────────────────────────────────────
ol = "/app/data/olist.db"
if os.path.exists(ol): os.remove(ol)
con = sqlite3.connect(ol)
omap = {
    "olist_orders_dataset.csv": "orders",
    "olist_order_items_dataset.csv": "order_items",
    "olist_customers_dataset.csv": "customers",
    "olist_sellers_dataset.csv": "sellers",
    "olist_products_dataset.csv": "products",
    "olist_order_payments_dataset.csv": "order_payments",
    "olist_order_reviews_dataset.csv": "order_reviews",
}
for fn, tbl in omap.items():
    p = f"/app/data/olist/{fn}"
    if os.path.exists(p):
        load_csv(p).to_sql(tbl, con, index=False, if_exists="replace")
print("\nOlist tables:")
for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
    n = con.execute(f"SELECT count(*) FROM '{t}'").fetchone()[0]
    cols = [c[1] for c in con.execute(f"PRAGMA table_info('{t}')").fetchall()]
    print(f"  {t} ({n} rows): {cols}")
con.commit(); con.close()
print("\nDONE")
