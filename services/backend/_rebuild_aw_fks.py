"""Rebuild adventureworks.db with declared PRIMARY KEY / FOREIGN KEY constraints.

The fixture was loaded via pandas.to_sql (no constraints), so the relationship engine
found zero joins — and a real AdventureWorks database absolutely has these FKs. This
recreates each table with the correct keys, preserving all data, so Sales→Products is a
declared N:1 and the Phase 43D cross-table Revenue (Sales.OrderQuantity × Products.ProductPrice)
becomes computable. Idempotent.
"""
import sqlite3

DB = "/app/data/adventureworks.db"

# table -> (primary key cols, list of (fk_cols, parent_table, parent_cols))
SCHEMA = {
    "Product_Categories":   (["ProductCategoryKey"], []),
    "Product_Subcategories":(["ProductSubcategoryKey"],
                             [(["ProductCategoryKey"], "Product_Categories", ["ProductCategoryKey"])]),
    "Products":             (["ProductKey"],
                             [(["ProductSubcategoryKey"], "Product_Subcategories", ["ProductSubcategoryKey"])]),
    "Customers":            (["CustomerKey"], []),
    "Territories":          (["SalesTerritoryKey"], []),
    "Sales":                ([],
                             [(["ProductKey"], "Products", ["ProductKey"]),
                              (["CustomerKey"], "Customers", ["CustomerKey"]),
                              (["TerritoryKey"], "Territories", ["SalesTerritoryKey"])]),
    "Returns":              ([],
                             [(["ProductKey"], "Products", ["ProductKey"]),
                              (["TerritoryKey"], "Territories", ["SalesTerritoryKey"])]),
}


def coltype(con, table, col):
    for cid, name, ctype, *_ in con.execute(f'PRAGMA table_info("{table}")'):
        if name == col:
            return ctype or "TEXT"
    return "TEXT"


def rebuild(con, table, pk, fks):
    cols = [(r[1], r[2] or "TEXT") for r in con.execute(f'PRAGMA table_info("{table}")')]
    if not cols:
        print(f"  skip {table} (missing)"); return
    # already has FKs? then it's been rebuilt — skip.
    if list(con.execute(f'PRAGMA foreign_key_list("{table}")')):
        print(f"  {table} already has FKs — skip"); return
    defs = [f'"{n}" {t}' for n, t in cols]
    if pk:
        defs.append(f'PRIMARY KEY ({", ".join(chr(34)+c+chr(34) for c in pk)})')
    for fk_cols, parent, parent_cols in fks:
        defs.append(f'FOREIGN KEY ({", ".join(chr(34)+c+chr(34) for c in fk_cols)}) '
                    f'REFERENCES "{parent}" ({", ".join(chr(34)+c+chr(34) for c in parent_cols)})')
    ddl = f'CREATE TABLE "{table}__new" (\n  ' + ",\n  ".join(defs) + "\n)"
    con.execute(ddl)
    collist = ", ".join(f'"{n}"' for n, _ in cols)
    con.execute(f'INSERT INTO "{table}__new" ({collist}) SELECT {collist} FROM "{table}"')
    con.execute(f'DROP TABLE "{table}"')
    con.execute(f'ALTER TABLE "{table}__new" RENAME TO "{table}"')
    print(f"  rebuilt {table} pk={pk} fks={[f[1] for f in fks]}")


con = sqlite3.connect(DB)
con.execute("PRAGMA foreign_keys=OFF")
# parents first so child FKs reference existing tables
order = ["Product_Categories", "Product_Subcategories", "Products", "Customers",
         "Territories", "Sales", "Returns"]
for t in order:
    rebuild(con, t, *SCHEMA[t])
con.commit()
print("\nVerify FKs:")
for t in order:
    fks = list(con.execute(f'PRAGMA foreign_key_list("{t}")'))
    print(f"  {t}: {[(r[3], r[2], r[4]) for r in fks]}")
con.close()
print("done")
