import { zipSync, strToU8 } from "fflate";
import { parseSegyTraceQc, type SegyQc } from "./segy-trace-qc";

export type FwiPreparation = { id: string; citation: string; rights: "owner-permitted" | "CC0" | "CC-BY";
  scope: "owner-provided" | "synthetic-control"; frequency: number; beta: number; iterations: number;
  depth: boolean; amplitude: boolean; wavelet: boolean };
const reject = (): never => { throw new Error("Unsupported acoustic preparation or declaration"); };
const sha = async (bytes: Uint8Array<ArrayBuffer>) => Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)),
  n => n.toString(16).padStart(2, "0")).join("");
const canonical = (value: unknown, key = ""): string => {
  if (Array.isArray(value)) return `[${value.map((item, index) => canonical(item,
    key === "receivers_m" ? "receiver" : key === "receiver" && index === 0 ? "receiver_x" : "")).join(",")}]`;
  if (value !== null && typeof value === "object") return `{${Object.entries(value).sort(([a],[b])=>a<b?-1:a>b?1:0)
    .map(([key,item])=>`${JSON.stringify(key)}:${canonical(item,key)}`).join(",")}}`;
  if ((key === "frequency_hz" || key === "receiver_x") && typeof value === "number" && Number.isInteger(value)) return `${value}.0`;
  return JSON.stringify(value).replace(/[\u007f-\uffff]/g, char => `\\u${char.charCodeAt(0).toString(16).padStart(4,"0")}`);
};

/** Prepare the same restricted acquisition as the local Python converter. No inverse is run. */
export async function prepareSegyFwi(buffer: ArrayBuffer, qc: SegyQc, initial: ArrayBuffer, p: FwiPreparation) {
  const count = qc.trace_count / 3, samples = qc.samples_per_trace;
  if (qc.sample_format_code !== 5 || qc.interval_us !== 500 || ![20,40].includes(count) ||
      !Number.isInteger(samples) || samples < 512 || samples > 3200 || initial.byteLength !== 96*128*4 ||
      !/^[A-Za-z0-9_-]{1,64}$/.test(p.id) || !p.citation.trim() || p.citation.length > 2048 ||
      !["owner-permitted","CC0","CC-BY"].includes(p.rights) || !["owner-provided","synthetic-control"].includes(p.scope) ||
      !Number.isFinite(p.frequency) || p.frequency < 4 || p.frequency > 12 || !Number.isFinite(p.beta) || p.beta < .0001 || p.beta > .1 ||
      !Number.isInteger(p.iterations) || p.iterations < 1 || p.iterations > 100 || !p.depth || !p.amplitude || !p.wavelet) return reject();
  if (buffer.byteLength !== 3600 + 3*count*(240+4*samples)) return reject();
  const sourceHash = await sha(new Uint8Array(buffer));
  if (sourceHash !== qc.source_sha256) return reject();
  // Re-read headers from the hashed bytes rather than trusting a caller's trace inventory.
  qc = parseSegyTraceQc(buffer, {sha256:sourceHash,sources:3,receivers:count,intervalUs:500,samples,scalar:qc.coordinate_scalar}, sourceHash);
  const sources = [[300,75],[800,75],[1275,75]];
  const receivers = Array.from({length:count},(_,i)=>[Math.trunc(6+114*i/(count-1))*12.5,75]);
  const output = new Uint8Array(3*count*samples*4), out = new DataView(output.buffer), input = new DataView(buffer);
  const start = new DataView(initial);
  for(let i=0;i<96*128;i++) { const value=start.getFloat32(4*i,true); if(!Number.isFinite(value)||value<=1400||value>=4400)return reject(); }
  const seen = new Set<number>(), energy = [0,0];
  for(const trace of qc.traces) {
    const shot = sources.findIndex(s=>s[0]===trace.source_xy_m[0]&&trace.source_xy_m[1]===0);
    const receiver = receivers.findIndex(r=>r[0]===trace.receiver_xy_m[0]&&trace.receiver_xy_m[1]===0);
    if(shot<0||receiver<0||seen.has(shot*count+receiver))return reject();
    seen.add(shot*count+receiver);
    const offset=3600+trace.index*(240+4*samples)+240;
    for(let t=0;t<samples;t++) {
      const value=input.getFloat32(offset+4*t,false); if(!Number.isFinite(value)||Math.abs(value)>1e12)return reject();
      out.setUint32(4*((shot*count+receiver)*samples+t),input.getUint32(offset+4*t,false),true);
      energy[Number(receiver%5===2)]+=value*value;
    }
  }
  if(seen.size!==3*count||Math.min(...energy)<=0) return reject();
  const initialBytes=new Uint8Array(initial);
  const descriptor=async(bytes:Uint8Array<ArrayBuffer>,shape:number[],units:string)=>({shape,dtype:"float32-le",units,bytes:bytes.length,sha256:await sha(bytes)});
  const request={schema:"geophysics.fwi-user-data/v1",id:p.id,source:{citation:p.citation,rights:p.rights,scope:p.scope},
    acquisition:{frame:"local-x-z-down",spacing_m:12.5,dt_s:.0005,sources_m:sources,receivers_m:receivers,
      wavelet:"Ricker-peak-at-1.5-over-f",amplitude_convention:"Deepwave-scalar-point-source"},
    observed:await descriptor(output,[3,count,samples],"point-source-amplitude"),initial:await descriptor(initialBytes,[96,128],"m/s"),
    parameters:{frequency_hz:p.frequency,beta:p.beta,iterations_per_stage:p.iterations}};
  const requestBytes=strToU8(canonical(request));
  const receipt={schema:"geophysics.segy-fwi-browser-preparation/v1",source_sha256:sourceHash,
    request_sha256:await sha(requestBytes),initial_sha256:request.initial.sha256,observed_sha256:request.observed.sha256,
    operator_declarations:{source_and_receiver_depth_m:75,wavelet:"Ricker-peak-at-1.5-over-f",amplitude:"Deepwave-scalar-point-source"},
    inversion_performed:false,truth:null};
  return {archive:zipSync({"input/request.json":requestBytes,"input/observed.f32":output,"input/initial.f32":initialBytes,
    "browser-preparation.json":strToU8(JSON.stringify(receipt,null,2))},{level:0}),receipt};
}
