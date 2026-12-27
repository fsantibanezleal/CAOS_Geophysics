# Ivrea gravity stations

The [Ivrea data release](https://doi.org/10.5281/zenodo.10075734) by Scarponi et al.
is CC BY 4.0. The associated [GJI paper](https://doi.org/10.1093/gji/ggaa263)
describes the regional investigation. The [source manifest](../../data/m02-ivrea-source.json)
pins the original 16,013-byte file and the browser projection.

Open **Explore Ivrea gravity stations** in the workbench. Select elevation,
observed gravity, free-air anomaly or Bouguer anomaly, then select a station to
inspect its values. The 206 records preserve the provider's source indices,
including the gap between indices 6 and 8. Geographic map scaling approximates
local distances using the cosine of latitude.

```powershell
python data-pipeline/gravity_ivrea.py --source E:\_Datos\CAOS_Geophysics\sources\m02-ivrea-10075734\Scarponi_et_al_2020_Gravity_Data.txt --output E:\_Temp\ivrea-audit.json
```

Download the exact original from the manifest URL. The command verifies its
hash and creates a new output. Set `GEOPHYSICS_IVREA_SOURCE` to the source
directory to run the original-byte reproduction test.

The release reports a 1 mGal uncertainty for data and products. Its text does
not establish a per-station covariance or explicit receiver-height datum.
Free-air and Bouguer values are already reduced. They cannot be treated as raw
absolute gravity or as independent density truth. The explorer does not admit
these records to a field inversion.

The interactive comparison plots published FA − BA against elevation and the
infinite-slab estimate 2πGρh, converted from m/s² to mGal. Change the comparison
density to move the slab line. The points remain the published differences.
At 2,670 kg/m³, the 206 differences minus the slab estimate range from
−42.3415 to −0.9440 mGal, with mean −13.9450 mGal and RMS 16.9963 mGal.
These descriptive differences can include different reduction conventions,
curvature and terrain. They are not a measured terrain correction or an
independent test of the published density model.
