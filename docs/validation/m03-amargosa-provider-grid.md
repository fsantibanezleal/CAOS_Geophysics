# Amargosa comparison with the USGS provider grid

The [USGS report](https://doi.org/10.3133/ofr2000188) describes a
minimum-curvature grid. The [GXF specification](https://files.seequent.com/MySeequent/technical-notes/gxfr3d9_1.pdf)
defines the origin and storage sense. The pinned file uses sense +1, 100 m
spacing, zero rotation, NAD83 / UTM 11N and dummy value −1e32.
The comparison transforms the local NAD27 / UTM 11N cell centres with the
pinned [PROJ NADCON5 grid](https://cdn.proj.org/us_noaa_nadcon5_nad27_nad83_1986_conus.tif),
then samples the USGS grid bilinearly. Cells lacking either local support or
provider interpolation support are excluded.

The [USGS GXF archive](https://pubs.usgs.gov/of/2000/of00-188/data/amargosa.gxf.gz)
has SHA-256 `6545ab08e694bc661c053ea524d991e36954fe050dcb4bfe4f5c00b36d9815f6`.
The datum grid SHA-256 is
`c7d587e0d0b39b9f46c7de850b9a6a468c17b7139f82a313aa43aa4a64d94fa8`.
The committed comparison binds the local M03 result and both source assets.
For the selected ROI, 2,101 cells overlap, with mean difference −5.467 nT,
MAE 17.211 nT and RMSE 23.329 nT, local minus provider. The local Delaunay
grid uses selected representative tracks. These differences include source
selection, interpolation and support differences. They do not establish
geological accuracy or equivalence to the provider's processing.

```powershell
python data-pipeline/magnetic_provider_grid.py --result data/derived/field/amargosa/amargosa-m03-20261111.json --gxf E:\_Datos\CAOS_Geophysics\data\downloads\usgs-ofr-00-188\amargosa.gxf.gz --shift E:\_Datos\CAOS_Geophysics\data\downloads\usgs-ofr-00-188\us_noaa_nadcon5_nad27_nad83_1986_conus.tif --include-samples --output E:\_Temp\amargosa-comparison.json
```
