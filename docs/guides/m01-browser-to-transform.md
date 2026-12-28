# From browser corrections to a native equivalent-source transform

1. Calculate land corrections in the browser and export the JSON. Retain the
   original station CSV. Run `import_gravity_browser.py` as described in the
   [correction guide](m01-browser-gravity-corrections.md).
2. Supply a separate metric geometry CSV with columns
   `station_id,easting_m,northing_m,mask,mask_reason`. Use literal `true` or
   `false` for mask. A masked station requires a reason. Include every station
   exactly once. The adapter aligns records by station ID.
3. Supply a JSON declarations file with nonempty `metric_crs`,
   `mapping_citation`, `source_free_citation` and `geometry_error_citation`.
   The first must describe a local Cartesian metric frame. Document the actual
   projection and evidence for the source-free region. Geometry error is
   conditional and excluded from the propagated uncertainty.
4. Supply a transform configuration JSON following the
   [M01 transform design](../design/features/m01-gravity-transforms/design.md).
   Freeze the split, candidate parameters, noise limits, grid and coverage before
   inspecting the outer holdout. Independent station errors require independent
   first-order correction propagation and no shared density or geoid error.
   Otherwise provide a cited covariance as specified in the design.

```powershell
python data-pipeline/prepare_gravity_transform.py --correction E:\\_Temp\\stations-native.json --geometry E:\\_Datos\\geometry.csv --declarations E:\\_Datos\\declarations.json --config E:\\_Datos\\transform-config.json --output E:\\_Temp\\transform-request.json
python data-pipeline/gravity_transforms.py --input E:\\_Temp\\transform-request.json --output-dir E:\\_Temp\\gravity-transform-run
```

The pinned M01 transform environment is specified in
`data-pipeline/requirements-m01-transforms.txt`. The native admission step
replays correction lineage, checks geometry and error declarations, and rejects
invalid requests. The transform requires 20–400 stations, local extent at most
20 km, and a supported spatial split. Its coefficients are nonunique harmonic
interpolation coefficients, not density estimates. A passing numeric run does not
establish field accuracy.

## Continuación local en español

Exporte las correcciones del navegador y conserve el CSV original. El importador
verifica su hash y reproduce los valores e incertidumbres. Prepare un CSV separado
con coordenadas cartesianas métricas, identificadores y máscaras explícitas.
Declare el sistema de referencia, la procedencia de la transformación, la región
libre de fuentes y el supuesto de error geométrico. Los comandos anteriores
validan la solicitud y ejecutan la transformación con el entorno M01 fijado.
Los coeficientes representan una interpolación armónica no única y no densidad.
