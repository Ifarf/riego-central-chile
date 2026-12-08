"""
Etapa 3: programación de riego por goteo para cinco cultivos de la zona central.

Pasos (a escala mensual):
  1. Lluvia efectiva (Pe) con el método USDA Soil Conservation Service, el que usa
     el programa CROPWAT de FAO:
        Pe = P x (125 - 0,2 P) / 125     si P <= 250 mm/mes
        Pe = 125 + 0,1 P                 si P >  250 mm/mes
  2. Necesidad neta de riego:   Nn = ETc - Pe   (si da negativo, es 0)
  3. Necesidad bruta de riego:  Nb = Nn / eficiencia del sistema
  4. Volumen:                   1 mm = 10 m3/ha
  5. Tiempo de riego por día:
        intensidad de aplicación (mm/h) = emisores x caudal (L/h) / superficie por unidad (m2)
        horas/día = Nb diaria (mm/día) / intensidad (mm/h)

Los datos del sistema de riego (marco de plantación, goteros, caudal, eficiencia)
están en riego_goteo.csv. Son supuestos típicos: edítalos para un campo real.

Usa la ETc de la etapa 2 (resultados/etc_diaria.csv, con ET0 de la estación INIA)
y calcula el programa de cada temporada definida en config.py.

Ejecutar con:  python3 calcular_riego.py   (después de calcular_etc.py)
"""

import matplotlib.pyplot as plt
import pandas as pd

from config import CARPETA_RESULTADOS, TEMPORADA_PRINCIPAL, nombre_temporada

ARCHIVO_ETC = CARPETA_RESULTADOS / "etc_diaria.csv"
ARCHIVO_RIEGO = "riego_goteo.csv"


def lluvia_efectiva_usda(lluvia_mes):
    """Lluvia efectiva mensual (mm) con el método USDA-SCS."""
    if lluvia_mes <= 250:
        return lluvia_mes * (125 - 0.2 * lluvia_mes) / 125
    return 125 + 0.1 * lluvia_mes


def intensidad_aplicacion(sistema):
    """mm/h que aplica el sistema sobre la superficie que ocupa cada planta (o emisor)."""
    superficie_m2 = sistema["entre_hilera_m"] * sistema["sobre_hilera_m"]
    litros_por_hora = sistema["emisores_por_unidad"] * sistema["caudal_emisor_lph"]
    return litros_por_hora / superficie_m2   # 1 L/m2 = 1 mm


def programa_mensual(etc_diaria, sistema):
    """Tabla mes a mes con ETc, lluvia efectiva, necesidades de riego y horas de riego."""
    nombre = sistema["cultivo"]
    mensual = pd.DataFrame({
        "etc_mm": etc_diaria[f"etc_{nombre}"].resample("MS").sum(),
        "lluvia_mm": etc_diaria["lluvia_mm"].resample("MS").sum(),
        "dias_activos": (etc_diaria[f"kc_{nombre}"] > 0).resample("MS").sum(),
    })
    mensual = mensual[mensual["dias_activos"] > 0]      # solo meses con cultivo activo

    # La lluvia efectiva se limita a la ETc del mes: lo que sobra no lo usa el cultivo
    # (este modelo mensual no guarda agua en el suelo de un mes para otro)
    mensual["lluvia_efectiva_mm"] = (
        mensual["lluvia_mm"].apply(lluvia_efectiva_usda).clip(upper=mensual["etc_mm"])
    )
    mensual["neta_mm"] = mensual["etc_mm"] - mensual["lluvia_efectiva_mm"]
    mensual["bruta_mm"] = mensual["neta_mm"] / sistema["eficiencia"]
    mensual["volumen_m3_ha"] = mensual["bruta_mm"] * 10
    mensual["bruta_mm_dia"] = mensual["bruta_mm"] / mensual["dias_activos"]
    mensual["horas_dia"] = mensual["bruta_mm_dia"] / intensidad_aplicacion(sistema)

    mensual.insert(0, "cultivo", nombre)
    return mensual.round(2)


