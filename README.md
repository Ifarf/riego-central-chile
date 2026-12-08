# Irrigation planning for central Chile

A Python project to estimate crop water requirements in central Chile (O'Higgins and Maule regions), built step by step from the FAO-56 methodology.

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
python test_et0.py           # checks the calculation
python calcular_et0.py       # Stage 1: Open-Meteo data
python calcular_et0_inia.py  # Stage 1b: INIA station (run after Stage 1 to include the comparison)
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

## Roadmap

- [x] Stage 1: daily ET0 with FAO-56
- [x] Stage 1b: validation with a real INIA station
- [ ] Stage 2: crop evapotranspiration (ETc) for cherry, walnut, blueberry, apple and maize
- [ ] Stage 3: drip irrigation scheduling (hours per sector)
- [ ] Stage 4: multi-year water balance during the central Chile megadrought
- [ ] Stage 5: interactive app with Streamlit

## Reference

Allen, R.G., Pereira, L.S., Raes, D., Smith, M. (1998). *Crop evapotranspiration: Guidelines for computing crop water requirements*. FAO Irrigation and Drainage Paper 56. Rome: FAO.

## Author

Ignacia Farias Farias, Agronomist (Universidad Católica del Maule).
