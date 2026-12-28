"""Inspect admitted M11 development geometry and training sensitivity without fitting."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time

sys.dont_write_bytecode=True
parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
for name in ('data-root','development','output','scratch-root'):
    parser.add_argument('--'+name,required=True)
args=parser.parse_args()
scratch=Path(args.scratch_root)
if not scratch.is_absolute(): raise ValueError('Absolute external scratch required')
for parent in reversed((scratch,*scratch.parents)):
    info=parent.lstat()
    if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
            or getattr(info,'st_file_attributes',0)&stat.FILE_ATTRIBUTE_REPARSE_POINT or (parent/'.git').exists()):
        raise ValueError('Ordinary external scratch required')
os.environ.update(TEMP=str(scratch),TMP=str(scratch),NUMBA_CACHE_DIR=str(scratch/'numba'),MPLCONFIGDIR=str(scratch/'mpl'))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'data-pipeline'))

import joint_survey_intake as intake
import joint_survey_sensitivity as sensitivity
from joint_survey_serialization import _external, local_joint_data_root


def main():
    root=local_joint_data_root(args.data_root)
    development=_external(args.development,existing=True)
    output=_external(args.output)
    if (development==root or not development.is_relative_to(root) or output==root
            or not output.is_relative_to(root) or output.is_relative_to(development)
            or output.is_relative_to(scratch) or scratch.is_relative_to(development)):
        raise ValueError('Use disjoint development, output and scratch paths under the declared data boundary')
    if output.exists(): raise FileExistsError('Exclusive output required')
    start=time.perf_counter()
    admitted=intake.load_joint_development(str(development))
    report=sensitivity.joint_development_sensitivity(admitted['survey_request'],admitted['development'])
    report['input_bindings']=admitted['bindings']
    report['source_sha256']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in
        (Path(__file__),Path(sensitivity.__file__),Path(intake.__file__),Path(sensitivity.compiled.__file__))}
    report['elapsed_seconds']=time.perf_counter()-start
    with output.open('x',encoding='utf-8',newline='\n') as stream:
        json.dump(report,stream,indent=2,allow_nan=False); stream.write('\n')
    print(json.dumps({'output':str(output),'plan_sha256':report['plan_sha256'],
        'ranks':{m:report['modalities'][m]['rank'] for m in ('gravity','magnetic')}}))


if __name__=='__main__': main()
