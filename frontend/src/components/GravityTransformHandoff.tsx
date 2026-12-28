import { useState } from "react";

const template = {
  depths_m:[100,300], dampings:[0.01], heights_m:[0], region_m:[0,1000,0,1000], grid_spacing_m:100,
  coverage_radius_m:300, block_shape:[4,4], holdout_fraction:0.2, seed:42, inner_folds:3,
  min_validation_coverage:0.5, max_input_sigma_mgal:5, max_transfer_sigma_mgal:5, max_condition:1e10,
  error_model:"independent_stations",
};

/** Produce a handoff for the native solver. Geometry and all assumptions come from the user. */
export function GravityTransformHandoff({es, correction}: {es:boolean; correction:{options:{uncertainty:string}; [key:string]:unknown}}) {
  const t = (en:string,sp:string) => es ? sp : en;
  const [geometry,setGeometry] = useState<File|null>(null), [crs,setCrs] = useState("");
  const [mapping,setMapping] = useState(""), [sourceFree,setSourceFree] = useState(""), [errors,setErrors] = useState("");
  const [config,setConfig] = useState(JSON.stringify(correction.options.uncertainty === "conservative"
    ? {...template, error_model:"supplied_covariance", covariance_mgal2:[], covariance_citation:""} : template,null,2)), [message,setMessage] = useState("");
  async function exportHandoff() {
    setMessage("");
    try {
      if (!geometry || !geometry.size || geometry.size > 1024*1024 || ![crs,mapping,sourceFree,errors].every(s=>s.trim()))
        throw new Error(t("Provide geometry and all references.","Proporcione la geometría y todas las referencias."));
      const raw = await geometry.arrayBuffer();
      const csv = new TextDecoder("utf-8",{fatal:true}).decode(raw);
      const sha = [...new Uint8Array(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(csv)))].map(n=>n.toString(16).padStart(2,"0")).join("");
      const settings: unknown = JSON.parse(config);
      if (!settings || typeof settings !== "object" || Array.isArray(settings)) throw new Error(t("Settings must be a JSON object.","La configuración debe ser un objeto JSON."));
      const blob = new Blob([JSON.stringify({schema:"gravity-browser-transform-1", correction, geometry:csv, geometrySha256:sha,
        declarations:{metric_crs:crs.trim(),mapping_citation:mapping.trim(),source_free_citation:sourceFree.trim(),geometry_error_citation:errors.trim()}, config:settings},null,2)],{type:"application/json"});
      const url=URL.createObjectURL(blob), link=document.createElement("a");
      link.href=url; link.download="gravity-transform-handoff.json"; link.click();
      setTimeout(()=>URL.revokeObjectURL(url),30000);
    } catch (e) {setMessage(e instanceof Error ? e.message : String(e));}
  }
  return <section><h2>{t("Equivalent-source handoff","Transferencia a fuentes equivalentes")}</h2>
    <p>{t("Prepare a native solver request using these corrections. Supply metric coordinates for every station and references for the mapping, source-free region and geometry uncertainty. The native solver replays the original CSV before fitting.","Prepare la solicitud al solucionador local con estas correcciones. Proporcione coordenadas métricas por estación y referencias del mapeo, región libre de fuentes e incertidumbre geométrica. El solucionador reproduce el CSV original antes del ajuste.")}</p>
    <label className="select-control"><span>{t("Station geometry CSV","CSV de geometría de estaciones")}</span><input className="select" type="file" accept=".csv,text/csv" onChange={e=>setGeometry(e.target.files?.[0]??null)}/></label>
    <pre>station_id,easting_m,northing_m,mask,mask_reason</pre>
    {([[t("Metric CRS","CRS métrico"),crs,setCrs],[t("Mapping reference","Referencia del mapeo"),mapping,setMapping],
      [t("Source-free region reference","Referencia de región libre de fuentes"),sourceFree,setSourceFree],
      [t("Fixed-geometry uncertainty reference","Referencia de incertidumbre geométrica fija"),errors,setErrors]] as const).map(([label,value,set])=><label className="select-control" key={label}><span>{label}</span><input className="select" value={value} onChange={e=>set(e.target.value)}/></label>)}
    <label className="select-control"><span>{t("Solver settings JSON","Configuración JSON del solucionador")}</span><textarea className="select" rows={16} value={config} onChange={e=>setConfig(e.target.value)}/></label>
    <p>{t("Review the example settings against your survey coordinates and noise. Heights are absolute ellipsoidal metres. Conservative bounds require a cited station-ordered covariance matrix. Independent errors require independent correction uncertainties without shared density or geoid terms. The native admission checks these assumptions. Save the original CSV separately.","Revise los valores iniciales según las coordenadas y el ruido. Las alturas son metros elipsoidales absolutos. Las cotas conservadoras requieren una matriz de covarianza citada en el orden de las estaciones. Los errores independientes requieren incertidumbres independientes sin términos compartidos de densidad o geoide. La admisión local verifica estos supuestos. Guarde el CSV original por separado.")}</p>
    <button className="btn" onClick={()=>void exportHandoff()}>{t("Export solver handoff","Exportar transferencia al solucionador")}</button>
    {message && <p role="alert">{message}</p>}
    <pre>python data-pipeline/gravity_browser_transform.py --source stations.csv --handoff gravity-transform-handoff.json --output-dir E:\_Temp\gravity-result</pre>
  </section>;
}
