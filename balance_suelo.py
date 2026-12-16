"""
Balance hídrico diario del suelo para riego por goteo (FAO-56, capítulo 8).

Idea: el suelo es un "estanque" de agua para la raíz. Cada día el cultivo saca
agua (ETc), la lluvia la repone y el riego la vuelve a llenar. Así se sabe no
solo cuánta agua hay que reponer, sino también cuándo.

Conceptos (FAO-56):
  TAW  Agua total disponible en la zona de raíces (mm)       Ec. 82
       TAW = 1000 x (θCC − θPMP) x Zr
  RAW  Agua fácilmente disponible: lo que se puede gastar     Ec. 83
       sin que la planta sufra estrés.  RAW = p x TAW
  Dr   Agotamiento de la zona de raíces: cuánta agua falta    Ec. 85
       para volver a capacidad de campo.
       Dr hoy = Dr ayer − lluvia efectiva − riego + ETc

Ajustes usados:
  - p se corrige según la demanda del día (FAO-56, nota de la Tabla 22):
        p = p_tabla + 0,04 x (5 − ETc),  limitado entre 0,1 y 0,8
  - Lluvias diarias menores a 0,2 x ET0 se evaporan y no se consideran (FAO-56).
  - Riego por goteo: solo se moja una parte del suelo, así que el estanque útil
    se multiplica por la fracción de suelo mojado (concepto de Keller y Bliesner,
    "Sprinkle and Trickle Irrigation", 1990).
  - Se supone que al 1 de julio el suelo está a capacidad de campo (Dr = 0),
    porque las lluvias de invierno lo recargan.

Unidades: mm de agua sobre toda la superficie del campo (1 mm = 10 m3/ha).
"""

import pandas as pd


def agua_total_disponible(theta_cc, theta_pmp, zr_m, fraccion_mojada):
    """TAW (mm) del volumen de suelo que moja el goteo. Ec. 82 x fracción mojada."""
    return 1000 * (theta_cc - theta_pmp) * zr_m * fraccion_mojada


def p_ajustado(p_tabla, etc_dia):
    """Fracción de agotamiento sin estrés, corregida por la ETc del día (FAO-56)."""
    return min(max(p_tabla + 0.04 * (5 - etc_dia), 0.1), 0.8)


def lluvia_efectiva_diaria(lluvia, et0):
    """Lluvias menores a 0,2 x ET0 se evaporan y no llegan a la raíz (FAO-56)."""
    return lluvia if lluvia >= 0.2 * et0 else 0.0


def simular_temporada(diario, taw, p_tabla, umbral_raw, eficiencia, intensidad_mm_h):
    """
    Simula el balance día a día. Mientras el cultivo está activo, se riega cuando el
    agotamiento llega a una fracción del RAW (`umbral_raw`, entre 0 y 1) y cada riego
    repone exactamente lo que falta para capacidad de campo.

    Regar antes de llegar al RAW deja un margen de seguridad. Esperar a que el suelo
    se agote aprovecha el agua guardada por las lluvias de invierno y deja espacio
    para que el suelo guarde la lluvia que caiga durante la temporada.

    `diario` debe tener las columnas et0_mm, lluvia_mm, kc y etc_mm (índice = fecha).
    Devuelve una tabla diaria con el agotamiento, el umbral RAW y los riegos.
    """
    filas = []
    dr = 0.0                  # agotamiento: el suelo parte a capacidad de campo

    for fecha, dia in diario.iterrows():
        activo = dia["kc"] > 0
        etc = dia["etc_mm"]
        lluvia_ef = lluvia_efectiva_diaria(dia["lluvia_mm"], dia["et0_mm"])

        # Ec. 85: lo que sobra de lluvia se pierde por percolación (Dr no baja de 0)
        dr = max(dr - lluvia_ef + etc, 0.0)
        dr = min(dr, taw)     # el suelo no se puede secar más allá del punto de marchitez

        raw = p_ajustado(p_tabla, etc) * taw
        estres = activo and dr > raw

        riego_neto = 0.0
        if activo and dr >= umbral_raw * raw:
            riego_neto = dr
            dr = 0.0

        riego_bruto = riego_neto / eficiencia
        filas.append({
            "fecha": fecha,
            "activo": activo,
            "etc_mm": round(etc, 2),
            "lluvia_mm": dia["lluvia_mm"],
            "lluvia_efectiva_mm": round(lluvia_ef, 2),
            "agotamiento_mm": round(dr if riego_neto == 0 else riego_neto, 2),
            "raw_mm": round(raw, 2),
            "taw_mm": round(taw, 2),
            "estres": estres,
            "riego_neto_mm": round(riego_neto, 2),
            "riego_bruto_mm": round(riego_bruto, 2),
            "horas_riego": round(riego_bruto / intensidad_mm_h, 1),
        })
    return pd.DataFrame(filas).set_index("fecha")


def resumen_simulacion(sim):
    """Totales de la temporada a partir de la simulación diaria."""
    riegos = sim[sim["riego_neto_mm"] > 0]
    dias_entre_riegos = riegos.index.to_series().diff().dt.days
    return {
        "riegos": len(riegos),
        "dias_entre_riegos_min": int(dias_entre_riegos.min()) if len(riegos) > 1 else None,
        "riego_neto_mm": round(riegos["riego_neto_mm"].sum(), 1),
        "riego_bruto_mm": round(riegos["riego_bruto_mm"].sum(), 1),
        "volumen_m3_ha": round(riegos["riego_bruto_mm"].sum() * 10),
        "primer_riego": riegos.index.min(),
        "ultimo_riego": riegos.index.max(),
        "dias_con_estres": int(sim["estres"].sum()),
        "horas_max_por_riego": round(riegos["horas_riego"].max(), 1) if len(riegos) else 0.0,
    }


def intervalo_maximo_por_mes(sim):
    """
    Intervalo máximo entre riegos (días) que evita el estrés, mes a mes:
    RAW / ETc promedio del mes, contando solo los días con cultivo activo.
    """
    activos = sim[sim["activo"] & (sim["etc_mm"] > 0)]
    mensual = activos.resample("MS").agg({"raw_mm": "mean", "etc_mm": "mean"})
    return (mensual["raw_mm"] / mensual["etc_mm"]).round(1)
