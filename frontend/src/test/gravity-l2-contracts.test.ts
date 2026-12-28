import {zipSync,strToU8} from "fflate";
import {describe,expect,it,vi} from "vitest";
import {ApiClient} from "../api/client";
import {GravityL2ProcessingApi,verifyGravityL2Bundle} from "../api/gravity-l2-processing";
import {bindGravityL2Result,GRAVITY_L2_METHOD,parseGravityL2Job,parseGravityL2Result} from "../api/gravity-l2-contracts";
import {id} from "./fixtures/processing";

import {m02Fixture,canonical} from "./fixtures/gravity-l2";
describe("uploaded gravity M02 ordinary-L2 contracts",()=>{
 it("reopens only the selected successful M02 job's intact saved ZIP",async()=>{
  const f=m02Fixture();
  await expect(verifyGravityL2Bundle(f.bundle,f.job,f.dataset,f.receipt)).resolves.toEqual(f.result);
  await expect(verifyGravityL2Bundle(f.bundle,{...f.job,job_id:id(99)},f.dataset,f.receipt)).rejects.toThrow();
  await expect(verifyGravityL2Bundle(f.bundle,{...f.job,state:"failed"},f.dataset,f.receipt)).rejects.toThrow();
  await expect(verifyGravityL2Bundle(f.bundle,f.job,f.dataset,{...f.receipt,project_id:id(99)})).rejects.toThrow();
  const members=await import("fflate");
  const files=members.unzipSync(new Uint8Array(await f.bundle.arrayBuffer()));
  files["result.json"]=strToU8(canonical({...f.result,engine_sha256:"f".repeat(64)}));
  const altered=new Blob([Uint8Array.from(zipSync(files,{level:0})).buffer]);
  await expect(verifyGravityL2Bundle(altered,f.job,f.dataset,f.receipt)).rejects.toThrow();
 });
 it("parses an admitted job and rejects parameter, source, identity, shape and hash drift",async()=>{
  const f=m02Fixture();expect(parseGravityL2Job(f.job).method_id).toBe(GRAVITY_L2_METHOD);expect((await parseGravityL2Result(f.result)).gravity_l2.outer_evaluation.wrms).toBe(2);
  expect(()=>parseGravityL2Job({...f.job,request:{...f.job.request,raw_sha256:"x"}})).toThrow();expect(()=>parseGravityL2Job({...f.job,request:{...f.job.request,parameters:{...f.parameters,split:{...f.parameters.split,seed:4}}}})).toThrow();expect(()=>parseGravityL2Job({...f.job,request:{...f.job.request,parameters:{...f.parameters,prior:{...f.parameters.prior,basis:"x".repeat(1025)}}}})).toThrow();
  for(const mutate of [(r:any)=>r.gravity_l2.calibration.predictions.gz_up_mgal.data[0]=99,(r:any)=>r.gravity_l2.outer_evaluation.rows.shape=[3],(r:any)=>r.gravity_l2.source.raw_sha256="f".repeat(64),(r:any)=>r.gravity_l2.field_truth={model:[]}]){const bad=structuredClone(f.result);mutate(bad);await expect(parseGravityL2Result(bad)).rejects.toThrow();}
  const badTyped=structuredClone(f.result);badTyped.gravity_l2.calibration.final_solve.model_kg_m3.sha256="0".repeat(64);await expect(parseGravityL2Result(badTyped)).rejects.toThrow();const badNested=structuredClone(f.result);badNested.gravity_l2.plan.geometry.active_cell_bounds_m.data=badNested.gravity_l2.plan.geometry.active_cell_bounds_m.data.flat();await expect(parseGravityL2Result(badNested)).rejects.toThrow();const badSource=structuredClone(f.result);badSource.gravity_l2.source.source_id=id(44);await expect(parseGravityL2Result(badSource)).rejects.toThrow();
  expect(()=>bindGravityL2Result(f.result,f.job,{...f.dataset,parent_raw_sha256:"f".repeat(64)},f.receipt)).toThrow();expect(()=>bindGravityL2Result(f.result,{...f.job,job_id:id(77)},f.dataset,f.receipt)).toThrow();expect(()=>bindGravityL2Result({...f.result,dataset_id:id(99)},f.job,f.dataset,f.receipt)).toThrow();expect(()=>bindGravityL2Result({...f.result,implementation_sha256:{...f.result.implementation_sha256,inverse:"f".repeat(64)}},f.job,f.dataset,f.receipt)).toThrow();
 });
 it("submits only the typed M02 request and verifies result plus ZIP round trip",async()=>{
  const f=m02Fixture(),fetcher=vi.fn(async(input:RequestInfo|URL,init?:RequestInit)=>{const url=String(input);if(url.endsWith("/api/auth/csrf"))return new Response(JSON.stringify({csrf_token:"csrf"}),{status:200,headers:{"content-type":"application/json"}});if(url.endsWith("/jobs"))return new Response(JSON.stringify(f.job),{status:200,headers:{"content-type":"application/json"}});if(url.endsWith("/result"))return new Response(canonical(f.result),{status:200,headers:{"content-type":"application/json"}});if(url.endsWith("/export"))return new Response(await f.bundle.arrayBuffer(),{status:200,headers:{"content-type":"application/zip"}});throw new Error(`unexpected ${init?.method??"GET"} ${url}`);});vi.stubGlobal("fetch",fetcher);
  try{const api=new GravityL2ProcessingApi(new ApiClient("https://unit.test"));const submitted=await api.submitGravityL2(f.receipt.project_id,f.receipt,f.parameters);expect(submitted.job_id).toBe(f.job.job_id);const body=JSON.parse(String(fetcher.mock.calls[1][1]?.body));expect(body).toEqual({dataset_id:f.receipt.dataset_id,method_id:GRAVITY_L2_METHOD,parameters:f.parameters});const result=await api.gravityL2Result(f.receipt.project_id,f.job,f.dataset,f.receipt);expect(result.gravity_l2.outer_evaluation.rows.data).toEqual([1,3]);await expect(api.gravityL2Export(f.receipt.project_id,f.job,f.dataset,f.receipt)).resolves.toBeInstanceOf(Blob);}finally{vi.unstubAllGlobals();}
 });
 it("requests native fit inspection through the owned same-origin API and rejects wire drift",async()=>{
  const f=m02Fixture(),fetcher=vi.fn(async(input:RequestInfo|URL)=>{const url=new URL(String(input));expect(url.origin).toBe("https://unit.test");expect(url.pathname).toBe(`/api/projects/${f.receipt.project_id}/jobs/${f.job.job_id}/inspection`);expect(url.searchParams.get("fit_index")).toBe("24");expect(url.searchParams.get("frame_index")).toBe("0");return new Response("{}",{status:200,headers:{"content-type":"application/json"}});});vi.stubGlobal("fetch",fetcher);
  try{const api=new GravityL2ProcessingApi(new ApiClient("https://unit.test"));await expect(api.gravityL2Inspect(f.receipt.project_id,f.job,"2".repeat(64),24,0)).rejects.toThrow("gravity survey view");expect(fetcher).toHaveBeenCalledTimes(1);}finally{vi.unstubAllGlobals();}
 });
});
