"""Generate 12 synthetic EKL-domain CSV datasets for Phase 57A audit."""
import csv, random, os
from datetime import date, timedelta

random.seed(42)
OUT = os.path.dirname(os.path.abspath(__file__))

def dates(n, start="2023-01-01"):
    d = date.fromisoformat(start)
    return [(d + timedelta(days=i % 365)).isoformat() for i in range(n)]

def rnd(lo, hi, dp=2): return round(random.uniform(lo, hi), dp)
def ri(lo, hi): return random.randint(lo, hi)
def ch(lst): return random.choice(lst)

def save(name, rows):
    path = os.path.join(OUT, name)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    print(f"  {name}: {len(rows)} rows, {len(rows[0])} cols")

N = 1200
DS = dates(N)

# 1. hpcl_pipeline
sections = ["Mundra-Rajkot","Rajkot-Vadodara","Vadodara-Mumbai","Mumbai-Pune","Pune-Solapur"]
commodities = ["HSD","MS","ATF","SKO"]
save("hpcl_pipeline_data.csv", [{
    "date": DS[i], "pipeline_section": ch(sections), "commodity": ch(commodities),
    "pipeline_throughput": rnd(8000,15000), "flow_rate": rnd(300,700),
    "pressure": rnd(40,80), "pipeline_loss": rnd(0.01,0.5),
    "leak_rate": rnd(0,0.05), "pipeline_downtime": rnd(0,24),
    "pipeline_utilization": rnd(72,98), "energy_consumption": rnd(1200,3500),
    "pump_efficiency": rnd(75,95), "inspection_compliance": rnd(85,100),
    "maintenance_cost": ri(50000,500000),
} for i in range(N)])

# 2. hpcl_refinery
units = ["CDU-1","CDU-2","FCC","VDU","HCU","ARU","SRU","Reformer"]
save("hpcl_refinery_data.csv", [{
    "date": DS[i], "process_unit": ch(units),
    "refinery_throughput": rnd(9000,15000), "unit_utilization": rnd(70,100),
    "oee": rnd(65,92), "product_yield": rnd(88,98),
    "gross_refining_margin": rnd(3.5,9.5), "specific_energy_consumption": rnd(0.55,0.85),
    "steam_consumption": rnd(400,900), "hydrogen_consumption": rnd(0.8,2.5),
    "catalyst_activity": rnd(60,100), "product_recovery": rnd(94,99.5),
    "refinery_loss": rnd(0.3,1.5), "unit_downtime": rnd(0,48),
    "mtbf": rnd(400,2000), "mttr": rnd(2,24),
} for i in range(N)])

# 3. hpcl_lpg
plants = ["Mumbai Bottling","Pune Bottling","Nashik Bottling","Nagpur Bottling"]
distributors = [f"Distributor_{k}" for k in range(1,20)]
save("hpcl_lpg_data.csv", [{
    "date": DS[i], "lpg_plant": ch(plants), "distributor": ch(distributors),
    "cylinders_filled": ri(8000,25000), "dispatch_volume": ri(7500,24000),
    "cylinder_turnaround_time": rnd(7,21), "cylinder_utilization": rnd(75,95),
    "delivery_time": rnd(1.5,5.0), "on_time_delivery": rnd(82,99),
    "plant_utilization": rnd(70,98), "truck_utilization": rnd(65,95),
    "quality_pass_rate": rnd(97,100), "customer_complaints": ri(0,15),
    "cylinder_loss": rnd(0.01,0.3),
} for i in range(N)])

# 4. hpcl_aviation
airports = ["Mumbai","Delhi","Bengaluru","Hyderabad","Chennai","Kolkata","Ahmedabad","Pune"]
airlines = ["Air India","IndiGo","SpiceJet","GoFirst","Vistara","AirAsia India"]
save("hpcl_aviation_data.csv", [{
    "date": DS[i], "airport": ch(airports), "airline": ch(airlines),
    "fuel_uplift": rnd(5000,40000), "refuelling_time": rnd(15,60),
    "atf_inventory": rnd(100000,500000), "tank_utilization": rnd(55,95),
    "hydrant_availability": rnd(88,100), "fuel_quality_pass_rate": rnd(98,100),
    "on_time_refuelling": rnd(85,99), "bowser_utilization": rnd(60,95),
    "water_contamination_rate": rnd(0,0.05), "density_compliance": rnd(97,100),
    "fuel_loss": rnd(0.01,0.2),
} for i in range(N)])

