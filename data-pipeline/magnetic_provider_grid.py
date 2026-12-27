"""Compare an M03 NAD27/UTM 11N grid to the pinned USGS Amargosa GXF."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
from pyproj import Transformer
from scipy.interpolate import RegularGridInterpolator

GXF_SHA256 = '6545ab08e694bc661c053ea524d991e36954fe050dcb4bfe4f5c00b36d9815f6'
GRID_SHIFT_SHA256 = 'c7d587e0d0b39b9f46c7de850b9a6a468c17b7139f82a313aa43aa4a64d94fa8'
SHIFT_NAME = 'us_noaa_nadcon5_nad27_nad83_1986_conus.tif'


def verified(path, digest, limit):
    with Path(path).open('rb') as stream:
        body = stream.read(limit+1)
    if len(body)>limit or hashlib.sha256(body).hexdigest()!=digest:
        raise ValueError('Provider asset identity mismatch')
    return body


def read_amargosa_gxf(path):
    body = verified(path, GXF_SHA256, 3*1048576)
    import io
    with gzip.GzipFile(fileobj=io.BytesIO(body)) as compressed:
        raw = compressed.read(40*1048576+1)
    if len(raw)>40*1048576:
        raise ValueError('Expanded GXF exceeds bound')
    header, marker, values = raw.decode('ascii').partition('#GRID')
    if not marker:
        raise ValueError('Missing GXF grid')
    lines = [line.strip() for line in header.splitlines()]
    def field(name):
        return lines[lines.index('#'+name)+1]
    expected = {'POINTS':'1376','ROWS':'1327','SENSE':'1','XORIGIN':'499000','YORIGIN':'3964200',
                'ROTATION':'0','PTSEPARATION':'100','RWSEPARATION':'100','TRANSFORM':'1 0','DUMMY':'-1e32'}
    if any(field(k)!=v for k,v in expected.items()) or 'NAD83 / UTM zone 11N' not in header:
        raise ValueError('Unexpected GXF geometry or transform')
    data = np.fromstring(values, sep=' ', dtype=np.float64)
    if data.size!=1376*1327 or not np.isfinite(data).all():
        raise ValueError('Invalid GXF values')
    data = data.reshape(1327,1376)
    data[data == -1e32] = np.nan
    return data


def compare(result, gxf_path, shift_path, *, include_samples=False):
    if result.get('schema') not in ('magnetic-flightline-process-result-1','magnetic-flightline-process-result-2'):
        raise ValueError('Expected M03 result')
    if result.get('configuration',{}).get('frame',{}).get('crs') != 'EPSG:26711 (NAD27 / UTM zone 11N)':
        raise ValueError('Expected declared NAD27 / UTM 11N')
    if result.get('source',{}).get('value_unit')!='nT':
        raise ValueError('Expected nT')
    verified(shift_path, GRID_SHIFT_SHA256, 1048576)
    provider = read_amargosa_gxf(gxf_path)
    pipeline = (f'+proj=pipeline +step +inv +proj=utm +zone=11 +ellps=clrk66 '
                f'+step +proj=hgridshift +grids={Path(shift_path).resolve().as_posix()} '
                '+step +proj=utm +zone=11 +ellps=GRS80')
    transform = Transformer.from_pipeline(pipeline)
    grid = result['grid']
    x,y = np.asarray(grid['x_easting_m']), np.asarray(grid['y_northing_m'])
    values, mask = np.asarray(grid['values'],dtype=float), np.asarray(grid['support_mask'],dtype=bool)
    if (x.ndim!=1 or y.ndim!=1 or values.shape!=(len(y),len(x)) or mask.shape!=values.shape or
            values.size>250000 or not np.isfinite(values).all()):
        raise ValueError('Invalid bounded M03 grid')
    xx,yy = np.meshgrid(x,y)
    east,north = transform.transform(xx[mask],yy[mask],errcheck=True)
    interpolator = RegularGridInterpolator((3964200+100*np.arange(1327),499000+100*np.arange(1376)),
                                          provider,bounds_error=False,fill_value=np.nan)
    reference = interpolator(np.column_stack((north,east)))
    valid = np.isfinite(reference)
    delta = values[mask][valid]-reference[valid]
    if not delta.size:
        raise ValueError('No supported provider-grid overlap')
    receipt = dict(schema='amargosa-provider-grid-comparison-1',providerSha256=GXF_SHA256,
        datumGridSha256=GRID_SHIFT_SHA256,source=result['source'],supportedLocal=int(mask.sum()),
        compared=int(valid.sum()),excluded=int((~valid).sum()),mean_nt=float(delta.mean()),
        mae_nt=float(np.abs(delta).mean()),rmse_nt=float(np.sqrt(np.mean(delta**2))),
        interpretation='Local Delaunay minus USGS minimum-curvature grid, sampled bilinearly after NADCON5 transformation. Different processing and support; no equivalence or geological accuracy claim.')
    if include_samples:
        ref_grid, delta_grid = np.full(values.shape,np.nan), np.full(values.shape,np.nan)
        selected = np.flatnonzero(mask)[valid]
        ref_grid.flat[selected] = reference[valid]
        delta_grid.flat[selected] = delta
        def nullable(array):
            return [[float(v) if np.isfinite(v) else None for v in row] for row in array]
        receipt['samples'] = dict(x_easting_m=x.tolist(),y_northing_m=y.tolist(),
            provider_nt=nullable(ref_grid),difference_nt=nullable(delta_grid))
    return receipt


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('result','gxf','shift','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--include-samples',action='store_true')
    args=parser.parse_args()
    try:
        with args.result.open('rb') as stream:
            body=stream.read(256*1048576+1)
        if len(body)>256*1048576:
            raise ValueError('Result exceeds bound')
        receipt=compare(json.loads(body),args.gxf,args.shift,include_samples=args.include_samples)
        receipt['parentResultSha256']=hashlib.sha256(body).hexdigest()
        with args.output.open('x',encoding='utf-8',newline='\n') as stream:
            json.dump(receipt,stream,allow_nan=False,indent=2)
    except (OSError,ValueError,KeyError,TypeError) as error:
        parser.exit(2,f'Comparison failed: {error}\n')


if __name__=='__main__':
    main()