def graficar(programas_principal, resumen, nombres):
    CARPETA_RESULTADOS.mkdir(exist_ok=True)
    texto_principal = nombre_temporada(TEMPORADA_PRINCIPAL)

    # Gráfico 1: horas de riego por día, mes a mes (temporada más reciente)
    horas = pd.DataFrame({
        p["cultivo"].iloc[0]: p["horas_dia"] for p in programas_principal
    }).fillna(0)
    horas.index = horas.index.strftime("%b %Y")
    fig, ax = plt.subplots(figsize=(11, 4.5))
    horas.plot(kind="bar", ax=ax, width=0.8)
    ax.set_title(f"Tiempo de riego por goteo – horas por día, temporada {texto_principal}")
    ax.set_ylabel("horas/día")
    ax.set_xlabel("")
    ax.tick_params(axis="x", rotation=45)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(CARPETA_RESULTADOS / "riego_horas_dia.png", dpi=150)
    plt.close(fig)

    # Gráfico 2: volumen de riego de cada cultivo en cada temporada (m3/ha)
    volumen = resumen.pivot(index="cultivo", columns="temporada", values="volumen_m3_ha")
    volumen = volumen.loc[nombres]
    fig, ax = plt.subplots(figsize=(10, 4.8))
    volumen.plot(kind="bar", ax=ax, width=0.75)
    for contenedor in ax.containers:
        ax.bar_label(contenedor, fmt="{:,.0f}", fontsize=7, rotation=90, padding=2)
    ax.set_title("Volumen de riego bruto por temporada")
    ax.set_ylabel("m³/ha")
    ax.set_xlabel("")
    ax.tick_params(axis="x", rotation=0)
    ax.set_ylim(0, volumen.values.max() * 1.15)
    ax.legend(title="Temporada")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(CARPETA_RESULTADOS / "riego_volumen_temporada.png", dpi=150)
    plt.close(fig)


def main():
    etc_diaria = pd.read_csv(ARCHIVO_ETC, parse_dates=["fecha"]).set_index("fecha")
    sistemas = pd.read_csv(ARCHIVO_RIEGO)
    nombres = list(sistemas["cultivo"])

    programas = []          # todos los meses de todas las temporadas
    programas_principal = []
    filas_resumen = []
    for anio, datos in etc_diaria.groupby("temporada"):
        for _, sistema in sistemas.iterrows():
            programa = programa_mensual(datos, sistema)
            programa.insert(0, "temporada", nombre_temporada(anio))
            programas.append(programa)
            if anio == TEMPORADA_PRINCIPAL:
                programas_principal.append(programa)
            pico = programa["bruta_mm"].idxmax()
            filas_resumen.append({
                "temporada": nombre_temporada(anio),
                "cultivo": sistema["cultivo"],
                "etc_mm": round(programa["etc_mm"].sum(), 1),
                "lluvia_efectiva_mm": round(programa["lluvia_efectiva_mm"].sum(), 1),
                "neta_mm": round(programa["neta_mm"].sum(), 1),
                "bruta_mm": round(programa["bruta_mm"].sum(), 1),
                "volumen_m3_ha": round(programa["volumen_m3_ha"].sum()),
                "mes_pico": pico.strftime("%b %Y"),
                "mm_dia_pico": round(programa.loc[pico, "bruta_mm_dia"], 1),
                "horas_dia_pico": round(programa.loc[pico, "horas_dia"], 1),
                "intensidad_mm_h": round(intensidad_aplicacion(sistema), 2),
            })
    resumen = pd.DataFrame(filas_resumen)

    print("Riego por goteo con ET0 de la estación INIA\n")
    print("Volumen de riego bruto (m3/ha):")
    print(resumen.pivot(index="cultivo", columns="temporada", values="volumen_m3_ha")
          .loc[nombres].to_string())
    print("\nHoras de riego al día en el mes de mayor demanda:")
    print(resumen.pivot(index="cultivo", columns="temporada", values="horas_dia_pico")
          .loc[nombres].to_string())

    CARPETA_RESULTADOS.mkdir(exist_ok=True)
    pd.concat(programas).to_csv(CARPETA_RESULTADOS / "riego_programa_mensual.csv", index_label="mes")
    resumen.to_csv(CARPETA_RESULTADOS / "riego_resumen_temporadas.csv", index=False)
    graficar(programas_principal, resumen, nombres)
    print(f"\nResultados guardados en la carpeta '{CARPETA_RESULTADOS}/'")


if __name__ == "__main__":
    main()
