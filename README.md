# Drought, crop output and food prices in Mexico

Replication code and processed data.

## How to run

`python replicate.py` (Python 3 with numpy, pandas and scipy; about 3 minutes). It reads `data/`, reproduces the estimates of Tables 2 to 7 and Sections 4.1 to 4.4, prints them and writes `output/estimates.csv`. The column `item` says where each estimate is used. Coefficients, standard errors and t-statistics match the paper. Bootstrap p-values depend on the random draws and can differ by about 0.01 in Tables 2 to 4. Three sets of results are not computed here: the p-values with 9,999 replications and the joint-interaction regression mentioned in Section 4.2, the bootstrap interval of the price-to-output ratio in Section 4.3, and the comparison with SNIIM arrivals in Section 3.5, whose inputs and results are in `data/`.

## Contents

| Path | Content |
|---|---|
| `est_functions.py` | Fixed-effect absorption, restricted wild cluster bootstrap, Driscoll-Kraay errors, local projections |
| `replicate.py` | All specifications |
| `code_build/` | Original scripts (comments in Spanish) that download the sources and build the processed data. The INEGI population query needs a free INEGI token in a local `.env` file, which is not included |
| `output/estimates.csv` | Output of the last run |

## Data files (`data/`)

| File | Content |
|---|---|
| `price_panel_43_items.csv.gz` | City x item x month, 2003 to July 2024. `pi`: monthly log change of the INEGI fortnightly index, in percentage points, with no outlier treatment (the baseline drops `abs(pi) > 50`). `drought_local`, `drought_supply` (own state excluded) and `drought_supply_full`: severity from 0 to 5. `supply_D2`: weighted share of municipalities in D2 or worse. `temp`, `temp2`: standardized supply-region temperature anomaly and its square. `rain_deficit_6m`: six-month mean of the standardized rainfall deficit of the state. `producing_state`: 1 if the state's share of national output exceeds its share of population |
| `items.csv` | The 43 items: irrigation share, import share (2018-2024, percent) and source crops |
| `concordance_siap_cpi.csv` | Concordance between SIAP crops and livestock products and CPI items (65 items) |
| `production_weights.csv.gz` | Municipal weights by item, 2015-2024 average |
| `cities.csv` | CPI cities and their municipalities |
| `quantities_state_cycle_regime.csv` | State x year x cycle x water regime, 2010-2024 (Riego: irrigated; Temporal: rain-fed) |
| `crop_year_panel.csv` | Crop x year panel of Section 4.3 |
| `matched_model_index.csv.gz` | Matched-model index built from INEGI average prices, 286 items, September 2018 to August 2026 |
| `city_month_shocks.csv.gz`, `placebo_fortnightly_index.csv.gz`, `national_non_agricultural_inflation.csv` | Inputs of the placebos and of the national regressions |
| `fao_trade_mexico.txt`, `import_shares.csv` | Imports and exports of Mexico by crop (FAOSTAT) and import shares |
| `sniim_arrivals_2015_2024.txt`, `sniim_validation.csv` | Wholesale arrivals by state of origin (SNIIM; state codes of INEGI, 33 = imports, 34 = national, 35 = not specified) and their comparison with the production weights |

Sources: CONAGUA (Monitor de Sequía de México; state temperature and rainfall), SIAP (agricultural and livestock closes), INEGI (CPI and average prices), FAO (FAOSTAT) and Secretaría de Economía (SNIIM). The processed data are derived from these public sources and remain subject to their terms of use.
