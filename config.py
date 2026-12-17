"""
Configuración común del proyecto.

Para actualizar el proyecto a una temporada nueva:
  1. Descarga de agrometeorologia.cl los CSV de la estación para esa temporada
     (clima, lluvia y ET0) y guárdalos en datos_inia/ con nombres que empiecen por
     inia_clima_, inia_lluvia_ e inia_et0_.
  2. Agrega el año de inicio de la temporada a TEMPORADAS_INIA.
  3. Vuelve a correr los scripts.

Una temporada agrícola va de julio a junio y se identifica por el año en que empieza:
2025 = temporada julio 2025 a junio 2026.
"""

from pathlib import Path

# Estaciones INIA del proyecto: ver estaciones.csv (coordenadas de las fichas de la
# Dirección Meteorológica de Chile). Los archivos de cada estación están en datos_inia/
# con nombres inia_clima_<id>_..., inia_lluvia_<id>_... e inia_et0_<id>_...
ARCHIVO_ESTACIONES = Path("estaciones.csv")
ESTACION_PRINCIPAL = "los_niches"   # estación de referencia de las etapas 1 a 7

# Estación INIA San Jorge Los Niches, Curicó (ficha de la Dirección Meteorológica de Chile)
ESTACION = "San Jorge Los Niches (INIA)"
LATITUD_ESTACION = -35.0917
LONGITUD_ESTACION = -71.1206
ALTITUD_ESTACION_M = 310        # el viento se mide a 2 m

# Temporadas con datos de la estación INIA
TEMPORADAS_INIA = [2023, 2024, 2025]
TEMPORADA_PRINCIPAL = max(TEMPORADAS_INIA)   # la más reciente, la que se muestra en detalle

# Serie histórica del modelo Open-Meteo (etapa 4)
PRIMERA_TEMPORADA_HISTORICA = 1990
ULTIMA_TEMPORADA_HISTORICA = TEMPORADA_PRINCIPAL
INICIO_MEGASEQUIA = 2010

CARPETA_DATOS_INIA = Path("datos_inia")
CARPETA_RESULTADOS = Path("resultados")
ARCHIVO_HISTORICO = (Path("datos_open_meteo") /
                     f"historico_los_niches_{PRIMERA_TEMPORADA_HISTORICA}-"
                     f"{ULTIMA_TEMPORADA_HISTORICA + 1}.csv")


def nombre_temporada(anio):
    """2025 -> '2025-2026'."""
    return f"{anio}-{anio + 1}"


def temporada_de(fecha):
    """Año en que empieza la temporada (julio a junio) a la que pertenece una fecha."""
    return fecha.year if fecha.month >= 7 else fecha.year - 1

# Balance hídrico diario (etapa 6): tipo de suelo por defecto (ver suelos_fao56.csv).
# Es un supuesto: muchos suelos del valle de Curicó son francos, pero cada campo es distinto.
SUELO_POR_DEFECTO = "Franco"


def cargar_estaciones():
    """Tabla de estaciones (estaciones.csv), con el id como índice."""
    import pandas as pd
    return pd.read_csv(ARCHIVO_ESTACIONES).set_index("id")