# 5. hpcl_asset_mgmt
acats = ["Rotating","Static","Electrical","Instrumentation","Civil","Pipeline"]
crits = ["Critical","Non-Critical","Essential"]
save("hpcl_asset_mgmt_data.csv", [{
    "date": DS[i], "asset_category": ch(acats), "criticality": ch(crits),
    "mtbf": rnd(200,5000), "mttr": rnd(1,48),
    "asset_health_score": rnd(55,100), "failure_rate": rnd(0.01,0.15),
    "maintenance_cost": ri(10000,800000), "maintenance_backlog": ri(0,80),
    "pm_compliance": rnd(75,100), "downtime": rnd(0,72),
    "wo_completion_rate": rnd(78,99), "emergency_repairs": ri(0,5),
    "asset_utilization": rnd(60,98),
} for i in range(N)])

# 6. hpcl_supply_chain
warehouses = ["Mumbai DC","Delhi DC","Bengaluru DC","Hyderabad DC","Chennai DC","Kolkata DC"]
save("hpcl_supply_chain_data.csv", [{
    "date": DS[i], "warehouse": ch(warehouses),
    "inventory_level": ri(5000,50000), "inventory_turnover": rnd(4,18),
    "inventory_days": rnd(20,90), "order_fill_rate": rnd(88,100),
    "otif": rnd(82,98), "on_time_delivery": rnd(84,99),
    "transportation_cost": ri(50000,500000), "warehouse_utilization": rnd(55,98),
    "backorder_rate": rnd(0.5,8), "demand_forecast_accuracy": rnd(75,95),
    "stockout_rate": rnd(0.5,5), "carrying_cost": ri(30000,300000),
} for i in range(N)])

# 7. hpcl_procurement
pcats = ["Crude Oil","Chemicals","Engineering Spares","IT & Services","Utilities","Catalysts","Lubricants"]
vendors = [f"Vendor_{k:03d}" for k in range(1,30)]
save("hpcl_procurement_data.csv", [{
    "date": DS[i], "procurement_category": ch(pcats), "vendor": ch(vendors),
    "procurement_spend": ri(100000,10000000), "cost_savings": ri(5000,500000),
    "po_cycle_time": rnd(1,15), "contract_compliance": rnd(80,100),
    "supplier_performance_score": rnd(60,100), "vendor_rating": rnd(2.5,5.0),
    "on_time_supplier_delivery": rnd(80,99), "invoice_match_rate": rnd(88,100),
    "purchase_price_variance": rnd(-5,5), "supplier_defect_rate": rnd(0,3),
    "emergency_procurement_rate": rnd(0,10),
} for i in range(N)])

# 8. hpcl_esg_hse
bus_esg = ["Refinery","Pipeline","Retail","Terminal","LPG","Aviation","Corporate"]
itypes = ["Near Miss","First Aid","Medical Treatment","Lost Time","Property Damage","Environmental"]
save("hpcl_esg_hse_data.csv", [{
    "date": DS[i], "business_unit": ch(bus_esg), "incident_type": ch(itypes),
    "ltifr": rnd(0,0.5), "trir": rnd(0,1.2),
    "near_miss_rate": rnd(0.5,5), "safety_observation_rate": rnd(50,200),
    "permit_compliance": rnd(88,100), "carbon_emissions": rnd(50000,200000),
    "carbon_intensity": rnd(0.05,0.25), "energy_intensity": rnd(5,20),
    "water_consumption": rnd(2000,15000), "waste_generated": rnd(100,2000),
    "waste_recycled": rnd(40,95), "flaring_volume": rnd(0,5000),
} for i in range(N)])

