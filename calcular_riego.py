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

Usa la ETc de la etapa 2 (resultados/etc_diaria.csv, con ET0 de la estación INIA).

Ejecutar con:  python3 calcular_riego.py   (después de calcular_etc.py)
"""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

ARCHIVO_ETC = Path("resultados") / "etc_diaria.csv"
ARCHIVO_RIEGO = Path("riego_goteo.csv")
CARPETA_RESULTADOS = Path("resultados")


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


def graficar(programas, resumen):
    CARPETA_RESULTADOS.mkdir(exist_ok=True)

    # Gráfico 1: horas de riego por día, mes a mes
    horas = pd.DataFrame({
        p["cultivo"].iloc[0]: p["horas_dia"] for p in programas
    }).fillna(0)
    horas.index = horas.index.strftime("%b %Y")
    fig, ax = plt.subplots(figsize=(11, 4.5))
    horas.plot(kind="bar", ax=ax, width=0.8)
    ax.set_title("Tiempo de riego por goteo – horas por día (promedio de cada mes)")
    ax.set_ylabel("horas/día")
    ax.set_xlabel("")
    ax.tick_params(axis="x", rotation=45)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(CARPETA_RESULTADOS / "riego_horas_dia.png", dpi=150)
    plt.close(fig)

    # Gráfico 2: volumen de riego de la temporada (m3/ha)
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.bar(resumen.index, resumen["volumen_m3_ha"])
    for i, valor in enumerate(resumen["volumen_m3_ha"]):
        ax.text(i, valor, f"{valor:,.0f}".replace(",", "."), ha="center", va="bottom")
    ax.set_title("Volumen de riego bruto de la temporada 2023-2024")
    ax.set_ylabel("m³/ha")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(CARPETA_RESULTADOS / "riego_volumen_temporada.png", dpi=150)
    plt.close(fig)


def main():
    etc_diaria = pd.read_csv(ARCHIVO_ETC, parse_dates=["fecha"]).set_index("fecha")
    sistemas = pd.read_csv(ARCHIVO_RIEGO)

    programas = [programa_mensual(etc_diaria, s) for _, s in sistemas.iterrows()]
    todos = pd.concat(programas)

    resumen = todos.groupby("cultivo", sort=False).agg(
        etc_mm=("etc_mm", "sum"),
        lluvia_efectiva_mm=("lluvia_efectiva_mm", "sum"),
        neta_mm=("neta_mm", "sum"),
        bruta_mm=("bruta_mm", "sum"),
        volumen_m3_ha=("volumen_m3_ha", "sum"),
        horas_dia_maximo=("horas_dia", "max"),
    ).round(1)
    resumen["intensidad_mm_h"] = [round(intensidad_aplicacion(s), 2)
                                  for _, s in sistemas.iterrows()]

    print("Riego por goteo – temporada 2023-2024 (ET0 estación INIA)\n")
    print(resumen.to_string())
    print("\nDetalle del mes de mayor demanda de cada cultivo:")
    for p in programas:
        pico = p.loc[p["bruta_mm"].idxmax()]
        print(f"  {pico['cultivo']:<9} {p['bruta_mm'].idxmax():%b %Y}: "
              f"{pico['bruta_mm_dia']:.1f} mm/día brutos -> {pico['horas_dia']:.1f} h de riego al día")

    CARPETA_RESULTADOS.mkdir(exist_ok=True)
    todos.to_csv(CARPETA_RESULTADOS / "riego_programa_mensual.csv", index_label="mes")
    resumen.to_csv(CARPETA_RESULTADOS / "riego_resumen_temporada.csv")
    graficar(programas, resumen)
    print(f"\nResultados guardados en la carpeta '{CARPETA_RESULTADOS}/'")


if __name__ == "__main__":
    main()
