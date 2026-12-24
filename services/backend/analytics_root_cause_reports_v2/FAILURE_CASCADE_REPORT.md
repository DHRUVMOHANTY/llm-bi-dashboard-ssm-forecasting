# Failure Cascade Report — Phase 71, Step 7

59 of 81 dashboards (73%) show a failure
cascading across more than one build stage (Headline -> Drivers -> Recommendation -> Forecast ->
Narrative). Average cascade depth: **3.3** stages.

| Dashboard | Chain (upstream -> downstream) | Depth |
|---|---|---|
| sem-app_data_hpc-medium | F018 -> F014 -> F011 -> F005 -> F004 | 5 |
| sem-app_data_mar-medium | F018 -> F014 -> F011 -> F005 -> F004 | 5 |
| sem-app_data_saa-medium | F018 -> F014 -> F011 -> F005 -> F019 | 5 |
| sem-hpcl-detailed | F020 -> F014 -> F011 -> F005 -> F019 | 5 |
| sem-hpcl51d-detailed | F020 -> F014 -> F011 -> F005 -> F019 | 5 |
| sem-olist-detailed | F012 -> F014 -> F011 -> F005 -> F019 | 5 |
| sem-olist-medium | F020 -> F007 -> F011 -> F005 -> F004 | 5 |
| sem-olist_indexe-medium | F020 -> F007 -> F011 -> F005 -> F004 | 5 |
| sem-olist_native-medium | F020 -> F007 -> F011 -> F005 -> F004 | 5 |
| sem-p51_ecom_ret-detailed | F020 -> F014 -> F011 -> F005 -> F019 | 5 |
| sem-p51_fuel_ret-detailed | F020 -> F007 -> F011 -> F005 -> F004 | 5 |
| sem-perfect_demo-detailed | F020 -> F007 -> F011 -> F005 -> F004 | 5 |
| sem-app_data_crm-medium | F020 -> F014 -> F011 -> F019 | 4 |
| sem-app_data_man-medium | F020 -> F014 -> F011 -> F004 | 4 |
| sem-chinook-detailed | F020 -> F003 -> F005 -> F004 | 4 |
| sem-p51_manufact-detailed | F020 -> F011 -> F005 -> F004 | 4 |
| sem-p51_saas-detailed | F020 -> F011 -> F005 -> F004 | 4 |
| sem-studioses-medium | F018 -> F014 -> F011 -> F004 | 4 |
| sem-supermarket-detailed | F020 -> F014 -> F011 -> F019 | 4 |
| sem-adventurewor-detailed | F020 -> F003 -> F008 | 3 |
| sem-adventurewor-medium | F020 -> F003 -> F008 | 3 |
| sem-app_data_aud-medium | F020 -> F003 -> F008 | 3 |
| sem-app_data_hr_-medium | F018 -> F005 -> F006 | 3 |
| sem-app_uploads_-detailed | F020 -> F005 -> F006 | 3 |
| sem-app_uploads_-medium | F020 -> F011 -> F004 | 3 |
| sem-biz-detailed | F018 -> F011 -> F004 | 3 |
| sem-biz-medium | F018 -> F011 -> F004 | 3 |
| sem-chinook-medium | F020 -> F011 -> F005 | 3 |
| sem-cross-detailed | F018 -> F011 -> F004 | 3 |
| sem-cross-medium | F018 -> F011 -> F004 | 3 |
| sem-dvd_rental-detailed | F020 -> F003 -> F008 | 3 |
| sem-dvdrental-detailed | F020 -> F007 -> F011 | 3 |
| sem-dvdrental-medium | F020 -> F007 -> F011 | 3 |
| sem-formula1-detailed | F020 -> F003 -> F008 | 3 |
| sem-formula_1-detailed | F020 -> F003 -> F008 | 3 |
| sem-future_truck-detailed | F020 -> F005 -> F008 | 3 |
| sem-gate_traffic-detailed | F020 -> F003 -> F008 | 3 |
| sem-insurance_he-detailed | F020 -> F003 -> F008 | 3 |
| sem-logistics_ex-detailed | F020 -> F003 -> F008 | 3 |
| sem-northwind-detailed | F020 -> F003 -> F005 | 3 |