# 9. hpcl_finance
bus_fin = ["Refinery Mumbai","Refinery Visakha","Pipeline North","Pipeline South","Retail South","LPG Division","Aviation Fuels","Corporate"]
pcs = [f"PC_{k:03d}" for k in range(1,20)]
save("hpcl_finance_data.csv", [{
    "date": DS[i], "business_unit": ch(bus_fin), "profit_centre": ch(pcs),
    "revenue": (rev := ri(500000000,2000000000)),
    "operating_profit": round(rev * rnd(0.08,0.18)),
    "ebitda": round(rev * rnd(0.12,0.25)),
    "net_income": round(rev * rnd(0.04,0.12)),
    "operating_margin": rnd(8,18), "ebitda_margin": rnd(12,25),
    "net_profit_margin": rnd(4,12), "revenue_growth": rnd(-5,18),
    "capex": ri(10000000,200000000), "opex": ri(50000000,500000000),
    "working_capital": ri(100000000,800000000), "roce": rnd(8,22),
} for i in range(N)])

# 10. crm
segs = ["Enterprise","Mid-Market","SMB","Consumer","Dealer","Distributor"]
chans = ["Direct","Partner","Digital","Dealer","Telesales","Field Sales"]
save("crm_data.csv", [{
    "date": DS[i], "customer_segment": ch(segs), "channel": ch(chans),
    "customer_retention_rate": rnd(72,95), "customer_churn_rate": rnd(5,28),
    "net_promoter_score": ri(20,75), "customer_satisfaction": rnd(3.2,4.9),
    "customer_lifetime_value": ri(5000,80000), "conversion_rate": rnd(8,35),
    "complaint_rate": rnd(0.5,5), "sales_win_rate": rnd(18,60),
    "lead_conversion": rnd(8,35), "average_deal_size": ri(10000,200000),
    "upsell_rate": rnd(5,25), "cross_sell_rate": rnd(8,30),
} for i in range(N)])

# 11. marketing
campaigns = ["Brand Awareness Q1","Loyalty Rewards","Digital Drive","Festive Season","B2B Outreach","Product Launch"]
mchans = ["Digital","Social Media","Email","Search","Display","SMS","TV","Print"]
save("marketing_data.csv", [{
    "date": DS[i], "campaign": ch(campaigns), "marketing_channel": ch(mchans),
    "ad_spend": (spend := ri(5000,200000)),
    "ad_impressions": (imp := ri(10000,500000)),
    "ad_clicks": (clk := ri(int(imp*0.01), int(imp*0.08))),
    "click_through_rate": round(clk/max(imp,1)*100, 3),
    "return_on_ad_spend": rnd(1.5,8.5), "customer_acquisition_cost": rnd(50,800),
    "campaign_conversion_rate": rnd(1.5,12), "marketing_roi": rnd(0.8,5.5),
    "cost_per_click": round(spend/max(clk,1), 2),
    "brand_awareness": rnd(20,80), "marketing_qualified_leads": ri(50,2000),
} for i in range(N)])

# 12. hr
bus_hr = ["Refinery","Pipeline","Retail","Terminal","LPG","Aviation","IT","Finance","HR","Marketing"]
jfams = ["Engineering","Operations","Finance","Marketing","IT","Sales","Support","Management"]
save("hr_data.csv", [{
    "date": DS[i], "business_unit": ch(bus_hr), "job_family": ch(jfams),
    "headcount": ri(50,1500), "employee_attrition_rate": rnd(3,20),
    "employee_retention_rate": rnd(80,97), "employee_engagement_score": rnd(50,90),
    "time_to_hire": rnd(15,75), "training_hours": rnd(8,60),
    "performance_rating": rnd(2.5,4.8), "absenteeism_rate": rnd(1,8),
    "payroll_cost": ri(500000,15000000), "cost_per_hire": ri(20000,150000),
    "offer_acceptance_rate": rnd(65,95), "productivity_index": rnd(70,110),
} for i in range(N)])

