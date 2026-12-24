"""
Phase 43A — the domain knowledge base.

A registry of :class:`DomainSignature`s. Each describes one business domain through the
**table names, column tokens and concepts** that characterise it, plus the **vocabulary**
a narrative should use to speak about it. Detection (``domain_detect.py``) scores every
signature against a model and picks the best — or falls back to ``generic`` when nothing
matches, so an unseen domain degrades to structural ranking rather than a wrong label.

Adding a domain = adding one entry here. No detection code changes.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .models import ConceptRole


@dataclass(frozen=True)
class DomainSignature:
    domain: str
    label: str
    table_tokens: tuple[str, ...] = ()      # strong evidence (table named like this)
    column_tokens: tuple[str, ...] = ()     # medium evidence (a column named like this)
    # Preferred KPI concepts, best-first — the domain KPI library (43C).
    kpi_concepts: tuple[ConceptRole, ...] = ()
    actor_terms: tuple[str, ...] = ()        # nouns the narrative may name
    subject_singular: str = "the business"
    subject_plural: str = "operations"
    metric_noun: str = "performance"
    # A few table tokens that, if present, strongly disambiguate vs a sibling domain.
    distinctive_tokens: tuple[str, ...] = ()


# Order is only a tie-break; scoring decides the winner.
SIGNATURES: list[DomainSignature] = [
    DomainSignature(
        domain="marketplace", label="E-commerce Marketplace",
        table_tokens=("order_item", "order_items", "orderitem", "seller", "sellers",
                      "review", "reviews", "geolocation", "order", "orders", "product",
                      "customer", "payment"),
        column_tokens=("freight", "review_score", "seller_id", "shipping_limit",
                       "delivered", "estimated_delivery", "product_category"),
        kpi_concepts=(ConceptRole.REVENUE, ConceptRole.QUANTITY, ConceptRole.RATING),
        actor_terms=("buyers", "sellers", "orders", "deliveries"),
        subject_singular="the marketplace", subject_plural="buyers and sellers",
        metric_noun="GMV", distinctive_tokens=("seller", "sellers", "geolocation", "review")),
    DomainSignature(
        domain="ecommerce", label="E-commerce / Online Retail",
        table_tokens=("order", "orders", "order_detail", "order_details", "cart",
                      "product", "products", "customer", "customers", "payment", "shipment"),
        column_tokens=("sku", "unit_price", "quantity", "discount", "ship", "checkout"),
        kpi_concepts=(ConceptRole.REVENUE, ConceptRole.QUANTITY, ConceptRole.PROFIT),
        actor_terms=("customers", "orders", "products"),
        subject_singular="the store", subject_plural="customers and orders",
        metric_noun="sales"),
    DomainSignature(
        domain="retail", label="Retail / Wholesale",
        table_tokens=("sales", "sale", "store", "stores", "product", "products",
                      "customer", "customers", "territory", "territories", "return",
                      "returns", "supplier", "suppliers", "category", "categories",
                      "shipper", "employee"),
        column_tokens=("order_quantity", "list_price", "standard_cost", "unit_price",
                       "discount", "return_quantity", "reseller"),
        kpi_concepts=(ConceptRole.REVENUE, ConceptRole.QUANTITY, ConceptRole.PROFIT),
        actor_terms=("customers", "products", "stores", "territories"),
        subject_singular="the retail business", subject_plural="customers and products",
        metric_noun="sales", distinctive_tokens=("territory", "reseller", "return")),
    DomainSignature(
        domain="rentals", label="Rentals",
        table_tokens=("rental", "rentals", "inventory", "film", "films", "title",
                      "copy", "copies", "checkout", "loan", "reservation"),
        column_tokens=("rental_rate", "rental_date", "return_date", "rental_duration",
                       "replacement_cost", "due_date", "checkout_date"),
        kpi_concepts=(ConceptRole.REVENUE, ConceptRole.QUANTITY, ConceptRole.INVENTORY),
        actor_terms=("rentals", "titles", "customers", "inventory"),
        subject_singular="the rental business", subject_plural="rentals and titles",
        metric_noun="rental revenue", distinctive_tokens=("rental", "film", "replacement_cost")),
    DomainSignature(
        domain="sports", label="Sports / Competition",
        table_tokens=("race", "races", "driver", "drivers", "constructor", "constructors",
                      "result", "results", "standing", "standings", "circuit", "circuits",
                      "lap", "laptime", "laptimes", "pitstop", "pitstops", "qualifying",
                      "team", "teams", "player", "players", "match", "matches", "season",
                      "tournament", "fixture"),
        column_tokens=("points", "position", "grid", "laps", "fastest", "podium", "wins",
                       "milliseconds", "rank", "constructor_id", "driver_id"),
        kpi_concepts=(ConceptRole.PERFORMANCE, ConceptRole.QUANTITY),
        actor_terms=("drivers", "constructors", "races", "circuits"),
        subject_singular="the championship", subject_plural="drivers and constructors",
        metric_noun="championship performance",
        distinctive_tokens=("driver", "constructor", "circuit", "lap", "race")),
    DomainSignature(
        domain="media", label="Media / Content Catalog",
        table_tokens=("track", "tracks", "album", "albums", "artist", "artists",
                      "playlist", "playlists", "genre", "media", "movie", "movies",
                      "episode", "song", "songs", "invoice", "invoices"),
        column_tokens=("milliseconds", "composer", "bytes", "track_id", "album_id",
                       "unit_price", "duration"),
        kpi_concepts=(ConceptRole.REVENUE, ConceptRole.QUANTITY),
        actor_terms=("customers", "tracks", "artists"),
        subject_singular="the catalog business", subject_plural="customers and content",
        metric_noun="sales", distinctive_tokens=("track", "album", "playlist", "composer")),
    DomainSignature(
        domain="saas", label="SaaS / Subscriptions",
        table_tokens=("subscription", "subscriptions", "account", "accounts", "plan",
                      "plans", "usage", "event", "events", "workspace", "tenant", "seat"),
        column_tokens=("mrr", "arr", "churn", "seats", "trial", "renewal", "plan_id",
                       "active_users", "billing_cycle"),
        kpi_concepts=(ConceptRole.REVENUE, ConceptRole.QUANTITY),
        actor_terms=("accounts", "subscriptions", "users"),
        subject_singular="the subscription business", subject_plural="accounts and users",
        metric_noun="recurring revenue", distinctive_tokens=("subscription", "mrr", "arr", "churn")),
    DomainSignature(
        domain="telecom", label="Telecom / Subscriber",
        table_tokens=("telco", "telecom", "subscriber", "subscribers", "churn", "customer",
                      "customers", "plan", "plans", "line", "account"),
        column_tokens=("tenure", "churn", "contract", "paperless", "internet service",
                       "payment method", "monthly charges", "total charges", "multiple lines",
                       "streaming", "phone service", "tech support", "online security"),
        kpi_concepts=(ConceptRole.REVENUE, ConceptRole.RETENTION, ConceptRole.QUANTITY),
        actor_terms=("subscribers", "customers", "accounts"),
        subject_singular="the subscriber base", subject_plural="subscribers and plans",
        metric_noun="recurring revenue",
        distinctive_tokens=("churn", "tenure", "monthly charges", "paperless")),
    DomainSignature(
        domain="insurance", label="Insurance",
        table_tokens=("insurance", "policy", "policies", "claim", "claims", "policyholder",
                      "premium", "premiums", "underwriting", "beneficiary"),
        column_tokens=("bmi", "smoker", "charges", "premium", "deductible", "claim", "region",
                       "age", "policy", "coverage", "insured"),
        kpi_concepts=(ConceptRole.REVENUE, ConceptRole.QUANTITY, ConceptRole.RATING),
        actor_terms=("policyholders", "claims", "policies"),
        subject_singular="the insurance book", subject_plural="policyholders and claims",
        metric_noun="premium revenue",
        distinctive_tokens=("smoker", "bmi", "premium", "deductible", "policyholder")),
    DomainSignature(
        domain="manufacturing", label="Manufacturing / Production",
        table_tokens=("production", "work_order", "workorder", "bom", "machine", "machines",
                      "plant", "plants", "defect", "defects", "batch", "assembly", "line"),
        column_tokens=("units_produced", "scrap", "yield", "downtime", "cycle_time",
                       "defect_rate", "throughput", "oee"),
        kpi_concepts=(ConceptRole.QUANTITY, ConceptRole.COST, ConceptRole.RATING),
        actor_terms=("plants", "production lines", "work orders"),
        subject_singular="the operation", subject_plural="plants and production lines",
        metric_noun="output", distinctive_tokens=("work_order", "scrap", "yield", "downtime")),
    DomainSignature(
        domain="healthcare", label="Healthcare",
        table_tokens=("patient", "patients", "encounter", "encounters", "claim", "claims",
                      "diagnosis", "provider", "providers", "admission", "admissions",
                      "appointment", "prescription", "procedure"),
        column_tokens=("los", "readmission", "diagnosis_code", "icd", "admission_date",
                       "discharge", "provider_id", "patient_id"),
        kpi_concepts=(ConceptRole.QUANTITY, ConceptRole.COST, ConceptRole.RATING),
        actor_terms=("patients", "providers", "encounters"),
        subject_singular="the care operation", subject_plural="patients and providers",
        metric_noun="care activity", distinctive_tokens=("patient", "claim", "diagnosis", "admission")),
    DomainSignature(
        domain="finance", label="Banking / Finance",
        table_tokens=("account", "accounts", "transaction", "transactions", "loan", "loans",
                      "portfolio", "trade", "trades", "ledger", "balance", "branch"),
        column_tokens=("balance", "interest", "principal", "apr", "credit", "debit",
                       "currency", "exchange_rate", "maturity"),
        kpi_concepts=(ConceptRole.REVENUE, ConceptRole.QUANTITY),
        actor_terms=("accounts", "transactions", "customers"),
        subject_singular="the institution", subject_plural="accounts and transactions",
        metric_noun="balances", distinctive_tokens=("loan", "principal", "interest", "ledger")),
    DomainSignature(
        domain="logistics", label="Logistics / Supply Chain",
        table_tokens=("shipment", "shipments", "delivery", "deliveries", "route", "routes",
                      "carrier", "carriers", "warehouse", "warehouses", "tracking", "fleet"),
        column_tokens=("tracking", "eta", "transit", "delivered_at", "origin", "destination",
                       "carrier_id", "weight", "distance"),
        kpi_concepts=(ConceptRole.QUANTITY, ConceptRole.COST, ConceptRole.RATING),
        actor_terms=("shipments", "routes", "carriers"),
        subject_singular="the network", subject_plural="shipments and routes",
        metric_noun="throughput", distinctive_tokens=("shipment", "carrier", "warehouse", "tracking")),
    DomainSignature(
        domain="hospitality", label="Hospitality / Travel",
        table_tokens=("booking", "bookings", "reservation", "reservations", "room", "rooms",
                      "guest", "guests", "property", "properties", "hotel", "stay", "flight"),
        column_tokens=("check_in", "check_out", "room_rate", "occupancy", "nights",
                       "adr", "revpar", "guest_id"),
        kpi_concepts=(ConceptRole.REVENUE, ConceptRole.QUANTITY, ConceptRole.RATING),
        actor_terms=("guests", "bookings", "properties"),
        subject_singular="the property business", subject_plural="guests and bookings",
        metric_noun="bookings revenue", distinctive_tokens=("reservation", "room", "occupancy", "guest")),
    DomainSignature(
        domain="education", label="Education",
        table_tokens=("student", "students", "course", "courses", "enrollment",
                      "enrollments", "grade", "grades", "instructor", "instructors",
                      "class", "classes", "school", "exam"),
        column_tokens=("gpa", "credit_hours", "enrollment_date", "semester", "grade",
                       "student_id", "course_id", "attendance"),
        kpi_concepts=(ConceptRole.QUANTITY, ConceptRole.RATING),
        actor_terms=("students", "courses", "instructors"),
        subject_singular="the institution", subject_plural="students and courses",
        metric_noun="enrollment", distinctive_tokens=("student", "enrollment", "gpa", "course")),
]


# Generic fallback — no domain override, ranking stays structural, narrative stays generic.
GENERIC = DomainSignature(
    domain="generic", label="Business Performance",
    kpi_concepts=(ConceptRole.REVENUE, ConceptRole.PROFIT, ConceptRole.QUANTITY),
    actor_terms=(), subject_singular="the business", subject_plural="operations",
    metric_noun="performance")
