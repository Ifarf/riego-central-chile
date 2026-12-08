"""
Curva de coeficiente de cultivo (Kc) según FAO-56, capítulo 6.

FAO-56 divide la temporada en cuatro etapas:
  1. Inicial:     Kc constante = Kc ini
  2. Desarrollo:  Kc sube en línea recta de Kc ini a Kc mid
  3. Media:       Kc constante = Kc mid
  4. Final:       Kc baja en línea recta de Kc mid a Kc end
Fuera de la temporada (receso invernal o antes de la siembra) el Kc es 0,
porque el proyecto solo calcula la demanda de riego del cultivo activo.

ETc = Kc x ET0   (FAO-56, ecuación 56)
"""

import pandas as pd


def fecha_inicio_temporada(mes_dia, anio_inicio_temporada):
    """
    Convierte "MM-DD" en una fecha dentro de la temporada agrícola (julio a junio).
    Ejemplo: temporada 2023-2024, "09-01" -> 2023-09-01 y "02-01" -> 2024-02-01.
    """
    mes, dia = (int(x) for x in mes_dia.split("-"))
    anio = anio_inicio_temporada if mes >= 7 else anio_inicio_temporada + 1
    return pd.Timestamp(year=anio, month=mes, day=dia)


def kc_del_dia(dias_desde_inicio, kc_ini, kc_mid, kc_end,
               dias_ini, dias_des, dias_med, dias_fin):
    """Kc de un día según la etapa en que se encuentra el cultivo."""
    d = dias_desde_inicio
    fin_ini = dias_ini
    fin_des = fin_ini + dias_des
    fin_med = fin_des + dias_med
    fin_tot = fin_med + dias_fin

    if d < 0 or d >= fin_tot:
        return 0.0                                   # fuera de temporada
    if d < fin_ini:
        return kc_ini                                # etapa inicial
    if d < fin_des:
        avance = (d - fin_ini) / dias_des
        return kc_ini + avance * (kc_mid - kc_ini)   # desarrollo
    if d < fin_med:
        return kc_mid                                # etapa media
    avance = (d - fin_med) / dias_fin
    return kc_mid + avance * (kc_end - kc_mid)       # etapa final


def curva_kc(fechas, cultivo, anio_inicio_temporada):
    """
    Devuelve una serie con el Kc diario de un cultivo para las fechas dadas.
    "cultivo" es una fila de kc_cultivos.csv.
    """
    inicio = fecha_inicio_temporada(cultivo["inicio"], anio_inicio_temporada)
    valores = [
        kc_del_dia(
            (fecha - inicio).days,
            cultivo["kc_ini"], cultivo["kc_mid"], cultivo["kc_end"],
            cultivo["dias_ini"], cultivo["dias_des"],
            cultivo["dias_med"], cultivo["dias_fin"],
        )
        for fecha in fechas
    ]
    return pd.Series(valores, index=fechas, name=cultivo["cultivo"])
