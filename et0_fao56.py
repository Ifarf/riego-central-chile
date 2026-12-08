"""
Funciones para calcular la evapotranspiración de referencia (ET0)
con el método FAO-56 Penman-Monteith, a paso diario.

Fuente: Allen, R.G., Pereira, L.S., Raes, D., Smith, M. (1998).
Crop evapotranspiration - Guidelines for computing crop water requirements.
FAO Irrigation and Drainage Paper 56. Roma: FAO.

Cada función corresponde a una ecuación del manual (se indica el número).
Unidades: temperatura en °C, humedad relativa en %, viento en m/s,
radiación en MJ/m2/día, presión en kPa, altitud en m.
"""

import math


# ---------------------------------------------------------------
# 1. Parámetros atmosféricos
# ---------------------------------------------------------------

def presion_atmosferica(altitud_m):
    """Presión atmosférica P (kPa) según la altitud. Ecuación 7."""
    return 101.3 * ((293 - 0.0065 * altitud_m) / 293) ** 5.26


def constante_psicrometrica(presion_kpa):
    """Constante psicrométrica gamma (kPa/°C). Ecuación 8."""
    return 0.000665 * presion_kpa


# ---------------------------------------------------------------
# 2. Presión de vapor
# ---------------------------------------------------------------

def presion_vapor_saturacion(temp_c):
    """Presión de vapor de saturación e°(T) (kPa) a una temperatura. Ecuación 11."""
    return 0.6108 * math.exp(17.27 * temp_c / (temp_c + 237.3))


def presion_vapor_saturacion_media(tmax, tmin):
    """es: promedio de e°(Tmax) y e°(Tmin) (kPa). Ecuación 12."""
    return (presion_vapor_saturacion(tmax) + presion_vapor_saturacion(tmin)) / 2


def pendiente_curva_vapor(temp_media):
    """Pendiente de la curva de presión de vapor, delta (kPa/°C). Ecuación 13."""
    return (4098 * presion_vapor_saturacion(temp_media)) / (temp_media + 237.3) ** 2


def presion_vapor_real(tmax, tmin, hr_max, hr_min):
    """ea: presión real de vapor (kPa) a partir de HR máxima y mínima. Ecuación 17."""
    return (presion_vapor_saturacion(tmin) * hr_max / 100
            + presion_vapor_saturacion(tmax) * hr_min / 100) / 2


# ---------------------------------------------------------------
# 3. Radiación
# ---------------------------------------------------------------

def radiacion_extraterrestre(latitud_grados, dia_del_anio):
    """
    Ra: radiación extraterrestre (MJ/m2/día). Ecuaciones 21 a 25.
    En el hemisferio sur la latitud es negativa (Curicó = -34.98).
    """
    phi = math.radians(latitud_grados)
    dr = 1 + 0.033 * math.cos(2 * math.pi * dia_del_anio / 365)          # Ec. 23
    delta = 0.409 * math.sin(2 * math.pi * dia_del_anio / 365 - 1.39)    # Ec. 24
    ws = math.acos(-math.tan(phi) * math.tan(delta))                     # Ec. 25
    gsc = 0.0820  # constante solar (MJ/m2/min)
    return (24 * 60 / math.pi) * gsc * dr * (
        ws * math.sin(phi) * math.sin(delta)
        + math.cos(phi) * math.cos(delta) * math.sin(ws)
    )


def radiacion_cielo_despejado(ra, altitud_m):
    """Rso: radiación con cielo despejado (MJ/m2/día). Ecuación 37."""
    return (0.75 + 2e-5 * altitud_m) * ra


def radiacion_neta(rs, ra, altitud_m, tmax, tmin, ea):
    """
    Rn: radiación neta (MJ/m2/día) = onda corta neta - onda larga neta.
    Ecuaciones 38 (Rns, albedo 0.23 del pasto de referencia) y 39 (Rnl).
    """
    rns = (1 - 0.23) * rs
    rso = radiacion_cielo_despejado(ra, altitud_m)
    relacion_rs_rso = min(rs / rso, 1.0)  # no puede ser mayor a 1
    sigma = 4.903e-9  # constante de Stefan-Boltzmann (MJ/K4/m2/día)
    rnl = (sigma * ((tmax + 273.16) ** 4 + (tmin + 273.16) ** 4) / 2
           * (0.34 - 0.14 * math.sqrt(ea))
           * (1.35 * relacion_rs_rso - 0.35))
    return rns - rnl


# ---------------------------------------------------------------
# 4. Viento
# ---------------------------------------------------------------

def viento_a_2m(viento, altura_medicion_m):
    """Convierte la velocidad del viento medida a otra altura a 2 m (m/s). Ecuación 47."""
    return viento * 4.87 / math.log(67.8 * altura_medicion_m - 5.42)


# ---------------------------------------------------------------
# 5. ET0 Penman-Monteith
# ---------------------------------------------------------------

def et0_penman_monteith(tmax, tmin, hr_max, hr_min, viento_2m, rs,
                        latitud, altitud_m, dia_del_anio):
    """
    ET0 diaria (mm/día) con FAO-56 Penman-Monteith. Ecuación 6.
    A paso diario el flujo de calor del suelo (G) se considera 0.
    """
    t_media = (tmax + tmin) / 2
    delta = pendiente_curva_vapor(t_media)
    gamma = constante_psicrometrica(presion_atmosferica(altitud_m))
    es = presion_vapor_saturacion_media(tmax, tmin)
    ea = presion_vapor_real(tmax, tmin, hr_max, hr_min)
    ra = radiacion_extraterrestre(latitud, dia_del_anio)
    rn = radiacion_neta(rs, ra, altitud_m, tmax, tmin, ea)
    g = 0.0

    numerador = (0.408 * delta * (rn - g)
                 + gamma * (900 / (t_media + 273)) * viento_2m * (es - ea))
    denominador = delta + gamma * (1 + 0.34 * viento_2m)
    return numerador / denominador
