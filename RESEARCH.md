# RESEARCH — heatriskmap

Fundamento científico y trazabilidad del proyecto.

## Tesis de creación (el problema)

Las olas de calor son el desastre climático más mortal en Europa (verano 2023:
~60.000 muertes atribuidas). La **isla de calor urbana (UHI)** — el diferencial
de temperatura entre zonas urbanas densas y su entorno por asfalto, falta de
arbolado y calor antropogénico — agrava la exposición y la distribuye
desigualmente. Los municipios necesitan mapas de calor y de población
vulnerable para planificar refugios climáticos, arbolado y avisos, pero las
herramientas comerciales son caras y las académicas están hechas para una sola
ciudad.

## Gap (verificado 2026-08-12 con llamadas reales a GitHub, `gh api` autenticado)

```
urban heat island vulnerability open source = 0
urban heat index small city                = 0
heat risk mapping open source              = 1   (meyeringn/canopy-watch 0★, solo Filadelfia)
urban heat island tool                     = 24  (NASA-DEVELOP/UHEAT 4★, 2022, solo
                                                 Tempe AZ, sin mantenimiento desde 2022;
                                                 resto 0-2★)
heat vulnerability index                   = 35  (todos por-ciudad, 0-1★)
land surface temperature python            = 63  (pylandtemp 187★ = COMPONENTE de cálculo
                                                 LST, no herramienta UHI completa)
```

Los "ladrillos" existen (pylandtemp para LST, OSM, censo); la herramienta
completa multipropósito para un municipio cualquiera NO existe.

## Método científico del cálculo LST

- **Brightness temperature**: constantes oficiales Landsat-8 (USGS): k1=774.89,
  k2=1321.08, mult=0.0003342, add=0.1 (verificadas en el código fuente de
  pylandtemp, spike 2026-08-12).
- **Emisividad**: método NDVI threshold (Avdan) — `emissivity(ndvi, banda4)`.
- **LST mono-window**: Avdan, Ugur, and Gordana Jovanovska. *Algorithm for
  automated mapping of land surface temperature using LANDSAT 8 satellite
  data*. Journal of Sensors, 2016.
- Validación de rango físico sobre fixture de verano (DN 30000-42000):
  **LST 30.59–55.29 °C** (spike, semilla 7). La validación EXTERNA (contra
  UHEAT/NASA o mapas oficiales de una ciudad de referencia) es Hito 2.

## Índice de vulnerabilidad térmica (HVI)

Fórmula fija y documentada (no caja negra, sin ajuste de pesos ad hoc):

```
HVI_zona = 100 × ( 0.50·E + 0.25·(1−A) + 0.25·V )
E = (LST_media_zona − LST_min_area) / (LST_max_area − LST_min_area)   # exposición térmica
A = densidad de arbolado normalizada (árboles/km² vía Overpass, cap al percentil 95)
V = % mayores de 65 normalizado (censo)
```

Si `A` no está disponible (Overpass caído/sin red), el HVI usa `E` y `V` y el
informe marca `arbolado: no disponible` — nunca inventa datos.

## Fuentes de datos

| Dato | Fuente | Acceso |
|------|--------|--------|
| Bandas térmicas Landsat-8/9 (B10/B4/B5) | USGS EarthExplorer (Collection 2 Level-2) | Descarga manual con cuenta gratuita; el MVP ingesta GeoTIFF local (KI-2) |
| Arbolado/edificación | OpenStreetMap vía Overpass API | Público, sin credenciales (verificado HTTP 200, 2026-08-12) |
| Población vulnerable | Censo nacional (INE, US Census, etc.) | CSV local documentado (KI-5) |

## Problemas conocidos (KNOWN_ISSUES)

- **KI-1**: pylandtemp (Apache-2.0, verificado) tiene API distinta a su README y
  sin mantenimiento desde 2023 → encapsulado en `heatrisk/lst.py` (único punto
  de import).
- **KI-2**: descarga automática de satélite exige credenciales → fuera de MVP.
- **KI-3**: el fixture sintético usa DN de verano realistas (30000-42000,
  semilla 7) — con DN bajos el LST no cae en rango físico (artefacto del
  fixture, no del código).
- **KI-4**: Overpass público puede degradarse → suite `slow` separada, mock
  local en suite fast.
- **KI-5**: no hay API de censo universal → CSV local con estructura
  documentada.

## Referencias

- Avdan & Jovanovska (2016), *Algorithm for automated mapping of land surface
  temperature using LANDSAT 8 satellite data*, Journal of Sensors.
- USGS Landsat Collection 2 Level-2 Science Products (ST_B10).
- OMS / Agencia Europea de Medio Ambiente: exposición a calor extremo y UHI.
- NASA DEVELOP UHEAT (herramienta por-ciudad existente, sin mantenimiento).
