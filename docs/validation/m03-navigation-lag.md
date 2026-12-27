# M03 navigation lag alignment

The local CLI and browser align a delayed total-field anomaly with navigation
on the same time base. A positive lag assigns field(t) to navigation(t − lag).
This convention must be checked against the acquisition system's timing and
independent lag calibration. The method does not estimate lag from the survey.
Navigation coordinates and sensor elevation are linearly interpolated within
the same line. Samples outside navigation support or across a gap exceeding
the supplied limit are excluded and recorded. Values are unchanged. The
operator must establish the projected CRS, elevation datum and lever arm.

The input header is `line_id,line_role,sample_order,time_s,easting_m,northing_m,sensor_height_m,value_nt`.
Time and order must increase strictly within each line. The browser runs
locally with a 16 MiB and 25,000-row bound. The aligned CSV can be handed to
the M03 QC workbench; the alignment receipt retains the original digest,
settings, exclusions and navigation reference. Export it with the QC result.

```powershell
python data-pipeline/magnetic_lag.py --input E:\_Datos\survey.csv --output E:\_Temp\lag-receipt.json --lag-s 0.5 --max-gap-s 1.5
```

The native command writes a new receipt and refuses overwrite. Tests use an
analytic straight-line trajectory with fractional delay, an unsupported gap,
and separate line boundaries. These controls establish interpolation behavior.
They do not establish a measured lag or field accuracy for Amargosa.
