# Gravity station CSV ingestion

The project API and `data-pipeline/ingest_gravity_csv.py` share the bounded
gravity CSV reader in `app/processing_contract.py`. Both preserve source row order,
station IDs, XYZ coordinates, observations in mGal, positive per-station
standard deviations in mGal and optional acquisition group IDs. The API also
requires source rights and physical metadata and enforces ownership. The local
command does not create an authenticated project or infer a coordinate system.

For a source with columns `station,x,y,z,g,sigma,line`, run from the repository
root with the pipeline Python environment. Choose a new output path on E:.

```powershell
python data-pipeline/ingest_gravity_csv.py --input E:\_Datos\survey.csv --output E:\_Datos\survey-normalized.json --columns station x y z g sigma --group-column line
```

Omit `--group-column` when the CSV has only the six declared columns. The
reader rejects duplicate station IDs or coordinates, unexpected columns,
nonfinite values, nonpositive deviations, fewer than four stations and inputs
over the local 2 MiB / 4,096-row limits. The output includes the original byte
hash and declared column mapping. Keep the original file with the output.
Normalization does not apply gravity corrections or establish inversion eligibility.

The parity test `tests/api/test_gravity_ingest_parity.py` compares the local
reader against an authenticated upload and dataset creation on the same bytes,
with and without acquisition groups. This covers the declared station CSV
interchange. The older five-column numerical `ingest.py --csv` format is a
separate interface and does not retain station identities.
