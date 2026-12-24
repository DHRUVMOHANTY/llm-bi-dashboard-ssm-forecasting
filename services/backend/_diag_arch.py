import tempfile, os
from sqlalchemy import create_engine, text
from data_connectors import ConnectionConfig, SourceKind
from query_presentation.metadata_adapter import build_frame_and_metadata
from semantic_cognition_adapter import derive_findings

db = os.path.join(tempfile.mkdtemp(), "deck.db")
eng = create_engine(f"sqlite:///{db}")
with eng.begin() as c:
    c.execute(text("CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, name TEXT, region TEXT)"))
    c.execute(text("""CREATE TABLE orders (order_id INTEGER PRIMARY KEY, order_date DATE,
        customer_id INTEGER REFERENCES customers(customer_id), revenue REAL, cost REAL)"""))
    c.execute(text("INSERT INTO customers VALUES (1,'A','North'),(2,'B','South'),(3,'C','North')"))
    rid = 1
    for m in range(1, 11):
        for cust, rev in [(1, 100*m), (3, 80*m), (2, 50)]:
            c.execute(text("INSERT INTO orders VALUES (:o,:d,:c,:r,:co)"),
                      {"o": rid, "d": f"2024-{m:02d}-15", "c": cust, "r": float(rev), "co": 40.0*m})
            rid += 1
eng.dispose()
cfg = ConnectionConfig(kind=SourceKind.SQLITE, database=db)
df, meta, archetype = build_frame_and_metadata(cfg)
print("archetype:", archetype)
print("frame cols:", list(df.columns))
print("measures:", [m.column for m in meta.measures])
fb = derive_findings(cfg)
print("fb.archetype:", fb.archetype)
for f in fb.findings[:8]:
    print(f"  [{f.kind}/{f.severity}] {f.title}  (score={getattr(f,'score',None)})")
