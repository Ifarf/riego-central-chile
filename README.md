# Irrigation planning for central Chile

A Python project to estimate crop water requirements in central Chile (O'Higgins and Maule regions), built step by step from the FAO-56 methodology and validated with data from a real INIA weather station in Curicó.

**Live app:** [irrigation-chile.streamlit.app](https://irrigation-chile.streamlit.app)

Data cover three consecutive agricultural seasons (July to June): **2023-2024, 2024-2025 and 2025-2026**, plus 36 seasons (1990-2026) of model data for the megadrought analysis.

## How to run

```bash
pip install -r requirements.txt
python3 test_et0.py                    # checks the FAO-56 calculation
python3 calcular_et0.py                # Stage 1: Open-Meteo model data
python3 calcular_et0_inia.py           # Stage 1b: INIA station (run after Stage 1 to include the comparison)
python3 calcular_etc.py                # Stage 2: crop ETc
python3 calcular_riego.py              # Stage 3: drip irrigation schedule
python3 calcular_balance_historico.py  # Stage 4: 36 seasons and the megadrought
python3 calcular_balance_diario.py     # Stage 6: daily soil water balance and irrigation calendar
python3 planificar_semana.py           # Stage 7: irrigation plan for the next 7 days (needs internet)
python3 comparar_estaciones.py         # Stage 8: the same orchard at eight INIA stations
python3 -m streamlit run app.py        # Stage 5: interactive web app
```

The seasons used by every script are set in `config.py`. To add a new season, download the station data from [agrometeorologia.cl](https://agrometeorologia.cl) into `datos_inia/`, add the season to `TEMPORADAS_INIA` and run the scripts again.

## Stage 1: Reference evapotranspiration (ET0)

`calcular_et0.py` downloads hourly temperature, relative humidity, wind speed and solar radiation for Curicó from the [Open-Meteo Historical Weather API](https://open-meteo.com/), aggregates them into daily values and calculates daily reference evapotranspiration with the **FAO-56 Penman-Monteith** equation (`et0_fao56.py`, with each function linked to its equation number in the manual).

| Season | ET0 | Rainfall |
|---|---|---|
| 2023-2024 | 1,213 mm | 1,441 mm |
| 2024-2025 | 1,285 mm | 586 mm |
| 2025-2026 | 1,214 mm | 676 mm |

My calculation differs from Open-Meteo's own ET0 estimate by 0.18 mm/day on average.

### Validation

`test_et0.py` reproduces **Example 18 of FAO-56** (Brussels, 6 July). The script returns 3.88 mm/day, against the 3.9 mm/day published in the manual.

## Stage 1b: ET0 from a real INIA weather station

`calcular_et0_inia.py` uses daily data from the **San Jorge Los Niches** station (Curicó, lat -35.09, lon -71.12, 310 m, wind measured at 2 m), downloaded from INIA's agrometeorological network. The CSV files are in `datos_inia/`. The script calculates daily ET0 with the same FAO-56 functions, compares it with the ET0 that INIA publishes for the same station, and compares the station with the Open-Meteo model.

### Results

| Season | Station ET0 (my calculation) | Station rainfall | Mean wind | Correlation with INIA ET0 | Mean absolute difference |
|---|---|---|---|---|---|
| 2023-2024 | 803 mm | 1,420 mm | 0.32 m/s | 0.997 | 0.07 mm/day |
| 2024-2025 | 870 mm | 632 mm | 0.33 m/s | 0.999 | 0.05 mm/day |
| 2025-2026 | 876 mm | 540 mm | 0.35 m/s | 0.999 | 0.05 mm/day |

- **My ET0 vs. INIA's ET0:** over 1,072 days with data, correlation 0.998 and mean absolute difference 0.05 mm/day. The calculation reproduces INIA's values.
- **Rainfall:** 2023-2024 was an exceptionally wet season. The next two seasons received less than half of that rainfall.
- **Station vs. model:** the model matched the station's rainfall closely in 2023-2024 (1,441 vs. 1,420 mm) but less well in the dry seasons (586 vs. 632 mm and 676 vs. 540 mm). The model gives about 40-50% more ET0 than the station in every season.
- **Why the difference in ET0:** wind. The station's mean wind speed is very low (0.32-0.35 m/s) in all three seasons, much lower than the model's. With the 2023-2024 station data and a constant 2 m/s wind, seasonal ET0 would be about 1,126 mm. Because the low wind is consistent across three years, it is more likely a feature of the site (a sheltered location) than a one-off sensor fault, but this has not been verified.

![ET0 calculated vs INIA](resultados/inia_dispersion_et0.png)

![Station vs model](resultados/inia_vs_open_meteo_mensual.png)

## Stage 2: Crop evapotranspiration (ETc)

`calcular_etc.py` calculates daily crop evapotranspiration for five crops common in central Chile, using **ETc = Kc × ET0** (FAO-56, equation 56) and the station ET0 from Stage 1b, for each season.

- `kc_fao56.py` builds the FAO-56 crop coefficient curve: constant Kc ini, linear rise to Kc mid, constant Kc mid, linear decline to Kc end. Outside the growing season (winter dormancy or before sowing) Kc is set to 0.
- `kc_cultivos.csv` holds the Kc values, start dates and stage lengths for each crop, with the source of each value. It can be edited to test other dates or coefficients.

| Crop | Kc ini / mid / end | Start (Curicó) | Source of Kc |
|---|---|---|---|
| Cherry | 0.50 / 1.20 / 0.95 | Budbreak 1 Sep | FAO-56 Table 12: apples, cherries, pears, active ground cover, killing frost |
| Apple | 0.50 / 1.20 / 0.95 | Budbreak 20 Sep | Same as cherry |
| Walnut | 0.50 / 1.10 / 0.65 | Budbreak 1 Oct | FAO-56 Table 12: walnut orchard |
| Blueberry | 0.30 / 1.05 / 0.50 | Budbreak 15 Aug | FAO-56 Table 12: berries (bushes). FAO-56 has no blueberry-specific values |
| Maize (grain) | 0.30 / 1.20 / 0.35 | Sowing 15 Oct | FAO-56 Table 12: maize, field (grain) |

Stage lengths come from FAO-56 Table 11 (deciduous orchard, walnuts and maize grain), shifted to Southern Hemisphere dates for Curicó. FAO-56 has no stage lengths for blueberry, so those are my own assumption.

### Results: seasonal ETc (mm)

| Crop | 2023-2024 | 2024-2025 | 2025-2026 |
|---|---|---|---|
| Cherry | 768 | 847 | 847 |
| Apple | 738 | 807 | 803 |
| Walnut | 647 | 720 | 723 |
| Blueberry | 654 | 723 | 729 |
| Maize | 478 | 536 | 526 |

Most of the rain falls at the start of the season (August–October) or after harvest, while peak demand is in December–February with almost no rain. These ETc values inherit the low ET0 of the station; with Open-Meteo ET0 they would be considerably higher.

![Kc curves](resultados/etc_curvas_kc.png)

![ETc by crop and season](resultados/etc_temporada_por_cultivo.png)

### Limitations

- Tabulated Kc mid and Kc end values were not yet adjusted for local wind and humidity (FAO-56, equation 62).
- Dates and stage lengths are typical values, not measured phenology from a specific orchard.

## Stage 3: Drip irrigation scheduling

`calcular_riego.py` turns crop water demand into an irrigation schedule, month by month and season by season:

1. **Effective rainfall (Pe)** with the USDA Soil Conservation Service method used in FAO's CROPWAT: Pe = P × (125 − 0.2 P) / 125 for P ≤ 250 mm/month, and Pe = 125 + 0.1 P above that. Pe is capped at the month's ETc.
2. **Net irrigation requirement** = ETc − Pe.
3. **Gross irrigation requirement** = net / system efficiency (0.90 for drip).
4. **Volume**: 1 mm = 10 m³/ha.
5. **Irrigation time**: application rate (mm/h) = emitters × flow (L/h) / area per plant (m²); hours per day = gross mm/day / application rate.

The irrigation system for each crop (plant spacing, emitters per plant, emitter flow, efficiency) is in `riego_goteo.csv`. These are typical assumptions for central Chile, not data from a specific field.

| Crop | Spacing | Emitters |
|---|---|---|
| Cherry | 4.5 × 2.5 m | 6 × 2 L/h per tree |
| Apple | 4.0 × 1.5 m | 3 × 2 L/h per tree |
| Walnut | 7.0 × 5.0 m | 14 × 2 L/h per tree |
| Blueberry | 3.0 × 0.8 m | 4 × 1 L/h per plant |
| Maize | 0.75 m rows | drip tape, 1 L/h every 0.2 m |

### Results: gross irrigation (m³/ha) and hours per day in the peak month

| Crop | 2023-2024 | 2024-2025 | 2025-2026 |
|---|---|---|---|
| Cherry | 6,321 (5.6 h) | 8,185 (6.2 h) | 7,329 (5.7 h) |
| Apple | 6,048 (5.9 h) | 7,761 (6.6 h) | 6,851 (6.1 h) |
| Walnut | 5,706 (6.8 h) | 7,377 (7.6 h) | 6,616 (7.0 h) |
| Blueberry | 5,390 (3.1 h) | 7,141 (3.5 h) | 6,501 (3.2 h) |
| Maize | 4,635 (0.9 h) | 5,514 (1.0 h) | 5,378 (0.9 h) |

### What this shows

- **2024-2025 needed the most irrigation**, about 30% more than the wet 2023-2024 season for cherry.
- **Timing matters more than total rainfall.** 2025-2026 was the driest season at the station (540 mm), yet it needed less irrigation than 2024-2025 (632 mm). In 2025-2026 more rain fell while crops were active: in September and October 2025, and 101 mm in a single day in March 2026.
- **Irrigation time depends as much on the system as on the crop.** Maize drip tape applies 6.7 mm/h and needs about an hour a day, while the walnut system applies 0.8 mm/h and needs about 7 hours.

![Irrigation hours per day](resultados/riego_horas_dia.png)

![Seasonal irrigation volume](resultados/riego_volumen_temporada.png)

### Limitations

- Monthly time step: rain that falls in a few large events is spread over the whole month.
- No soil water storage: each month is calculated on its own. Stage 6 tests this with a daily soil water balance and finds that, under drip, the monthly method gives the crop credit for more rain than the wetted soil can actually hold.
- System data are assumptions and should be replaced with real design values for a specific field.

## Stage 4: 36 seasons and the central Chile megadrought

`calcular_balance_historico.py` repeats the Stage 2 and 3 calculations for 36 seasons (1990-1991 to 2025-2026) at the coordinates of the INIA Los Niches station, using daily rainfall and ET0 from Open-Meteo (saved in `datos_open_meteo/`). It compares the 20 seasons before 2010 with the 16 seasons of the megadrought, which began in 2010.

INIA does not have a 36-year record for this station, so this stage uses the model. As shown in Stage 1b, the model gives higher ET0 than the station, so absolute irrigation volumes here are higher than in Stage 3. The focus is the comparison between periods.

| Average per season | Before 2010 | Megadrought | Change |
|---|---|---|---|
| Rainfall | 1,071 mm | 837 mm | −21.8% |
| ET0 | 1,278 mm | 1,280 mm | +0.2% |
| Cherry irrigation | 10,853 m³/ha | 11,200 m³/ha | +3.2% |
| Apple irrigation | 10,320 m³/ha | 10,695 m³/ha | +3.6% |
| Walnut irrigation | 9,451 m³/ha | 9,742 m³/ha | +3.1% |
| Blueberry irrigation | 9,104 m³/ha | 9,370 m³/ha | +2.9% |
| Maize irrigation | 6,844 m³/ha | 7,092 m³/ha | +3.6% |

Driest season: 1998-1999 (420 mm). Wettest season: 2023-2024 (1,607 mm).

### What this shows

- Rainfall fell by about a fifth during the megadrought, while ET0 stayed practically the same.
- Crop irrigation needs rose only about 3-4%. Most rain falls in winter, when deciduous crops are dormant and demand is low, so less winter rain barely changes the summer irrigation requirement in this model.
- The main impact of the megadrought on irrigated agriculture is therefore on **water supply** (less water stored in soils, reservoirs, snowpack and rivers for the summer), not on crop demand. Supply is not modelled here.

![Rainfall by season](resultados/historico_lluvia_temporadas.png)

![Irrigation by season](resultados/historico_riego_cultivos.png)

### Limitations

- Model data (Open-Meteo), not station records.
- Same monthly method as Stage 3, with no soil water carried over between months: winter rain that recharges the soil is not credited, which is also why demand barely responds to winter rainfall.
- Crop dates and irrigation systems are the same every season.

## Stage 5: Interactive web app

`app.py` is a [Streamlit](https://streamlit.io) app that puts Stages 2 and 3 in a browser. It is published at **[irrigation-chile.streamlit.app](https://irrigation-chile.streamlit.app)**. The user chooses:

- the crop (cherry, apple, walnut, blueberry or maize);
- the weather data: the INIA station (2023-2024, 2024-2025 or 2025-2026) or any season from 1990 to 2025 (Open-Meteo);
- the start date of the season (budbreak or sowing);
- the drip system: row and plant spacing, emitters per plant, emitter flow and efficiency.

The app shows the Kc curve, the monthly water balance (ETc, effective rain and gross irrigation), the irrigation hours per day and the full monthly schedule. The *Daily schedule* tab adds the Stage 6 soil water balance: the user picks the soil type and the irrigation threshold and gets the calendar of irrigations. The *Next 7 days* tab adds the Stage 7 plan with the weather forecast. It uses the same functions as the command-line scripts.

## Stage 6: Daily soil water balance and irrigation calendar

Stage 3 answers *how much* water a month needs. A farmer also needs to know *when* to irrigate. `calcular_balance_diario.py` follows the water in the root zone day by day with the FAO-56 soil water balance (chapter 8, Eq. 85):

- **Soil** (`suelos_fao56.csv`): water held at field capacity and wilting point, midpoints of FAO-56 Table 19. Default: loam (`SUELO_POR_DEFECTO` in `config.py`).
- **Roots** (`suelo_raiz.csv`): rooting depth (the low end of FAO-56 Table 22, because drip keeps roots shallow) and the depletion fraction *p*, adjusted each day for ETc.
- **Drip**: only part of the soil is wetted by the emitters (assumed 35-70% depending on the crop), so the water the roots can use is total available water (TAW) × wetted fraction.
- **Rule**: the soil starts at field capacity on 1 July. During the season, the field is irrigated when half of the readily available water (RAW) has been used, and each irrigation refills the soil to field capacity. Rain lighter than 20% of the day's ET0 is ignored, and rain beyond what the soil can hold is lost to deep percolation.

The result is a calendar: the date of each irrigation, net and gross millimetres, and hours of drip.

### Results: loam soil, INIA station

| Crop | Season | Irrigations | First irrigation | Daily balance (m³/ha) | Monthly method, Stage 3 (m³/ha) | Difference |
|---|---|---|---|---|---|---|
| Cherry | 2023-2024 | 44 | 7 Oct | 7,790 | 6,321 | +23% |
| Cherry | 2024-2025 | 51 | 17 Oct | 8,764 | 8,185 | +7% |
| Cherry | 2025-2026 | 49 | 17 Oct | 8,471 | 7,329 | +16% |
| Apple | 2025-2026 | 46 | 20 Oct | 7,914 | 6,851 | +16% |
| Walnut | 2025-2026 | 30 | 24 Oct | 7,448 | 6,616 | +13% |
| Blueberry | 2025-2026 | 52 | 14 Oct | 7,346 | 6,501 | +13% |
| Maize | 2025-2026 | 18 | 14 Nov | 5,507 | 5,378 | +2% |

No season ends with days of water stress under this rule.

![Daily soil water balance, cherry](resultados/diario_balance_suelo.png)

![Daily balance vs monthly method](resultados/diario_vs_mensual.png)

### What this shows

- **Winter rain carries the orchard into spring.** The first irrigation of cherry falls in October, not in September, because the soil is still full from winter.
- **The monthly method credits too much spring rain.** In 2025-2026 the monthly method counts 188 mm of effective rain for cherry. With the daily balance, the crop only uses about 85 mm: the drip-wetted soil holds about 52 mm, so most of a large storm drains below the roots. The difference is largest in wet springs (2023-2024) and smallest in dry ones (2024-2025).
- **Soil type changes the frequency more than the volume.** For cherry in 2025-2026, a sandy soil needs 74 irrigations and a clay soil 46, but the seasonal volume changes by only about 4%.
- **Long irrigations.** Refilling half of the readily available water takes up to about 22 hours for cherry. In practice this is split into daily pulses; the calendar shows the water to apply between two dates.

### Limitations

- The wetted fraction is an assumption, and applying it to rain is conservative: rain wets the whole surface, and some roots grow outside the wetted bulbs.
- Soil and root values are textbook averages, not measurements. A soil analysis and the real rooting depth of the orchard should replace them.
- No runoff, capillary rise or water table.
- The irrigation rule (refill at 50% of RAW) is one choice among many. The app lets the user change it.

## Stage 7: Irrigation plan for the next 7 days

Stages 1 to 6 look at past seasons. Stage 7 answers the question a farmer asks every morning: *do I irrigate today, and if not, when?*

`pronostico.py` and `planificar_semana.py`:

1. Download the last 30 days and the 7-day forecast of daily ET0 and rainfall from the [Open-Meteo forecast API](https://open-meteo.com/en/docs) at the INIA Los Niches station coordinates.
2. **Correct the model ET0 with the station.** Stage 1b showed that the model gives more ET0 than the INIA station. The forecast ET0 is multiplied by a factor for each month: station ET0 / model ET0, calculated from the seasons with data from both (Stages 1b and 4). Rainfall is not corrected, because model and station agreed in Stage 1b. The factors range from 0.53 (May) to 0.76 (November), 0.71 in December: the model gives 25-45% more ET0 than the station. A likely cause is wind: the station measures 0.3-0.35 m/s on average, a very sheltered site, and the model cannot see that.
3. **Start from the last irrigation.** The user enters the date of the last irrigation, when the soil was refilled to field capacity. From there, the Stage 6 soil water balance runs with the weather of the past days and then with the forecast.
4. **Apply the Stage 6 rule, with one addition:** if rain is likely tomorrow (60% or more), would refill at least half of the water used, and the soil can wait one more day without going past the readily available water, the irrigation is postponed, so the soil has room to store that rain instead of losing it below the roots.

The result is a plan for the week: which day to irrigate, how many hours, and which days to wait. In the app it is the *Next 7 days* tab; the command-line script prints the plan for the five crops and saves it to `resultados/pronostico_plan_7_dias.csv`.

### Limitations

- The plan is only as good as the forecast, and forecasts beyond 3-4 days are uncertain. It should be checked every day.
- The correction factors come from three seasons at one station and are applied to a forecast model, not to the archive model they were calculated with.
- The last-irrigation date assumes that each irrigation refilled the soil. Soil moisture sensors would give the real starting point.

## Stage 8: Eight INIA stations in O'Higgins and Maule

Stages 1 to 7 use one station. `comparar_estaciones.py` repeats the calculation at eight INIA stations of the irrigated central valley, four in O'Higgins and four in Maule, from north to south (coordinates and altitudes from the Dirección Meteorológica de Chile station records, in `estaciones.csv`):

| Station | Comuna | Region | Lat | Lon | Altitude |
|---|---|---|---|---|---|
| Rayentué | Rengo | O'Higgins | -34.322 | -70.834 | 376 m |
| Liceo Juan Buchanan | Peumo | O'Higgins | -34.397 | -71.165 | 185 m |
| El Tambo | San Vicente | O'Higgins | -34.471 | -70.987 | 250 m |
| Peor es Nada | Chimbarongo | O'Higgins | -34.783 | -71.043 | 46 m |
| San Jorge Los Niches | Curicó | Maule | -35.092 | -71.121 | 310 m |
| San Clemente | San Clemente | Maule | -35.531 | -71.479 | 221 m |
| Santa Amada | Linares | Maule | -35.761 | -71.574 | 150 m |
| Miraflores | Longaví | Maule | -35.818 | -71.775 | 124 m |

**ET0 validation.** My FAO-56 ET0 matches the ET0 published by INIA at all eight stations: r = 0.998 to 1.000, mean absolute error 0.03 to 0.05 mm/day.

**Cherry, season 2025-2026, loam soil:**

| Station | ET0 | Rain | Mean wind | Irrigation, monthly method | Irrigation, daily soil balance |
|---|---|---|---|---|---|
| Rayentué | 1,053 mm | 140 mm | 0.68 m/s | 10,522 m³/ha | 10,593 m³/ha |
| Liceo Juan Buchanan | 1,073 mm | 261 mm | 0.71 m/s | 9,608 m³/ha | 9,990 m³/ha |
| El Tambo | 1,183 mm | 255 mm | 1.36 m/s | 10,619 m³/ha | 10,928 m³/ha |
| Peor es Nada | 990 mm | 315 mm | 0.85 m/s | 8,654 m³/ha | 9,542 m³/ha |
| San Jorge Los Niches | 876 mm | 540 mm | 0.35 m/s | 7,330 m³/ha | 8,472 m³/ha |
| San Clemente | 1,010 mm | 379 mm | 0.71 m/s | 9,677 m³/ha | 10,094 m³/ha |
| Santa Amada | 820 mm | 391 mm | 0.30 m/s | 6,775 m³/ha | 7,535 m³/ha |
| Miraflores | 1,128 mm | 392 mm | 1.22 m/s | 10,463 m³/ha | 10,902 m³/ha |

![Eight INIA stations](resultados/estaciones_comparacion.png)

### What this shows

- **O'Higgins is drier.** In 2025-2026 the four O'Higgins stations received 140 to 315 mm of rain, against 379 to 540 mm in Maule. All four need between 9,500 and 11,000 m³/ha for the same cherry orchard.
- **Within a region, wind and site matter more than latitude.** Santa Amada and Miraflores are about 20 km apart, yet the same orchard needs about 45% more water at Miraflores. Miraflores and El Tambo record the most wind (1.2–1.4 m/s) and the highest ET0. Stations with very little wind, like Santa Amada and Los Niches, are probably sheltered, so their ET0 can be lower than in an open orchard nearby.
- **The ranking is stable.** Santa Amada and Los Niches need the least water in all three seasons, and El Tambo and Miraflores the most.
- **Use the closest station, and check where it sits.** A difference of more than 3,000 m³/ha is too large to ignore when sizing a well, a pond or a water-rights purchase. The app lets the user pick the station.

In the app, the *Next 7 days* plan uses the selected station's coordinates. The ET0 correction factor is calculated for each station: from the saved Open-Meteo series for Los Niches, and by downloading the model at the station's coordinates for the other seven.

## Data source

Weather data: **Red Agrometeorológica de INIA** ([agrometeorologia.cl](https://agrometeorologia.cl)), stations Rayentué, Liceo Juan Buchanan, El Tambo, Peor es Nada, San Jorge Los Niches, San Clemente, Santa Amada and Miraflores, a collaboration between INIA and the institutions that hold agreements with INIA. Model data: [Open-Meteo](https://open-meteo.com/).

![Red Agrometeorológica INIA](https://agrometeorologia.cl/assets/img/agrometeorologia-logo.png)

## Roadmap

- [x] Stage 1: daily ET0 with FAO-56
- [x] Stage 1b: validation with a real INIA station (three seasons)
- [x] Stage 2: crop evapotranspiration (ETc) for cherry, walnut, blueberry, apple and maize
- [x] Stage 3: drip irrigation scheduling (hours per day)
- [x] Stage 4: multi-year water balance during the central Chile megadrought
- [x] Stage 5: interactive app with Streamlit
- [x] Stage 6: daily soil water balance and irrigation calendar
- [x] Stage 7: 7-day irrigation plan with a weather forecast
- [x] Stage 8: eight INIA stations in O'Higgins and Maule

## Reference

Allen, R.G., Pereira, L.S., Raes, D., Smith, M. (1998). *Crop evapotranspiration: Guidelines for computing crop water requirements*. FAO Irrigation and Drainage Paper 56. Rome: FAO.

## Author

Ignacia Farias Farias, Agronomist (Universidad Católica del Maule).
