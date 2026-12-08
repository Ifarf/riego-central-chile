"""
Validación con el Ejemplo 18 del manual FAO-56 (Bruselas, 6 de julio).
Resultado publicado en el manual: ET0 = 3.9 mm/día.

Ejecutar con:  python test_et0.py   (o con pytest)
"""

from et0_fao56 import et0_penman_monteith, viento_a_2m


def test_ejemplo_18_fao56():
    et0 = et0_penman_monteith(
        tmax=21.5, tmin=12.3,
        hr_max=84, hr_min=63,
        viento_2m=viento_a_2m(10 / 3.6, 10),  # 10 km/h medidos a 10 m
        rs=22.07,                              # MJ/m2/día (dato del ejemplo)
        latitud=50.80,                         # 50°48' N
        altitud_m=100,
        dia_del_anio=187,                      # 6 de julio
    )
    print(f"ET0 calculada: {et0:.2f} mm/día (FAO-56 publica 3.9)")
    assert abs(et0 - 3.9) < 0.1


if __name__ == "__main__":
    test_ejemplo_18_fao56()
    print("OK: el cálculo coincide con el manual FAO-56")
