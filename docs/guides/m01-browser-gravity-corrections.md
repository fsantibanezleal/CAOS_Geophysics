# Local land gravity corrections

Open Experiments → Calculate local gravity corrections. Select a UTF-8 CSV with
the exact column names displayed in the instrument. Column order may vary.
Station IDs and geographic positions must be unique. The browser accepts up to
10,000 stations and 8 MiB. The file stays in the browser.

The input must contain calibrated, tide-free, downward absolute gravity in mGal,
WGS84 geodetic latitude and longitude in degrees, and positive-up ellipsoidal
receiver and land-surface heights in metres. Heights must be on or above the
ellipsoid and the receiver must be on or above the surface. Supply marginal
standard deviations in the units named in the CSV. A zero deviation asserts a
deterministic input. Record the source and rights before calculation.

The disturbance is g − γ(φ,h), with γ the WGS84 closed-form normal gravity.
The simple Bouguer disturbance subtracts 2πGρH × 10⁵ mGal for a uniform infinite
land plate. Change density to inspect its effect. The plate is not a terrain
correction. The instrument propagates first-order marginal errors by either
root-sum-square under independence or a sum of absolute contributions when
correlations are unknown. It flags MAD outliers without excluding stations.

The exported JSON records the source byte hash, station values, options and
uncertainty contributions. This browser lane does not convert orthometric
heights, apply terrain corrections or validate field accuracy. Use the local
M01 processor for explicit correction history, geoid input and terrain residuals.
The browser equations are checked against a 70-point Boule 0.5.0 grid and
native M01 correction receipts in `frontend/src/api/gravity-local-corrections.test.ts`.

To continue in the native pipeline, retain the original CSV and the exported JSON.
In the pinned M01 environment, run the following with absolute paths outside Git
for the output. The importer checks the source hash, reconstructs the input and
replays both values and uncertainties before writing a new native receipt.

```powershell
python data-pipeline/import_gravity_browser.py --source E:\_Datos\stations.csv --bundle E:\_Datos\stations-gravity-corrections.json --output E:\_Temp\stations-native.json
```

Source kind and instrument correction status are explicit declarations. They
require independent provenance verification before field acceptance.

## Correcciones gravimétricas terrestres locales

Abra Experimentos → Calcular correcciones gravimétricas locales. Seleccione un
CSV UTF-8 con las columnas indicadas. Los identificadores y las posiciones
deben ser únicos. Se admiten hasta 10.000 estaciones y 8 MiB. El archivo permanece
en el navegador. La gravedad debe ser absoluta, calibrada, libre de marea y
positiva hacia abajo en mGal. Use coordenadas geodésicas WGS84 en grados y alturas
elipsoidales positivas hacia arriba en metros. El receptor debe estar sobre la
superficie o a su altura. Declare las desviaciones estándar y la procedencia.

La perturbación resta la gravedad normal WGS84 a la observación. La perturbación
Bouguer simple resta además el efecto de una lámina terrestre infinita de densidad
uniforme. La incertidumbre es de primer orden y usa errores independientes o la
suma conservadora de contribuciones marginales. Las marcas MAD no eliminan
estaciones. La exportación incluye el hash de la fuente, los parámetros y las
contribuciones. No se convierten alturas ortométricas ni se calcula terreno.
Conserve el CSV y la exportación JSON. El comando anterior verifica el hash y
reproduce las correcciones y sus incertidumbres en el procesador nativo.
