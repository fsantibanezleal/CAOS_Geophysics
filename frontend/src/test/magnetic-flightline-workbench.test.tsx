import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiClient } from "../api/client";
import { MagneticFlightlineApi } from "../api/magnetic-flightline";
import { MagneticFlightlineWorkbench } from "../components/MagneticFlightlineWorkbench";
import { CrossoverHeightEvidence } from "../components/CrossoverHeightEvidence";

const project="11111111-1111-4111-8111-111111111111",asset="22222222-2222-4222-8222-222222222222",dataset="33333333-3333-4333-8333-333333333333";
const sha="a".repeat(64);
afterEach(()=>{vi.unstubAllGlobals();vi.restoreAllMocks();});

function serverResult(schema:"magnetic-flightline-process-result-1"|"magnetic-flightline-process-result-2") {
  const samples=Array.from({length:12},(_,row)=>({row,line_id:"F1",role:"flight",sample_order:row,easting_m:row*10,northing_m:row%2,value:50000+row,sensor_height_m:100}));
  return {schema,job_id:"44444444-4444-4444-8444-444444444444",dataset_id:dataset,dataset_sha256:"b".repeat(64),request_sha256:"c".repeat(64),
    source:{sha256:sha},configuration:{frame:{crs:"EPSG:32719"},value_unit:"nT"},geometry_qc:{lines:[{line_id:"F1",role:"flight",coordinate_extent_m:{easting:[0,110],northing:[0,1]},sensor_height_m:{qc_outlier_rows:[],minimum:100,median:100,maximum:100,mad:0}}]},
    split:{fit_line_ids:["F1"],holdout_line_ids:[]},heldout_interpolation:{heldout_row_count:0,supported_heldout_row_count:0,coverage_fraction:0,mae:null,rmse:null,interpretation:"No held-out line in this small contract fixture."},
    grid:{x_easting_m:[0,110],y_northing_m:[0,1],shape_yx:[2,2],values:[[50000,50001],[50002,50003]],support_mask:[[true,true],[true,true]],unsupported_value_encoding:"zero"},
    ...(schema==="magnetic-flightline-process-result-2"?{survey_samples:samples}:{}),limitations:[]};
}

