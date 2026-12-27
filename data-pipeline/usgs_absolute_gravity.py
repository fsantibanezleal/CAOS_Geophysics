"""Acquire and analyze the USGS Southwest Gravity Program measurement layer.

The published layer is an evolving service. Preserve response bytes and their
hashes; NAVD88 elevations are never treated as WGS84 ellipsoidal heights.
"""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
import statistics
from urllib.parse import urlencode
from urllib.request import Request, urlopen

SERVICE = "https://services.arcgis.com/v01gqwM5QqNysAAi/arcgis/rest/services/sgp_agdb_measurements/FeatureServer/0"
FIELDS = ("ObjectId", "Station", "Latitude__NAD83_", "Longitude__NAD83_", "Elevation__m_NAVD88_", "Date",
          "Time__UTC_", "Setup_height__cm_", "Transfer_height__cm_", "Gradient__microGal_cm_",
          "Gravity__microGal_", "Uncertainty__microGal_", "Set_Scatter__microGal_", "Number_of_sets")
SOURCE = "https://www.usgs.gov/data/southwest-gravity-program-absolute-gravity-database-updated-2026-10-30"


def digest(data):
    return sha256(data).hexdigest()


def fetch(url):
    # ArcGIS accepts form-encoded POST for large ID lists. Keep URLs bounded.
    endpoint, _, query = url.partition("?")
    request = Request(endpoint, data=query.encode("ascii"), headers={"Content-Type":"application/x-www-form-urlencoded", "User-Agent":"CAOS-Geophysics/1"})
    with urlopen(request, timeout=45) as response:
        data = response.read(16*1024*1024+1)
    if len(data)>16*1024*1024:
        raise ValueError("Service response exceeds 16 MiB")
    return data


def decode(raw):
    value = json.loads(raw)
    if not isinstance(value, dict) or "error" in value:
        raise ValueError("ArcGIS service returned an error")
    return value