# 13. manufacturing (v1.1 Task 5 — closes the "columns-only" tier gap)
lines = [f"Line-{k}" for k in range(1, 7)]
machines = [f"M-{k:03d}" for k in range(1, 25)]
shifts = ["Day", "Afternoon", "Night"]
save("manufacturing_data.csv", [{
    "date": DS[i], "production_line": ch(lines), "machine": ch(machines), "shift": ch(shifts),
    "oee": rnd(60, 92), "machine_availability": rnd(70, 99), "machine_performance": rnd(75, 100),
    "quality_rate": rnd(90, 100), "production_yield": rnd(85, 99), "scrap_rate": rnd(0.2, 5),
    "defect_rate": rnd(0.1, 4), "rework_rate": rnd(0.2, 6), "production_cycle_time": rnd(1.5, 25),
    "production_throughput": ri(500, 8000), "machine_utilization": rnd(55, 97),
    "line_utilization": rnd(60, 96), "capacity_utilization": rnd(55, 95),
    "unplanned_downtime": rnd(0, 18), "machine_mtbf": rnd(150, 3000), "machine_mttr": rnd(0.5, 20),
    "production_schedule_adherence": rnd(70, 99), "production_attainment": rnd(75, 105),
    "wip_inventory_turns": rnd(2, 20), "first_pass_yield": rnd(82, 99),
    "changeover_time": rnd(10, 120),
} for i in range(N)])

# 14. logistics (v1.1 Task 5)
carriers = [f"Carrier_{k}" for k in range(1, 15)]
routes = [f"Route_{k:02d}" for k in range(1, 30)]
zones = [f"Zone_{k:02d}" for k in range(1, 20)]
save("logistics_data.csv", [{
    "date": DS[i], "carrier": ch(carriers), "route": ch(routes), "delivery_zone": ch(zones),
    "shipment_on_time_rate": rnd(78, 99), "delivery_success_rate": rnd(82, 99.5),
    "vehicle_utilization_rate": rnd(55, 96), "route_efficiency": rnd(70, 98),
    "shipment_volume": ri(200, 15000), "freight_spend": ri(20000, 900000),
    "cost_per_shipment": rnd(5, 250), "transit_time": rnd(0.5, 8), "average_delivery_time": rnd(2, 96),
    "hub_utilization": rnd(50, 97), "dock_throughput": ri(20, 400),
    "carrier_performance_score": rnd(55, 98), "damage_rate": rnd(0.1, 4),
    "shipment_loss_rate": rnd(0.01, 1.5), "return_rate": rnd(1, 15),
    "goods_turnover_rate": rnd(2, 25), "perfect_delivery_rate": rnd(70, 98),
    "load_fill_rate": rnd(55, 98), "pickup_to_delivery_time": rnd(4, 120),
} for i in range(N)])

# 15. saas (v1.1 Task 5)
plans = ["Starter", "Pro", "Business", "Enterprise"]
segs_saas = ["Self-Serve", "SMB", "Mid-Market", "Enterprise"]
channels = ["PLG", "Outbound Sales", "Inbound Marketing", "Partner", "Referral"]
save("saas_data.csv", [{
    "date": DS[i], "subscription_plan": ch(plans), "customer_segment": ch(segs_saas),
    "acquisition_channel": ch(channels),
    "mrr": (m := ri(80000, 1200000)), "arr": m * 12,
    "bookings": round(m * rnd(0.05, 0.18)), "billings": round(m * rnd(0.9, 1.3)),
    "acv": ri(3000, 90000), "tcv": ri(3000, 220000),
    "saas_cac": ri(300, 9000), "saas_ltv": ri(9000, 120000),
    "cac_payback_period": rnd(4, 30), "nrr": rnd(85, 130), "grr": rnd(78, 98),
    "logo_churn_rate": rnd(0.5, 6), "revenue_churn_rate": rnd(0.5, 7),
    "expansion_mrr": ri(2000, 90000), "contraction_mrr": ri(500, 40000),
    "renewal_rate": rnd(75, 98), "trial_conversion_rate": rnd(5, 35),
    "activation_rate": rnd(25, 80), "feature_adoption_rate": rnd(20, 90),
    "dau": ri(200, 20000), "wau": ri(500, 45000), "mau": ri(1000, 90000),
    "product_stickiness": rnd(10, 60), "active_customers": ri(50, 6000),
    "support_resolution_time": rnd(0.5, 30),
} for i in range(N)])

print("\nDone. All 15 synthetic datasets written to", OUT)