describe("M03 flight-line user-data workbench",()=>{
  it.each([false,true])("plots crossover residuals against sensor-height differences in locale (Spanish=%s)",es=>{
    const html=renderToStaticMarkup(createElement(CrossoverHeightEvidence,{es,valueUnit:"uT",crossings:[
      {line_a:"flight-1",line_b:"tie-1",easting_m:12,northing_m:34,sensor_height_difference_a_minus_b_m:120,difference_a_minus_b:0.25},
      {line_a:"flight-2",line_b:"tie-2",easting_m:15,northing_m:38,sensor_height_difference_a_minus_b_m:-900,difference_a_minus_b:7.5},
    ]}));
    expect(html).toContain(es?"Diferencia de cruce frente a diferencia de altura":"Crossover difference versus sensor-height difference");
    expect(html).toContain("Δz 120.00 m");expect(html).toContain("ΔB 0.25000 uT");expect(html).toContain("[uT]");
    expect(html).toContain("ΔB &lt; 0");expect(html).toContain("ΔB &gt; 0");
    expect(html).toContain('cx="648" cy="48"');expect(html).toContain('cx="88" cy="48"');
    expect(html).not.toContain('cx="-');expect(html).not.toContain('cy="428"');
    expect(html).toContain(es?"no estima ni aplica una corrección":"does not estimate or apply a levelling correction");
  });

  it.each([false,true])("renders mapped CSV processing and honest method scope in locale (Spanish=%s)",es=>{
    vi.stubGlobal("window",{location:{origin:"https://geophysics.example"}});
    const html=renderToStaticMarkup(createElement(MagneticFlightlineWorkbench,{projectId:project,es}));
    expect(html).toContain(es?"Procesamiento de líneas de vuelo":"Flight-line processing");
    expect(html).toContain(es?"Mapeo de columnas":"Column mapping");
    for(const column of ["easting","northing","value","line_id","line_role","sensor_height_m","sample_order"])expect(html).toContain(`placeholder="${column}"`);
    expect(html).toContain(es?"líneas completas retenidas":"held-out complete lines");
    expect(html).toContain("geodetic-altitude-wgs84");
    expect(html).toContain(es?"no sobre el terreno":"not above ground");
    expect(html).toContain(es?"No aplica correcciones magnéticas":"applies no magnetic corrections");
    expect(html).toContain(es?"La predicción retenida no equivale a precisión":"Held-out prediction is not model accuracy");
  });

  it("posts explicit magnetic mapping and verifies the standard dataset receipt identity",async()=>{
    vi.stubGlobal("window",{location:{origin:"https://geophysics.example"}});
    const requests: Array<{url:string;init:RequestInit}> = [];
    const transport=vi.fn(async(input:URL|RequestInfo,init:RequestInit={})=>{
      const url=String(input);requests.push({url,init});
      const payload=url.endsWith("/api/auth/csrf")?{csrf_token:"csrf-test"}:{dataset_id:dataset,project_id:project,raw_asset_id:asset,version:1,schema:"geophysics.observation-dataset/v1",modality:"magnetic_flightline",row_count:480,parser_version:"magnetic-flightline-original/v1",qc_verdict:"source_bound_not_numerically_processed",raw_sha256:sha,sha256:"b".repeat(64),created_at:"2026-10-27T12:00:00Z"};
      return new Response(JSON.stringify(payload),{status:200,headers:{"Content-Type":"application/json"}});
    });
    const api=new MagneticFlightlineApi(new ApiClient("https://geophysics.example",transport));
    const request={mapping:{easting:"UTM_E",northing:"UTM_N",value:"MAG_NT",line_id:"LINE",line_role:"ROLE",sensor_height_m:"HEIGHT",sample_order:"SEQ"},processing_state:"IGRF removed; levelling unknown",value_quantity:"total-field anomaly [nT]",sensor_height_reference:"above-ground"};
    const receipt=await api.createDataset(project,asset,request);
    expect(receipt.dataset_id).toBe(dataset);expect(requests.map(r=>r.url)).toEqual(["https://geophysics.example/api/auth/csrf",`https://geophysics.example/api/projects/${project}/datasets`]);
    const post=JSON.parse(String(requests[1].init.body));expect(post).toEqual({asset_id:asset,magnetic_request:request});
    expect((requests[1].init.headers as Record<string,string>)["X-CSRF-Token"]).toBe("csrf-test");
  });

  it("rejects a receipt returned for a different project/source",async()=>{
    vi.stubGlobal("window",{location:{origin:"https://geophysics.example"}});
    const transport=vi.fn(async(input:URL|RequestInfo)=>new Response(JSON.stringify(String(input).endsWith("/csrf")?{csrf_token:"x"}:{dataset_id:dataset,project_id:project,raw_asset_id:"44444444-4444-4444-8444-444444444444",version:1,schema:"geophysics.observation-dataset/v1",modality:"magnetic_flightline",row_count:12,parser_version:"magnetic-flightline-original/v1",qc_verdict:"source_bound_not_numerically_processed",raw_sha256:sha,sha256:sha,created_at:"2026-10-27T12:00:00Z"}),{status:200,headers:{"Content-Type":"application/json"}}));
    const api=new MagneticFlightlineApi(new ApiClient("https://geophysics.example",transport));
    await expect(api.createDataset(project,asset,{mapping:{}})).rejects.toThrow("does not match requested project and source");
  });

  it.each(["magnetic-flightline-process-result-1","magnetic-flightline-process-result-2"] as const)("parses the authenticated server result schema %s",async schema=>{
    const receipt={dataset_id:dataset,project_id:project,raw_asset_id:asset,version:1,schema:"geophysics.observation-dataset/v1",modality:"magnetic_flightline",row_count:12,parser_version:"magnetic-flightline-original/v1",raw_sha256:sha,sha256:"b".repeat(64),created_at:"2026-10-27T12:00:00Z",qc_verdict:"source_bound_not_numerically_processed"};
    const job={job_id:"44444444-4444-4444-8444-444444444444",project_id:project,dataset_id:dataset,dataset_sha256:receipt.sha256,method_id:"magnetic.flightline-qc-grid/v1",state:"succeeded" as const,cancel_requested:false,request_sha256:"c".repeat(64),result_sha256:null,error:null,request:{parameters:{grid_spacing_m:10,holdout_fraction:.2,seed:"api-test"}}};
    const transport=vi.fn(async()=>new Response(JSON.stringify(serverResult(schema)),{status:200,headers:{"Content-Type":"application/json"}}));
    const api=new MagneticFlightlineApi(new ApiClient("https://geophysics.example",transport));
    const parsed=await api.result(project,job,receipt);
    expect(parsed.schema).toBe(schema);
    if(schema==="magnetic-flightline-process-result-2")expect(parsed.survey_samples).toHaveLength(12);
    else expect(parsed.survey_samples).toBeUndefined();
  });

  it("rejects duplicate or out-of-range measured row identities in schema v2",async()=>{
    const receipt={dataset_id:dataset,project_id:project,raw_asset_id:asset,version:1,schema:"geophysics.observation-dataset/v1",modality:"magnetic_flightline",row_count:12,parser_version:"magnetic-flightline-original/v1",raw_sha256:sha,sha256:"b".repeat(64),created_at:"2026-10-27T12:00:00Z",qc_verdict:"source_bound_not_numerically_processed"};
    const invalid=serverResult("magnetic-flightline-process-result-2");if(!invalid.survey_samples)throw new Error("v2 fixture lacks survey rows");invalid.survey_samples[1].row=invalid.survey_samples[0].row;
    const job={job_id:"44444444-4444-4444-8444-444444444444",project_id:project,dataset_id:dataset,dataset_sha256:receipt.sha256,method_id:"magnetic.flightline-qc-grid/v1",state:"succeeded" as const,cancel_requested:false,request_sha256:"c".repeat(64),result_sha256:null,error:null,request:{parameters:{grid_spacing_m:10,holdout_fraction:.2,seed:"api-test"}}};
    const transport=vi.fn(async()=>new Response(JSON.stringify(invalid),{status:200,headers:{"Content-Type":"application/json"}}));
    const api=new MagneticFlightlineApi(new ApiClient("https://geophysics.example",transport));
    await expect(api.result(project,job,receipt)).rejects.toThrow("Invalid M03 measured sample identity");
  });

  it.each([
    {methods:[],unavailable:[{method_id:"magnetic.flightline-qc-grid/v1",eligible:false,lane:"pending_host_admission",source_eligible:true,reason:"Source-bound M03 is ready; execution remains closed until its worker is validated",reason_fields:["host.magnetic_online_admission"]}]},
    {methods:[{method_id:"magnetic.flightline-qc-grid/v1",eligible:true,lane:"online_processing",scope:"pending_host_admission"}],unavailable:[]},
  ])("keeps execution closed for pending-host response %#",async verdict=>{
    vi.stubGlobal("window",{location:{origin:"https://geophysics.example"}});
    const transport=vi.fn(async()=>new Response(JSON.stringify({dataset_id:dataset,...verdict}),{status:200,headers:{"Content-Type":"application/json"}}));
    const api=new MagneticFlightlineApi(new ApiClient("https://geophysics.example",transport));
    const result=await api.methods(project,dataset);expect(result.eligible).toBe(false);expect(result.reason).toMatch(/pending_host_admission|worker/i);
  });
});