def acquire(directory, transport=fetch, resume=False):
    directory = Path(directory).resolve()
    if (directory.exists() and not resume) or any((p / ".git").exists() for p in directory.parents):
        raise ValueError("Use a new directory outside Git repositories")
    if resume and (not directory.is_dir() or (directory/"manifest.json").exists()):
        raise ValueError("Resume requires an incomplete acquisition directory")
    directory.mkdir(parents=True,exist_ok=resume)
    receipts = []
    def get(name, url):
        path=directory/name
        raw = path.read_bytes() if resume and path.exists() else transport(url)
        value = decode(raw)
        if not path.exists(): path.write_bytes(raw)
        receipts.append(dict(name=name, bytes=len(raw), sha256=digest(raw), url=url))
        return value
    ids = get("ids.json", SERVICE+"/query?"+urlencode(dict(where="1=1", returnIdsOnly="true", f="json"))).get("objectIds")
    if not isinstance(ids,list) or not ids or len(ids)>100000 or any(type(i) is not int for i in ids) or len(set(ids))!=len(ids):
        raise ValueError("Invalid ArcGIS object ID inventory")
    rows=[]
    for start in range(0,len(ids),500):
        batch=sorted(ids)[start:start+500]
        page=get(f"page-{start//500:04d}.json", SERVICE+"/query?"+urlencode(dict(objectIds=",".join(map(str,batch)),
                 outFields=",".join(FIELDS),returnGeometry="false",f="json")))
        features=page.get("features")
        if not isinstance(features,list):raise ValueError("Missing ArcGIS features")
        part=[f["attributes"] for f in features]
        if sorted(r.get("ObjectId") for r in part)!=batch:raise ValueError("Incomplete or duplicate ArcGIS page")
        rows.extend(part)
    result=analyze(rows)
    (directory/"analysis.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    manifest=dict(schema="usgs-sgp-absolute-gravity-1", source=SOURCE, rights="CC0-1.0", service=SERVICE,
                  retrieved_utc=datetime.now(timezone.utc).isoformat(), responses=receipts,
                  analysis_sha256=digest((directory/"analysis.json").read_bytes()), complete=True)
    (directory/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    return manifest,result


def analyze(rows):
    """Retain each measurement and summarize repeated stations at equal transfer height."""
    seen=set(); groups=defaultdict(list); records=[]
    for row in sorted(rows,key=lambda r:r["ObjectId"]):
        if not set(FIELDS)<=row.keys() or type(row["ObjectId"]) is not int or row["ObjectId"] in seen:
            raise ValueError("Missing fields or duplicate object ID")
        seen.add(row["ObjectId"])
        sid=row["Station"]
        if not isinstance(sid,str) or not sid.strip():raise ValueError("Missing station identity")
        numeric=[row[k] for k in ("Latitude__NAD83_","Longitude__NAD83_","Elevation__m_NAVD88_","Transfer_height__cm_","Gravity__microGal_","Uncertainty__microGal_")]
        if any(type(v) not in (int,float) or not math.isfinite(v) for v in numeric):raise ValueError("Invalid measurement")
        lat,lon,elev,height,g,sd=numeric
        if not -90<=lat<=90 or not -180<=lon<=180 or sd<=0 or g<=0:raise ValueError("Invalid coordinates, gravity or uncertainty")
        timestamp=datetime.fromisoformat(row["Date"]+"T"+row["Time__UTC_"]+"+00:00").isoformat()
        rec=dict(id=row["ObjectId"],station=sid,latitude_nad83=lat,longitude_nad83=lon,elevation_navd88_m=elev,
                 transfer_cm=height,time_utc=timestamp,gravity_mgal=g/1000,sigma_mgal=sd/1000,
                 setup_cm=row["Setup_height__cm_"],gradient_microgal_cm=row["Gradient__microGal_cm_"],
                 scatter_microgal=row["Set_Scatter__microGal_"],sets=row["Number_of_sets"])
        records.append(rec);groups[(sid,lat,lon,elev,height)].append(rec)
    repeat=[]
    for key,items in sorted(groups.items()):
        items.sort(key=lambda r:(r["time_utc"],r["id"]))
        if len(items)<2:continue
        first=items[0]["gravity_mgal"]
        repeat.append(dict(station=key[0],latitude_nad83=key[1],longitude_nad83=key[2],elevation_navd88_m=key[3],transfer_cm=key[4],
                           measurement_ids=[r["id"] for r in items],delta_from_first_mgal=[r["gravity_mgal"]-first for r in items],
                           range_mgal=max(r["gravity_mgal"] for r in items)-min(r["gravity_mgal"] for r in items),
                           median_sigma_mgal=statistics.median(r["sigma_mgal"] for r in items)))
    return dict(schema="usgs-sgp-repeat-analysis-1",measurement_count=len(records),location_height_groups=len(groups),
                repeated_groups=len(repeat),records=records,repeat=repeat,
                limits=["NAD83 horizontal coordinates and NAVD88 elevations retained", "No WGS84 ellipsoidal conversion or inferred geoid",
                        "Differences include possible hydrological change and correlated errors", "No absolute inversion or geological truth established"])


def replay_acquisition(directory, manifest):
    """Verify the complete source inventory and independently rebuild the saved analysis."""
    directory = Path(directory)
    if (manifest.get("schema") != "usgs-sgp-absolute-gravity-1" or manifest.get("source") != SOURCE
            or manifest.get("service") != SERVICE or manifest.get("rights") != "CC0-1.0"
            or manifest.get("complete") is not True):
        raise ValueError("Invalid acquisition identity")
    entries = manifest.get("responses")
    if not isinstance(entries, list) or not 2 <= len(entries) <= 201:
        raise ValueError("Invalid response inventory")

    def read_entry(index, name, url):
        entry = entries[index]
        if entry.get("name") != name or entry.get("url") != url:
            raise ValueError("Response identity differs from acquisition contract")
        path = directory / name
        if path.stat().st_size > 16 * 1024 * 1024:
            raise ValueError("Response exceeds acquisition limit")
        data = path.read_bytes()
        if len(data) != entry.get("bytes") or digest(data) != entry.get("sha256"):
            raise ValueError("Response hash differs from receipt")
        return decode(data)

    ids = read_entry(0, "ids.json", SERVICE+"/query?"+urlencode(dict(where="1=1", returnIdsOnly="true", f="json"))).get("objectIds")
    if (not isinstance(ids, list) or not ids or len(ids)>100000 or any(type(i) is not int for i in ids)
            or len(set(ids)) != len(ids) or len(entries) != 1+(len(ids)+499)//500):
        raise ValueError("Invalid ArcGIS object ID inventory")
    rows = []
    for start in range(0, len(ids), 500):
        batch = sorted(ids)[start:start+500]
        url = SERVICE+"/query?"+urlencode(dict(objectIds=",".join(map(str,batch)), outFields=",".join(FIELDS), returnGeometry="false", f="json"))
        features = read_entry(1+start//500, f"page-{start//500:04d}.json", url).get("features")
        if not isinstance(features, list):
            raise ValueError("Missing ArcGIS features")
        part = [feature["attributes"] for feature in features]
        if sorted(row.get("ObjectId") for row in part) != batch:
            raise ValueError("Incomplete or duplicate ArcGIS page")
        rows.extend(part)
    return analyze(rows)


def export_view(directory, output):
    """Export compact CC0 observations only after verifying the acquisition receipt."""
    directory, output = Path(directory), Path(output)
    manifest=json.loads((directory/"manifest.json").read_text(encoding="utf-8"))
    raw=(directory/"analysis.json").read_bytes()
    if manifest.get("complete") is not True or digest(raw)!=manifest["analysis_sha256"]:
        raise ValueError("Analysis hash differs from acquisition receipt")
    analysis=json.loads(raw)
    replayed = replay_acquisition(directory, manifest)
    if json.dumps(analysis, sort_keys=True, allow_nan=False) != json.dumps(replayed, sort_keys=True, allow_nan=False):
        raise ValueError("Analysis differs from original response replay")
    value=dict(schema="usgs-sgp-view-1",source=manifest["source"],service=manifest["service"],rights=manifest["rights"],
               retrieved_utc=manifest["retrieved_utc"],analysis_sha256=manifest["analysis_sha256"],
               response_hashes=[{k:r[k] for k in ("name","bytes","sha256")} for r in manifest["responses"]],
               records=analysis["records"],repeat=analysis["repeat"],limits=analysis["limits"])
    with output.open("x",encoding="utf-8",newline="\n") as stream:
        json.dump(value,stream,separators=(",",":"),allow_nan=False);stream.write("\n")


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--output",required=True,type=Path);p.add_argument("--resume",action="store_true")
    p.add_argument("--export-view-from",type=Path);args=p.parse_args()
    if args.export_view_from:
        export_view(args.export_view_from,args.output);return
    manifest,result=acquire(args.output,resume=args.resume)
    print(json.dumps(dict(measurements=result["measurement_count"],repeated_groups=result["repeated_groups"],
                          analysis_sha256=manifest["analysis_sha256"])))


if __name__=="__main__":main()
