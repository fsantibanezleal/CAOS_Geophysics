"""Compare an M03 NAD27/UTM 11N grid to the pinned USGS Amargosa GXF."""
import argparse
import gzip
import hashlib
import json
import re
from pathlib import Path

import numpy as np
from pyproj import Transformer
from scipy.interpolate import RegularGridInterpolator

GXF_SHA256 = '6545ab08e694bc661c053ea524d991e36954fe050dcb4bfe4f5c00b36d9815f6'
GRID_SHIFT_SHA256 = 'c7d587e0d0b39b9f46c7de850b9a6a468c17b7139f82a313aa43aa4a64d94fa8'
SHIFT_NAME = 'us_noaa_nadcon5_nad27_nad83_1986_conus.tif'


def read_user_gxf(body):
    """Read the same bounded, metric, uncompressed GXF subset as the browser."""
    if not body or len(body)>32*1048576:
        raise ValueError('GXF must contain at most 32 MiB')
    lines=body.decode('ascii').splitlines()
    fields={}
    key=None
    for index,line in enumerate(lines):
        line=line.strip()
        if line=='#GRID':
            break
        if line.startswith('#'):
            key=line[1:].upper()
            if key in fields:
                raise ValueError('Duplicate GXF header')
            fields[key]=[]
        elif key and line:
            fields[key].append(line)
    else:
        raise ValueError('Missing GXF grid')
    def scalar(name,default=None):
        if name not in fields and default is not None:
            return default
        v=fields.get(name,[])
        if len(v)!=1:
            raise ValueError('Invalid GXF '+name)
        n=float(v[0])
        if not np.isfinite(n):
            raise ValueError('Nonfinite GXF '+name)
        return n
    nx,ny=scalar('POINTS'),scalar('ROWS')
    x,y=scalar('XORIGIN',0),scalar('YORIGIN',0)
    dx,dy=scalar('PTSEPARATION',1),scalar('RWSEPARATION',1)
    if (scalar('GTYPE',0)!=0 or scalar('SENSE',1)!=1 or scalar('ROTATION',0)!=0
            or nx!=int(nx) or ny!=int(ny) or min(nx,ny)<2 or nx*ny>2_000_000 or min(dx,dy)<=0):
        raise ValueError('Unsupported GXF geometry or compression')
    unit=' '.join(fields.get('UNIT_LENGTH',[]))
    if unit and not re.fullmatch(r'm\s*,\s*1(?:\.0*)?',unit):
        raise ValueError('GXF coordinates must be in metres')
    transform=' '.join(fields.get('TRANSFORM',['1 0']))
    parts=re.fullmatch(r'([^,\s]+)[,\s]+([^,\s]+)(?:[,\s]+(?:"([^"]*)"|([^,\s]+)))?',transform)
    if not parts or ((parts[3] or parts[4]) and (parts[3] or parts[4]).lower()!='nt'):
        raise ValueError('Invalid GXF nT transform')
    scale,offset=float(parts[1]),float(parts[2])
    if not np.isfinite([scale,offset]).all() or scale==0:
        raise ValueError('Invalid GXF transform')
    tokens=' '.join(line.strip() for line in lines[index+1:] if line.strip() and not line.strip().startswith('$')).split()
    if len(tokens)!=int(nx*ny):
        raise ValueError('Invalid GXF grid length')
    values=np.array([float(token) for token in tokens],dtype=np.float64)
    if not np.isfinite(values).all():
        raise ValueError('Nonfinite GXF values')
    dummy=scalar('DUMMY',float('inf'))
    missing=values==dummy
    values=values*scale+offset
    if not np.isfinite(values[~missing]).all():
        raise ValueError('GXF transform overflow')
    values[missing]=np.nan
    return x+dx*np.arange(int(nx)),y+dy*np.arange(int(ny)),values.reshape(int(ny),int(nx))


def compare_user_gxf(result, body, *, reference_crs, height_reference, quantity):
    """Compare a declared common-frame reference without datum or height conversion."""
    frame=result.get('configuration',{}).get('frame',{})
    source=result.get('source',{})
    if (result.get('schema')!='magnetic-flightline-process-result-2' or
            not reference_crs or reference_crs!=frame.get('crs') or
            not height_reference or height_reference!=source.get('sensor_height_reference') or
            not quantity or quantity!=source.get('value_quantity') or source.get('value_unit')!='nT'):
        raise ValueError('Matching declared CRS, height reference, quantity and nT are required')
    rx,ry,reference=read_user_gxf(body)
    grid=result['grid']
    x,y=np.asarray(grid['x_easting_m']),np.asarray(grid['y_northing_m'])
    values,mask=np.asarray(grid['values'],dtype=float),np.asarray(grid['support_mask'],dtype=bool)
    if (x.ndim!=1 or y.ndim!=1 or values.shape!=(len(y),len(x)) or mask.shape!=values.shape
            or values.size>250000 or not np.isfinite(values[mask]).all()
            or not np.isfinite(x).all() or not np.isfinite(y).all()):
        raise ValueError('Invalid local grid')
    xx,yy=np.meshgrid(x,y)
    # Match the browser's four-corner rule even on exact grid boundaries.
    u=(xx-rx[0])/(rx[1]-rx[0])
    v=(yy-ry[0])/(ry[1]-ry[0])
    inside=mask&(u>=0)&(v>=0)&(u<=len(rx)-1)&(v<=len(ry)-1)
    a=np.clip(np.floor(u),0,len(rx)-2).astype(int)
    b=np.clip(np.floor(v),0,len(ry)-2).astype(int)
    z=np.stack([reference[b,a],reference[b,a+1],reference[b+1,a],reference[b+1,a+1]])
    valid=inside&np.isfinite(z).all(axis=0)
    if not valid.any():
        raise ValueError('No finite overlapping cells')
    du,dv=u-a,v-b
    predicted=(1-dv)*((1-du)*z[0]+du*z[1])+dv*((1-du)*z[2]+du*z[3])
    delta=values[valid]-predicted[valid]
    differences=[[float(values[j,i]-predicted[j,i]) if valid[j,i] else None
                  for i in range(len(x))] for j in range(len(y))]
    return dict(compared=int(valid.sum()),excluded=int((mask&~valid).sum()),mean=float(delta.mean()),
                mae=float(np.abs(delta).mean()),rmse=float(np.sqrt(np.mean(delta**2))),differences=differences)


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
