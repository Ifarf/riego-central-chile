"""
Etapa 7: plan de riego de los próximos 7 días para los cinco cultivos.

Qué hace:
  1. Descarga de Open-Meteo el clima de los últimos 30 días y el pronóstico de 7 días
     en las coordenadas de la estación INIA Los Niches.
  2. Corrige la ET0 del modelo con el factor de cada mes (estación INIA / modelo),
     calculado con los datos de las etapas 1b y 4.
  3. Desde el último riego, avanza el balance hídrico diario del suelo (etapa 6) y
     dice qué día de la semana regar y cuántas horas.

Antes de correrlo, cambia DIAS_DESDE_ULTIMO_RIEGO si quieres (por defecto: hace 3 días).
Necesita internet y los archivos de las etapas 1b y 4
(resultados/inia_et0_diaria.csv y la carpeta datos_open_meteo/).

Ejecutar con:  python3 planificar_semana.py
"""

import pandas as pd

from calcular_riego import intensidad_aplicacion
from balance_suelo import agua_total_disponible
from config import (ARCHIVO_HISTORICO, CARPETA_RESULTADOS, LATITUD_ESTACION,
                    LONGITUD_ESTACION, SUELO_POR_DEFECTO, temporada_de)
from kc_fao56 import curva_kc
from pronostico import (corregir_et0, descargar_pronostico, factores_correccion_et0,
                        plan_semanal, proximo_riego)

DIAS_DESDE_ULTIMO_RIEGO = 3
DIAS_SEMANA = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]


def factores_desde_archivos():
    """Factor mensual ET0 estación / modelo con los datos ya guardados en el proyecto."""
    estacion = pd.read_csv(CARPETA_RESULTADOS / "inia_et0_diaria.csv",
                           parse_dates=["fecha"]).set_index("fecha")["et0_calculada"]
    modelo = pd.read_csv(ARCHIVO_HISTORICO, parse_dates=["fecha"]).set_index("fecha")["et0_mm"]
    return factores_correccion_et0(estacion, modelo)


def dia_con_nombre(fecha):
    return f"{DIAS_SEMANA[fecha.day_of_week]} {fecha.day:02d}-{fecha.month:02d}"


def main():
    hoy = pd.Timestamp.now(tz="America/Santiago").normalize().tz_localize(None)
    ultimo_riego = hoy - pd.Timedelta(days=DIAS_DESDE_ULTIMO_RIEGO)

    factores = factores_desde_archivos()
    print("Factor de corrección de la ET0 del modelo (estación INIA / Open-Meteo):")
    print("  " + "  ".join(f"{mes}: {f:.2f}" for mes, f in factores.items()))

    clima = corregir_et0(descargar_pronostico(LATITUD_ESTACION, LONGITUD_ESTACION), factores)

    cultivos = pd.read_csv("kc_cultivos.csv").set_index("cultivo", drop=False)
    sistemas = pd.read_csv("riego_goteo.csv").set_index("cultivo")
    raices = pd.read_csv("suelo_raiz.csv").set_index("cultivo")
    suelo = pd.read_csv("suelos_fao56.csv").set_index("suelo").loc[SUELO_POR_DEFECTO]

    semana = clima.loc[hoy:]
    print(f"\nPronóstico desde hoy ({dia_con_nombre(hoy)}), coordenadas de la estación INIA:")
    print(f"  ET0 corregida: {semana['et0_mm'].sum():.1f} mm en 7 días · "
          f"lluvia: {semana['lluvia_mm'].sum():.1f} mm")
    print(f"\nÚltimo riego supuesto: {dia_con_nombre(ultimo_riego)} · "
          f"suelo {SUELO_POR_DEFECTO.lower()}\n")

    planes = []
    for nombre in raices.index:
        raiz, sistema = raices.loc[nombre], sistemas.loc[nombre]
        kc = curva_kc(clima.index, cultivos.loc[nombre], temporada_de(hoy))
        taw = agua_total_disponible(suelo["theta_cc"], suelo["theta_pmp"],
                                    raiz["zr_m"], raiz["fraccion_mojada"])
        plan = plan_semanal(clima, kc, hoy, ultimo_riego, taw, raiz["p"], raiz["umbral_raw"],
                            sistema["eficiencia"], intensidad_aplicacion(sistema))
        siguiente = proximo_riego(plan)
        if siguiente is None:
            texto = "no necesita riego en los próximos 7 días"
        else:
            fecha, horas, mm = siguiente
            dias = plan[plan["pronostico"] & (plan["riego_neto_mm"] > 0)]
            texto = (f"próximo riego {dia_con_nombre(fecha)}: {horas:.1f} h ({mm:.1f} mm) · "
                     f"{len(dias)} riego(s) en la semana")
        esperas = plan[plan["espera_lluvia"]]
        if not esperas.empty:
            texto += f" · espera la lluvia el {dia_con_nombre(esperas.index[0])}"
        print(f"  {nombre:<9} {texto}")
        plan.insert(0, "cultivo", nombre)
        planes.append(plan)

    CARPETA_RESULTADOS.mkdir(exist_ok=True)
    archivo = CARPETA_RESULTADOS / "pronostico_plan_7_dias.csv"
    pd.concat(planes).to_csv(archivo, index_label="fecha")
    print(f"\nPlan completo guardado en {archivo}")


if __name__ == "__main__":
    main()
