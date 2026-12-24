"""
Drill path & hierarchy tests (Phase 22, slice 8).

Proves the runtime detects how users drill from summary to detail: entity hierarchies
(Category ▸ Product) from declared FKs, geographic hierarchies (Country ▸ Region ▸ City),
per-date-role calendars (role-playing dates from Slice 6), deterministic output, and
drill-coherent breakdown ordering. Connector-agnostic.
"""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text

from data_connectors import ConnectionConfig, SourceKind
from drill_intelligence import apply_drill_order, detect_drill_paths
from drill_intelligence.models import DrillKind
from runtime_query_engine import default_engine


@pytest.fixture()
def retail_db(tmp_path):
    """Category ◂ Product ◂ order lines; customers with a Country/Region/City geo hierarchy."""
    db = tmp_path / "drill.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE categories (CategoryID INTEGER PRIMARY KEY, CategoryName TEXT)"))
        c.execute(text("""CREATE TABLE products (ProductID INTEGER PRIMARY KEY,
            CategoryID INTEGER REFERENCES categories(CategoryID), ProductName TEXT)"""))
        c.execute(text("""CREATE TABLE customers (CustomerID INTEGER PRIMARY KEY,
            Country TEXT, Region TEXT, City TEXT)"""))
        c.execute(text("""CREATE TABLE order_lines (LineID INTEGER PRIMARY KEY, OrderDate DATE,
            CustomerID INTEGER REFERENCES customers(CustomerID),
            ProductID INTEGER REFERENCES products(ProductID), UnitPrice REAL, Quantity INTEGER)"""))
        c.execute(text("INSERT INTO categories VALUES (1,'Beverages'),(2,'Produce')"))
        for i in range(1, 16):
            c.execute(text("INSERT INTO products VALUES (:i,:c,:n)"),
                      {"i": i, "c": 1 + i % 2, "n": f"Product {i}"})
            c.execute(text("INSERT INTO customers VALUES (:i,:co,:r,:ci)"),
                      {"i": i, "co": "USA", "r": "West", "ci": f"City{i}"})
        for i in range(1, 16):
            c.execute(text("INSERT INTO order_lines VALUES (:l,:d,:c,:p,20.0,5)"),
                      {"l": i, "d": f"2024-{1 + i % 12:02d}-15", "c": i, "p": i})
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db))


def _paths(cfg):
    b = default_engine.get_bundle(cfg)
    return detect_drill_paths(b.model, b.graph)


def test_entity_hierarchy_category_to_product(retail_db):
    paths = _paths(retail_db)
    entity = [p for p in paths if p.kind is DrillKind.ENTITY]
    cat_prod = next((p for p in entity if p.levels[:2] == ["Category Name", "Product Name"]), None)
    assert cat_prod is not None, f"expected Category ▸ Product, got {[p.levels for p in entity]}"
    assert cat_prod.confidence == 1.0
    assert cat_prod.child_of("Category Name") == "Product Name"   # parent → child


def test_geographic_hierarchy(retail_db):
    geo = [p for p in _paths(retail_db) if p.kind is DrillKind.GEOGRAPHIC]
    assert geo, "expected a geographic drill path"
    levels = geo[0].levels                            # unprefixed (single table, no collision)
    assert levels.index("Country") < levels.index("City")   # coarse → fine


def test_role_playing_date_calendars(retail_db):
    times = [p for p in _paths(retail_db) if p.kind is DrillKind.TIME]
    assert any(p.time_dimension == "Order Date" for p in times)
    assert times[0].levels == ["Year", "Quarter", "Month", "Day"]


def test_deterministic(retail_db):
    a = [(p.name, tuple(p.levels)) for p in _paths(retail_db)]
    b = [(p.name, tuple(p.levels)) for p in _paths(retail_db)]
    assert a == b


def test_drill_order_groups_geography(retail_db):
    """Breakdown ordering keeps a geo hierarchy together, coarse → fine."""
    model = default_engine.get_bundle(retail_db).model
    ordered = apply_drill_order(model, None, ["City", "Country", "Region"])
    assert ordered == ["Country", "Region", "City"]


def test_drill_order_groups_entity_path(retail_db):
    b = default_engine.get_bundle(retail_db)
    ordered = apply_drill_order(b.model, b.graph, ["Product Name", "Category Name"])
    assert ordered == ["Category Name", "Product Name"]   # parent before child


def test_northwind_category_product_and_geo():
    import os
    if not os.path.exists("/app/data/northwind.db"):
        return
    cfg = ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/northwind.db")
    paths = _paths(cfg)
    entity = [p for p in paths if p.kind is DrillKind.ENTITY]
    assert any(p.levels[:2] == ["Category Name", "Product Name"] for p in entity)
    assert any(p.kind is DrillKind.GEOGRAPHIC for p in paths)
    assert any(p.time_dimension == "Order Date" for p in paths if p.kind is DrillKind.TIME)
