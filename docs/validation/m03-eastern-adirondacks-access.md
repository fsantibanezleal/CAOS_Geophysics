# Eastern Adirondacks access and M03 correction boundary

The [USGS release](https://doi.org/10.5066/F72R3PT0) resolves to ScienceBase
item `5829ce3fe4b01fad8721b548`. Its [magnetic child](https://www.sciencebase.gov/catalog/item/582b9457e4b0c253be072a40?format=json)
lists `EAdirondacksMag.csv` at 334,803,859 bytes. The official
[download](https://www.sciencebase.gov/catalog/file/get/582b9457e4b0c253be072a40?f=__disk__91%2Fc0%2F5a%2F91c05a4c3b41a60236e918fa1f7f9995d6906614)
returned HTTP 200 to a HEAD request. The body transfer stalled without a
completed file and a bounded read timed out. No complete CSV hash or field
QC result was established. The attempted transfer was stopped.

The [USGS metadata](https://data.usgs.gov/datacatalog/metadata/USGS.582b9457e4b0c253be072a40.xml)
and [dictionary](https://www.sciencebase.gov/catalog/file/get/582b9457e4b0c253be072a40?name=DataDefinitions_Mag.csv)
identify `RAWMAG` as compensated total field, `LRAWMAG` as lag corrected,
`LEVMAG` and `MLEVMAG` as levelled channels, and `RESMAG` as
`MLEVMAG - IGRF`. The metadata describes diurnal correction and control-line
levelling. Base channels alone do not establish an aligned reference level,
uncertainties or the processing state of an arbitrary exported channel.
Use the declared residual for QC when appropriate. The release does not
justify applying the reference correction again.

The browser correction workflow now requires a declaration that the supplied
total field precedes both reference removals and that channels are aligned.
The declaration accompanies the correction receipt. A declared shared base
reference is checked and retained in the exported and handed-off receipt.
The M03 interpolator remains unweighted. The focused numerical controls use
authored values and verify the shared variance of the mean and rejection of
processed inputs. Field validation remains open until the full source can be
downloaded, hashed and examined.
