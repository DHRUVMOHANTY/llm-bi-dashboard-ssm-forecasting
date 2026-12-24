import tempfile, os
from sqlalchemy import create_engine, text
from data_connectors import ConnectionConfig, SourceKind
from runtime_query_engine import default_engine

db = os.path.join(tempfile.mkdtemp(), "full.db")
eng = create_engine(f"sqlite:///{db}")
with eng.begin() as c:
    c.execute(text("CREATE TABLE categories (CategoryID INTEGER PRIMARY KEY, CategoryName TEXT)"))
    c.execute(text("""CREATE TABLE products (ProductID INTEGER PRIMARY KEY,
        CategoryID INTEGER REFERENCES categories(CategoryID), ProductName TEXT,
        UnitsInStock INTEGER, ReorderLevel INTEGER)"""))
    c.execute(text("""CREATE TABLE customers (CustomerID INTEGER PRIMARY KEY,
        CompanyName TEXT, Country TEXT, Region TEXT)"""))
    c.execute(text("""CREATE TABLE order_lines (LineID INTEGER PRIMARY KEY, OrderDate DATE,
        ProductID INTEGER REFERENCES products(ProductID),
        CustomerID INTEGER REFERENCES customers(CustomerID),
        UnitPrice REAL, Quantity INTEGER, UnitCost REAL)"""))
    c.execute(text("INSERT INTO categories VALUES (1,'Beverages'),(2,'Produce'),(3,'Dairy')"))
    for i in range(1, 21):
        c.execute(text("INSERT INTO products VALUES (:i,:cat,:n,:s,:r)"),
                  {"i": i, "cat": 1 + i % 3, "n": f"Product {i}", "s": 5 + (i*7) % 90, "r": 10})
    for i in range(1, 26):
        c.execute(text("INSERT INTO customers VALUES (:i,:n,:co,:r)"),
                  {"i": i, "n": f"Customer {i}", "co": ["USA","UK","France"][i%3], "r": f"R{i%5}"})
    lid = 1
    for month in range(24):
        for k in range(12):
            c.execute(text("INSERT INTO order_lines VALUES (:l,:d,:p,:cust,:pr,:q,:co)"),
                {"l": lid, "d": f"{2023+month//12}-{1+month%12:02d}-15", "p": 1+lid%20,
                 "cust": 1+lid%25, "pr": 25.0+k, "q": 2+k%5, "co": 12.0+k})
            lid += 1
eng.dispose()

cfg = ConnectionConfig(kind=SourceKind.SQLITE, database=db)
model = default_engine.get_bundle(cfg).model
for e in model.entities:
    if e.measures:
        print(f"ENTITY {e.name}: " + ", ".join(m.name for m in e.measures))
print("model.derived:", [getattr(m,'name',m) for m in getattr(model, 'derived_metrics', []) or []])

from query_dashboard.builder import build_query_dashboard
SPEC = ("sales performance, revenue growth, customer contribution, product "
        "profitability, inventory health, demand forecasting; risks and opportunities")
d = build_query_dashboard(cfg, verbosity="detailed", prompt=SPEC)
print("\nsectionWidgets:")
for e in d["sectionWidgets"]:
    print(f"  {e['section']:22} selected={e.get('selected_widgets')}")
