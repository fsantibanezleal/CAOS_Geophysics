"""Trace synthetic solver stages. Run inside an externally resource-limited scope."""
import hashlib, importlib.util, json, os, resource, sys, tempfile, time
from pathlib import Path
import argparse
parser = argparse.ArgumentParser(description="Trace bounded synthetic solver stages")
parser.add_argument("--method", choices=("ert_ohm", "traveltime_sgt"), required=True)
parser.add_argument("--scratch", type=Path, required=True)
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
scratch = args.scratch.resolve()
if not scratch.is_dir() or scratch == root or root in scratch.parents:
    parser.error("scratch must be an existing directory outside the repository")
sys.path[:0]=[str(root/"scripts"),str(root/"data-pipeline")]
out=os.dup(1)
with open(os.devnull,"wb") as f:
 os.dup2(f.fileno(),1); os.dup2(f.fileno(),2)
t=time.monotonic()
def emit(label,**kw):
 os.write(out,(json.dumps(dict(stage=label,elapsed=round(time.monotonic()-t,3),
   peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,**kw))+"\n").encode())
import ert,traveltime,pygimli as pg
from pygimli.physics import ert as native
from pygimli.physics.ert.ertModelling import ERTModelling
import qualify_profile_dimension_boundary as fixture
pg.setThreadCount(1); pg.utils.noCache(True)
def wrap(obj,name,label):
 original=getattr(obj,name)
 count=0
 def call(*a,**kw):
  nonlocal count
  count+=1; n=count; start=time.monotonic()
  if n<=3 or n%16==0: emit("enter_"+label,call=n)
  result=original(*a,**kw)
  if n<=3 or n%16==0: emit("leave_"+label,call=n,seconds=round(time.monotonic()-start,3))
  return result
 setattr(obj,name,call)
wrap(native,"createInversionMesh","ert_mesh")
wrap(ert,"_ert_row_subset","ert_subset")
init=ERTModelling.__init__
def init_timed(self,*a,**kw):
 init(self,*a,**kw)
 wrap(self,"calculate","ert_calculate")
ERTModelling.__init__=init_timed
original=traveltime.bounded_dijkstra_fop
def make(*a,**kw):
 f=original(*a,**kw)
 cls=type(f)
 wrap(cls,"response","tt_response")
 wrap(cls,"createJacobian","tt_jacobian")
 return f
traveltime.bounded_dijkstra_fop=make
wrap(traveltime,"_invert_once","tt_inverse")
method=args.method
raw=fixture.fixture(method)
with tempfile.TemporaryDirectory(dir=scratch) as d:
 path=Path(d)/("input.ohm" if method=="ert_ohm" else "input.sgt")
 path.write_bytes(raw)
 emit("start",method=method)
 result=(ert if method=="ert_ohm" else traveltime).run(path,source_sha256=hashlib.sha256(raw).hexdigest(),
    **({} if method=="ert_ohm" else {"validation_policy":"supplied-whole-shot/v1"}))
 emit("done",status=result["inverse_status"])
