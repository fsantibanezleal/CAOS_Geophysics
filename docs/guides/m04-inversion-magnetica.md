# Invertir un levantamiento magnético propio

M04 ajusta susceptibilidad inducida a componentes ENU secundarias, TMI lineal
o anomalía exacta de campo total. Requiere coordenadas ENU proyectadas en metros,
datum vertical, campo inductor uniforme y ruido justificado. No infiere correcciones,
transformaciones, incertidumbre ni remanencia. El ejemplo es sintético y de autoría
propia. Un residuo pequeño no identifica un modelo geológico único. La aceptación
de campo y la ejecución en servidor permanecen cerradas.

## Preparar los datos

Configure `GEOPHYSICS_LOCAL_DATA_ROOT` con un directorio externo existente en E:.
Desde la raíz del repositorio, use el Python del entorno de cálculo.

```powershell
$env:GEOPHYSICS_LOCAL_DATA_ROOT = 'E:\_Datos\CAOS_Geophysics'
$py = 'E:\_venvs\_Web_Projects__CAOS_Geophysics__.venv-pipeline\Scripts\python.exe'
& $py scripts/export_m04_intake_example.py --output-dir E:\_Datos\CAOS_Geophysics\m04-ejemplo
& $py data-pipeline/run_magnetic_survey.py intake --metadata E:\_Datos\CAOS_Geophysics\m04-ejemplo\metadata.json --table E:\_Datos\CAOS_Geophysics\m04-ejemplo\acquisition.csv --output-dir E:\_Datos\CAOS_Geophysics\m04-entrada
& $py data-pipeline/run_magnetic_survey.py run --request E:\_Datos\CAOS_Geophysics\m04-entrada\request.json --original E:\_Datos\CAOS_Geophysics\m04-entrada\observations.csv --output-dir E:\_Datos\CAOS_Geophysics\m04-resultado
```

Sustituya la identidad, derechos, cita, marco, campo, ruido, malla, prior y
partición por información comprobada. El origen y los vectores de malla y prior
son listas numéricas. Los límites y modelos inicial y de referencia admiten un
escalar o un valor por celda activa. Para magnitudes escalares el encabezado es
`row_id,group_id,easting_m,northing_m,up_m,qc_reason,value_nT,sd_value_nT`.
Para `secondary_enu_nT` use `E_nT,N_nT,U_nT,sd_E_nT,sd_N_nT,sd_U_nT` en las
últimas columnas. Con `recorded_utc` inserte `timestamp_utc` después de
`qc_reason`. Use UTF-8 y LF. Se conservan las filas excluidas con sus motivos
de control de calidad. La entrada admite desviaciones estándar diagonales.
Para covarianza completa consulte el [contrato](../design/features/m04-survey-inversion/contracts.md).

Conserve la tabla, los metadatos y el recibo con sus hashes. El CSV normalizado
es el original vinculado al cálculo. Ejecute
`python data-pipeline/run_magnetic_survey.py verify-intake --metadata <metadata.json> --table <acquisition.csv> --intake-dir <intake-dir>`
para reproducir y verificar los tres archivos. Revise geometría y derechos antes de ejecutar.
Se conservan los fallos de ajuste y se evalúa una sola vez la partición externa.
Al repetir `run` se verifican los recibos completos. Una evaluación interrumpida
con solo un registro de inicio se rechaza. El límite por ajuste es de 120 segundos
por defecto y la matriz completa puede tardar mucho más.

## Inspeccionar el resultado

Abra Workbench → Inspeccionar un resultado de inversión local M04. Seleccione
`m04-resultado/result-view.json` y `m04-entrada/observations.csv`. Examine residuos
con signo, grupos originales, susceptibilidad 3D, resolución y sensibilidad.
El navegador verifica hashes y muestra el cálculo exportado. La sensibilidad y
la resolución local no representan incertidumbre posterior. La ejecución no
establece validez de campo ni admisión en línea.
