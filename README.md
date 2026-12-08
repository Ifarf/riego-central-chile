# Irrigation planning for central Chile

A Python project to estimate crop water requirements in central Chile (O'Higgins and Maule regions), built step by step from the FAO-56 methodology.

**Live app:** [irrigation-chile.streamlit.app](https://irrigation-chile.streamlit.app)

## Stage 1: Reference evapotranspiration (ET0)

`calcular_et0.py` downloads one agricultural season (July–June) of weather data for Curicó, Maule Region, and calculates daily reference evapotranspiration with the **FAO-56 Penman-Monteith** equation.

What it does:
1. Downloads hourly temperature, relative humidity, wind speed and solar radiation from the [Open-Meteo Historical Weather API](https://open-meteo.com/).
2. Aggregates them into daily values (Tmax, Tmin, RHmax, RHmin, mean wind, total radiation).
3. Applies FAO-56 Penman-Monteith (`et0_fao56.py`), with each function linked to its equation number in the manual.
4. Compares the result with Open-Meteo's own ET0 estimate.
5. Saves a CSV table and two charts: daily ET0, and monthly ET0 vs. rainfall.

### Validation

`test_et0.py` reproduces **Example 18 of FAO-56** (Brussels, 6 July). The script returns 3.88 mm/day, against the 3.9 mm/day published in the manual.

### How to run

```bash
pip install -r requirements.txt
python3 test_et0.py           # checks the calculation
python3 calcular_et0.py       # Stage 1: Open-Meteo data
python3 calcular_et0_inia.py  # Stage 1b: INIA station (run after Stage 1 to include the comparison)
python3 calcular_etc.py       # Stage 2: crop ETc (run after Stage 1b)
python3 calcular_riego.py     # Stage 3: drip irrigation schedule (run after Stage 2)
python3 calcular_balance_historico.py  # Stage 4: 35 seasons, megadrought comparison
```

To use another location or season, change `LUGAR`, `LATITUD`, `LONGITUD`, `FECHA_INICIO` and `FECHA_FIN` at the top of `calcular_et0.py`.

### Notes and limitations

- Open-Meteo data come from a weather model (reanalysis), not from a physical station. Stage 1b compares them with a real INIA station.
- Soil heat flux (G) is assumed to be 0 at a daily time step, as FAO-56 recommends.

## Stage 1b: ET0 from a real INIA weather station

`calcular_et0_inia.py` uses daily data from the **San Jorge Los Niches** station (Curicó, lat -35.09, lon -71.12, 310 m, wind measured at 2 m), downloaded from INIA's agrometeorological network. The CSV files are in `datos_inia/`.

What it does:
1. Reads the station's daily temperature, relative humidity, solar radiation, wind speed and rainfall.
2. Calculates daily ET0 with the same FAO-56 functions.
3. Compares my result with the ET0 that INIA publishes for the same station.
4. Compares the station with the Open-Meteo model from Stage 1.

### Results (July 2023 – June 2024)

| | Station (INIA) | Open-Meteo model |
|---|---|---|
| Rainfall | 1,420 mm | 1,440 mm |
| ET0 (my FAO-56 calculation) | 803 mm | 1,213 mm |

- **My ET0 vs. INIA's ET0:** correlation 0.997, mean absolute difference 0.07 mm/day over 344 days. The calculation reproduces INIA's values.
- **Rainfall:** the model and the station agree closely for this season, which was unusually wet in Curicó.
- **ET0:** the station gives about one third less ET0 than the model. The main driver is wind: the station's mean wind speed over the season was 0.32 m/s, much lower than the model's. With the station data and a constant 2 m/s wind, seasonal ET0 would be about 1,126 mm. Whether the low wind reflects a sheltered site or a sensor issue is still to be checked.

![ET0 calculated vs INIA](resultados/inia_dispersion_et0.png)

![Station vs model](resultados/inia_vs_open_meteo_mensual.png)

### Data source

Weather data: **Red Agrometeorológica de INIA** ([agrometeorologia.cl](https://agrometeorologia.cl)), a collaboration between INIA and the institutions that hold agreements with INIA.

![Red Agrometeorológica INIA](https://agrometeorologia.cl/assets/img/agrometeorologia-logo.png)

## Stage 2: Crop evapotranspiration (ETc)

`calcular_etc.py` calculates daily crop evapotranspiration for five crops common in central Chile, using **ETc = Kc × ET0** (FAO-56, equation 56) and the station ET0 from Stage 1b.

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

### Results (2023-2024 season, INIA station ET0)

| Crop | Season | ETc (mm) | Rain during season (mm) |
|---|---|---|---|
| Cherry | 1 Sep – 27 Apr | 768 | 340 |
| Apple | 20 Sep – 16 May | 738 | 267 |
| Walnut | 1 Oct – 7 Apr | 647 | 183 |
| Blueberry | 15 Aug – 10 Apr | 654 | 758 |
| Maize | 15 Oct – 12 Mar | 478 | 150 |

Most of the rain falls at the start of the season (August–October), while peak demand is in December–February with almost no rain. These ETc values inherit the low ET0 of the station (see Stage 1b); with Open-Meteo ET0 they would be considerably higher.

![Kc curves](resultados/etc_curvas_kc.png)

![Monthly ETc by crop](resultados/etc_mensual_por_cultivo.png)

### Limitations

- Tabulated Kc mid and Kc end values were not yet adjusted for local wind and humidity (FAO-56, equation 62).
- Dates and stage lengths are typical values, not measured phenology from a specific orchard.

## Stage 3: Drip irrigation scheduling

`calcular_riego.py` turns crop water demand into an irrigation schedule, month by month:

1. **Effective rainfall (Pe)** with the USDA Soil Conservation Service method used in FAO's CROPWAT: Pe = P × (125 − 0.2 P) / 125 for P ≤ 250 mm/month, and Pe = 125 + 0.1 P above that. Pe is capped at the month's ETc.
2. **Net irrigation requirement** = ETc − Pe.
3. **Gross irrigation requirement** = net / system efficiency (0.90 for drip).
4. **Volume**: 1 mm = 10 m³/ha.
5. **Irrigation time**: application rate (mm/h) = emitters × flow (L/h) / area per plant (m²); hours per day = gross mm/day / application rate.

The irrigation system for each crop (plant spacing, emitters per plant, emitter flow, efficiency) is in `riego_goteo.csv`. These are typical assumptions for central Chile, not data from a specific field.

### Results (2023-2024 season, INIA station ET0)

| Crop | Spacing | Emitters | Gross irrigation (m³/ha) | Peak month (Jan) |
|---|---|---|---|---|
| Cherry | 4.5 × 2.5 m | 6 × 2 L/h per tree | 6,321 | 5.9 mm/day → 5.6 h/day |
| Apple | 4.0 × 1.5 m | 3 × 2 L/h per tree | 6,048 | 5.9 mm/day → 5.9 h/day |
| Walnut | 7.0 × 5.0 m | 14 × 2 L/h per tree | 5,706 | 5.4 mm/day → 6.8 h/day |
| Blueberry | 3.0 × 0.8 m | 4 × 1 L/h per plant | 5,390 | 5.2 mm/day → 3.1 h/day |
| Maize | 0.75 m rows | drip tape, 1 L/h every 0.2 m | 4,636 | 5.9 mm/day → 0.9 h/day |

Irrigation time depends as much on the system design as on crop demand: maize drip tape applies 6.7 mm/h, so it needs less than an hour a day, while the walnut system applies 0.8 mm/h and needs almost 7 hours.

![Irrigation hours per day](resultados/riego_horas_dia.png)

![Seasonal irrigation volume](resultados/riego_volumen_temporada.png)

### Limitations

- Monthly time step: rain that falls in a few large events is spread over the whole month.
- No soil water storage: winter and spring rain stored in the soil is not carried over to summer, so early-season needs may be overestimated.
- System data are assumptions and should be replaced with real design values for a specific field.

## Stage 4: 35 seasons and the central Chile megadrought

`calcular_balance_historico.py` repeats the Stage 2 and 3 calculations for 35 seasons (1990-1991 to 2024-2025) at the coordinates of the INIA Los Niches station, using daily rainfall and ET0 from Open-Meteo (saved in `datos_open_meteo/`). It compares the 20 seasons before 2010 with the 15 seasons of the megadrought, which began in 2010.

INIA does not have a 35-year record for this station, so this stage uses the model. As shown in Stage 1b, the model gives higher ET0 than the station, so absolute irrigation volumes here are higher than in Stage 3. The focus is the comparison between periods.

### Results

| Average per season | Before 2010 | Megadrought | Change |
|---|---|---|---|
| Rainfall | 1,071 mm | 838 mm | −21.8% |
| ET0 | 1,278 mm | 1,284 mm | +0.5% |
| Cherry irrigation | 10,853 m³/ha | 11,309 m³/ha | +4.2% |
| Apple irrigation | 10,320 m³/ha | 10,809 m³/ha | +4.7% |
| Walnut irrigation | 9,451 m³/ha | 9,809 m³/ha | +3.8% |
| Blueberry irrigation | 9,104 m³/ha | 9,422 m³/ha | +3.5% |
| Maize irrigation | 6,844 m³/ha | 7,094 m³/ha | +3.7% |

Driest season: 1998-1999 (420 mm). Wettest season: 2023-2024 (1,607 mm).

### What this shows

- Rainfall fell by about a fifth during the megadrought, while ET0 stayed practically the same.
- Crop irrigation needs rose only about 4%. Most rain falls in winter, when deciduous crops are dormant and demand is low, so less winter rain barely changes the summer irrigation requirement in this model.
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
- the weather data: the INIA station (2023-2024) or any season from 1990 to 2024 (Open-Meteo);
- the start date of the season (budbreak or sowing);
- the drip system: row and plant spacing, emitters per plant, emitter flow and efficiency.

The app shows the Kc curve, the monthly water balance (ETc, effective rain and gross irrigation), the irrigation hours per day and the full monthly schedule. It uses the same functions as the command-line scripts.

To run it locally:

```bash
pip install -r requirements.txt
python3 -m streamlit run app.py
```

## Roadmap

- [x] Stage 1: daily ET0 with FAO-56
- [x] Stage 1b: validation with a real INIA station
- [x] Stage 2: crop evapotranspiration (ETc) for cherry, walnut, blueberry, apple and maize
- [x] Stage 3: drip irrigation scheduling (hours per day)
- [x] Stage 4: multi-year water balance during the central Chile megadrought
- [x] Stage 5: interactive app with Streamlit

## Reference

Allen, R.G., Pereira, L.S., Raes, D., Smith, M. (1998). *Crop evapotranspiration: Guidelines for computing crop water requirements*. FAO Irrigation and Drainage Paper 56. Rome: FAO.

## Author

Ignacia Farias Farias, Agronomist (Universidad Católica del Maule).
