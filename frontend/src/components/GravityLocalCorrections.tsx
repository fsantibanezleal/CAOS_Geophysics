import { useState } from "react";
import { correctGravity, parseGravityCsv, type GravityOptions, type GravityRow } from "../api/gravity-local-corrections";
import { formatNumber } from "../lib/number-format";
import { GravityTransformHandoff } from "./GravityTransformHandoff";
import { GravityEquivalentWorkbench } from "./GravityEquivalentWorkbench";
import { GravityCorrectionComparison } from "./GravityCorrectionComparison";
import { commonDensityCovariance, prepareBrowserSources, sha256Bytes, type GravitySourceProvenance } from "../api/gravity-source-bridge";
import type { SourceCovariance } from "../api/gravity-equivalent-sources";

export function GravityLocalCorrections({ es, onCurated }: { es: boolean; onCurated: () => void }) {
  const t = (en: string, sp: string) => es ? sp : en;
  const [file, setFile] = useState<File | null>(null), [confirmed, setConfirmed] = useState(false);
  const [target, setTarget] = useState<GravityOptions["target"]>("bouguer_disturbance");
  const [heightDatum, setHeightDatum] = useState<"ellipsoidal" | "orthometric">("ellipsoidal");
  const [geoidModel, setGeoidModel] = useState("");
  const [terrainDensity, setTerrainDensity] = useState(""), [terrainHash, setTerrainHash] = useState(""), [terrainMethod, setTerrainMethod] = useState("");
  const [uncertainty, setUncertainty] = useState<GravityOptions["uncertainty"]>("conservative");
  const [density, setDensity] = useState("2670"), [densitySigma, setDensitySigma] = useState("0");
  const [citation, setCitation] = useState(""), [error, setError] = useState("");
  const [kind, setKind] = useState(""), [instrument, setInstrument] = useState({ calibration: "", drift: "", tide: "" });
  const [instrumentCitation, setInstrumentCitation] = useState("");
  const [run, setRun] = useState<{ rows: GravityRow[]; hash: string; filename: string; options: GravityOptions; citation: string; kind: string; instrument: typeof instrument; instrumentCitation: string } | null>(null);
  const [selected, setSelected] = useState(0), [busy, setBusy] = useState(false);
  const [geometry,setGeometry]=useState<File|null>(null), [sourceFile,setSourceFile]=useState<File|null>(null), [bridgeError,setBridgeError]=useState("");
  const [metricCrs,setMetricCrs]=useState(""), [mappingCitation,setMappingCitation]=useState("");
  const [handoff,setHandoff]=useState<GravitySourceProvenance|null>(null);
  const [commonDensity,setCommonDensity]=useState(false), [densityReference,setDensityReference]=useState("");
  const [sourceCovariance,setSourceCovariance]=useState<SourceCovariance|undefined>();
  async function prepareSources(){
    setBridgeError("");
    try {
      if(!run||!geometry||!geometry.size||geometry.size>1024*1024||!metricCrs.trim()||!mappingCitation.trim())throw new Error(t("Provide a geometry CSV, metric CRS and mapping reference.","Proporcione CSV de geometría, CRS métrico y referencia de transformación."));
      if(["EPSG:4326","EPSG:4267","EPSG:4979"].includes(metricCrs.trim().toUpperCase()))throw new Error(t("Use a projected metric CRS.","Use un CRS proyectado en metros."));
      const bytes=await geometry.arrayBuffer();
      const covariance=commonDensity?commonDensityCovariance(run.rows,run.options,densityReference):undefined;
      const csv=prepareBrowserSources(run.rows,run.options,new TextDecoder("utf-8",{fatal:true}).decode(bytes),covariance);
      const output=new File([csv],"corrected-metric-stations.csv",{type:"text/csv"});
      const provenance:GravitySourceProvenance={schema:"gravity-browser-source-handoff-1",
        correctionSource:{filename:run.filename,sha256:run.hash,citation:run.citation,kind:run.kind,instrument:run.instrument,instrumentCitation:run.instrumentCitation,options:run.options},
        geometrySource:{filename:geometry.name,sha256:await sha256Bytes(bytes),metricCrs:metricCrs.trim(),mappingCitation:mappingCitation.trim()},
        correctedCsvSha256:await sha256Bytes(await output.arrayBuffer()),
        ...(covariance?{covariance:{model:"common_plate_density" as const,citation:covariance.citation,
          sha256:await sha256Bytes(new TextEncoder().encode(JSON.stringify(covariance)).buffer)}}:{})};
      setHandoff(provenance);setSourceCovariance(covariance);setSourceFile(output);
    } catch(e){setBridgeError(e instanceof Error?e.message:String(e));}
  }
  const format = (n: number) => formatNumber(n, es ? "es-CL" : "en-US", { maximumFractionDigits: 4 });
  async function execute() {
    if (!file || !confirmed || !citation.trim() || !kind || !instrument.calibration || !instrument.drift || !instrument.tide || !instrumentCitation.trim()) return;
    setBusy(true); setError(""); setRun(null); setCommonDensity(false); setDensityReference("");
    try {
      if (file.size > 8*1024*1024 || !file.size) throw new Error("CSV must be between 1 byte and 8 MiB.");
      if (!density.trim() || !densitySigma.trim()) throw new Error("Enter density and its standard deviation.");
      const bytes = await file.arrayBuffer();
      const hash = [...new Uint8Array(await crypto.subtle.digest("SHA-256", bytes))].map(n => n.toString(16).padStart(2,"0")).join("");
      const options: GravityOptions = { target, uncertainty, heightDatum, ...(heightDatum === "orthometric" ? { geoidModel: geoidModel.trim() } : {}), density: Number(density), densitySigma: Number(densitySigma),
        ...(target === "terrain_adjusted_disturbance" ? { terrain: { density: Number(terrainDensity), sourceSha256: terrainHash.trim().toLowerCase(), method: terrainMethod.trim() } } : {}) };
      const input = parseGravityCsv(new TextDecoder("utf-8", { fatal: true }).decode(bytes), options);
      setRun({ rows: correctGravity(input, options), hash, filename: file.name, options, citation: citation.trim(), kind, instrument, instrumentCitation: instrumentCitation.trim() }); setSelected(0);
    } catch (e) { setError(e instanceof Error ? e.message : String(e)); }
    finally { setBusy(false); }
  }
  function download() {
    if (!run) return;
    const blob = new Blob([JSON.stringify({ schema: "gravity-browser-corrections-1", ...run,
      frame: `EPSG:4326 WGS84 ${run.options.heightDatum ?? "ellipsoidal"} metres`, gravity_unit: "mGal downward absolute",
      assumptions: ["calibrated tide-free gravity", "land infinite plate", "first-order uncertainty", run.options.target === "terrain_adjusted_disturbance" ? "user-supplied signed terrain residual" : "no terrain correction"],
      qc: "MAD threshold 6; flags only, no exclusions" }, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob), a = document.createElement("a");
    a.href = url; a.download = run.filename.replace(/\.csv$/i,"") + "-gravity-corrections.json"; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }
  const row = run?.rows[selected];
  const range = run ? [Math.min(...run.rows.map(r => r.value)), Math.max(...run.rows.map(r => r.value))] : [0,1];
  const lonRange = run ? [Math.min(...run.rows.map(r => r.longitude)), Math.max(...run.rows.map(r => r.longitude))] : [0,1];
  const latRange = run ? [Math.min(...run.rows.map(r => r.latitude)), Math.max(...run.rows.map(r => r.latitude))] : [0,1];
  if(sourceFile&&run&&handoff)return <GravityEquivalentWorkbench es={es} onCurated={()=>setSourceFile(null)} initialFile={sourceFile} initialReference={run.citation} handoff={handoff} initialCovariance={sourceCovariance} initialHeight={Math.max(...run.rows.map(r=>r.receiver+(run.options.heightDatum==="orthometric"?r.geoid!:0)))+100}/>;
  return <div className="page-body wide workbench processing-workbench">
    <aside className="instrument-sidebar processing-sidebar">
      <nav className="processing-actions"><button className="btn" onClick={onCurated}>{t("Return to experiments","Volver a experimentos")}</button></nav>
      <div className="instrument-brand"><span className="instrument-kicker">M01 · GRAVITY</span><h1>{t("Land gravity corrections","Correcciones gravimétricas terrestres")}</h1></div>
      <div className="processing-controls">
        <label className="select-control"><span>{t("Station CSV","CSV de estaciones")}</span><input className="select" type="file" accept=".csv,text/csv" onChange={e => { setFile(e.target.files?.[0] ?? null); setRun(null); setError(""); }}/></label>
        <label className="select-control"><span>{t("Source citation and rights","Cita y derechos de la fuente")}</span><input className="select" value={citation} onChange={e => {setCitation(e.target.value); setRun(null);}}/></label>
        <label className="select-control"><span>{t("Source kind","Tipo de fuente")}</span><select className="select" value={kind} onChange={e => {setKind(e.target.value); setRun(null);}}><option value="">{t("Select source kind","Seleccione el tipo")}</option><option value="field">{t("Field observations","Observaciones de campo")}</option><option value="synthetic_control">{t("Synthetic control","Control sintético")}</option></select></label>
        {(["calibration","drift","tide"] as const).map(key => <label className="select-control" key={key}><span>{{calibration:t("Calibration","Calibración"),drift:t("Drift","Deriva"),tide:t("Tide","Marea")}[key]}</span><select className="select" aria-label={{calibration:t("Calibration","Calibración"),drift:t("Drift","Deriva"),tide:t("Tide","Marea")}[key]} value={instrument[key]} onChange={e => {setInstrument(old => ({...old,[key]:e.target.value})); setRun(null);}}><option value="">{t("Select status","Seleccione estado")}</option><option value="applied">{t("Applied","Aplicada")}</option>{key !== "calibration" && <option value="not_applicable">{t("Not applicable","No aplicable")}</option>}</select></label>)}
        <label className="select-control"><span>{t("Instrument processing reference","Referencia de procesamiento instrumental")}</span><input className="select" value={instrumentCitation} onChange={e => {setInstrumentCitation(e.target.value); setRun(null);}}/></label>
        <label className="select-control"><span>{t("Height datum","Referencia de altura")}</span><select className="select" value={heightDatum} onChange={e => {setHeightDatum(e.target.value as typeof heightDatum); setRun(null);}}><option value="ellipsoidal">{t("WGS84 ellipsoidal","Elipsoidal WGS84")}</option><option value="orthometric">{t("Orthometric with station geoid heights","Ortométrica con geoide por estación")}</option></select></label>
        {heightDatum === "orthometric" && <label className="select-control"><span>{t("Geoid model and reference","Modelo y referencia del geoide")}</span><input className="select" value={geoidModel} onChange={e => {setGeoidModel(e.target.value); setRun(null);}}/></label>}
        <label><input type="checkbox" checked={confirmed} onChange={e => {setConfirmed(e.target.checked); setRun(null);}}/> {t("I confirm the selected height datum, calibrated tide-free downward absolute gravity and the stated units.","Confirmo la referencia de altura seleccionada, gravedad absoluta calibrada libre de marea hacia abajo y las unidades indicadas.")}</label>
        <label className="select-control"><span>{t("Correction target","Corrección final")}</span><select className="select" value={target} onChange={e => {setTarget(e.target.value as typeof target); if (e.target.value === "terrain_adjusted_disturbance") setUncertainty("conservative"); setRun(null);}}><option value="gravity_disturbance">{t("Gravity disturbance","Perturbación gravimétrica")}</option><option value="bouguer_disturbance">{t("Simple Bouguer disturbance","Perturbación de Bouguer simple")}</option><option value="terrain_adjusted_disturbance">{t("Terrain-adjusted disturbance","Perturbación ajustada por terreno")}</option></select></label>
        {target === "terrain_adjusted_disturbance" && <>
          <label className="select-control"><span>{t("Terrain model density [kg/m³]","Densidad del modelo de terreno [kg/m³]")}</span><input className="select" type="number" value={terrainDensity} onChange={e => {setTerrainDensity(e.target.value); setRun(null);}}/></label>
          <label className="select-control"><span>{t("Terrain source SHA-256","SHA-256 de la fuente de terreno")}</span><input className="select" value={terrainHash} onChange={e => {setTerrainHash(e.target.value); setRun(null);}}/></label>
          <label className="select-control"><span>{t("Terrain residual method and reference","Método y referencia del residual de terreno")}</span><input className="select" value={terrainMethod} onChange={e => {setTerrainMethod(e.target.value); setRun(null);}}/></label>
        </>}
        <label className="select-control"><span>{t("Plate density [kg/m³]","Densidad de lámina [kg/m³]")}</span><input className="select" type="number" value={density} onChange={e => {setDensity(e.target.value); setRun(null);}}/></label>
        <label className="select-control"><span>{t("Density SD [kg/m³]","Desv. estándar de densidad [kg/m³]")}</span><input className="select" type="number" value={densitySigma} onChange={e => {setDensitySigma(e.target.value); setRun(null);}}/></label>
        <label className="select-control"><span>{t("Uncertainty model","Modelo de incertidumbre")}</span><select className="select" value={uncertainty} onChange={e => {setUncertainty(e.target.value as typeof uncertainty); setRun(null);}}><option value="conservative">{t("Sum of marginal contributions","Suma de contribuciones marginales")}</option><option value="independent" disabled={target === "terrain_adjusted_disturbance"}>{t("Independent first order","Primer orden independiente")}</option></select></label>
        <button className="btn" disabled={!file || !confirmed || !citation.trim() || !kind || !instrument.calibration || !instrument.drift || !instrument.tide || !instrumentCitation.trim() || busy} onClick={() => void execute()}>{t("Calculate corrections","Calcular correcciones")}</button>
      </div>
    </aside>
    <main>
      <p>{t("CSV columns, in any order","Columnas CSV, en cualquier orden")}</p>
      <pre>station_id,latitude_deg,longitude_deg,receiver_height_m,surface_height_m,gravity_mgal,gravity_sigma_mgal,receiver_sigma_m,surface_sigma_m,latitude_sigma_deg{heightDatum === "orthometric" ? ",geoid_m,geoid_sigma_m" : ""}{target === "terrain_adjusted_disturbance" ? ",terrain_residual_mgal,terrain_sigma_mgal" : ""}</pre>
      <p className="project-note">{t("Converted land heights must be on or above the ellipsoid, with the receiver on or above the surface. Orthometric heights use h = H + N at each station. Terrain residuals are signed additions to the selected plate correction and must use the same density and WGS84 height reference. Source bytes remain in this browser.","Las alturas convertidas deben estar sobre el elipsoide, con el receptor sobre la superficie o a su altura. Las alturas ortométricas usan h = H + N por estación. Los residuales de terreno son adiciones con signo a la corrección de lámina y requieren la misma densidad y referencia WGS84. Los bytes permanecen en el navegador.")}</p>
      <details><summary>{t("Equations and uncertainty","Ecuaciones e incertidumbre")}</summary>
        <p>δg = g − γ(φ,h) [mGal]</p>
        <p>δg<sub>B</sub> = δg − 2πGρH × 10⁵ [mGal]</p>
        <p>{t("γ is WGS84 normal gravity at receiver height h. H in the plate equation is surface ellipsoidal height. The plate has uniform density ρ. Terrain-adjusted values add the supplied signed residual. Geoid uncertainty enters both converted heights through their shared N. The conservative marginal sum is required for terrain residuals because their dependence on the plate is unknown. Root-sum-square assumes independent primitive errors. Geological model error is not estimated.","γ es la gravedad normal WGS84 a la altura del receptor h. H en la ecuación de lámina es la altura elipsoidal superficial. La lámina tiene densidad uniforme ρ. El ajuste de terreno suma el residual con signo suministrado. La incertidumbre del geoide afecta ambas alturas mediante N. Para residuales de terreno se requiere la suma marginal conservadora por su dependencia desconocida con la lámina. La raíz de suma de cuadrados supone errores primitivos independientes. No se estima el error del modelo geológico.")}</p>
      </details>
      {error && <p role="alert">{error}</p>}
      {run && row && <section data-testid="gravity-local-result">
        <h2>{t("Station corrections","Correcciones por estación")}</h2>
        <label className="select-control"><span>{t("Selected station","Estación seleccionada")}</span><select className="select" value={selected} onChange={e => setSelected(Number(e.target.value))}>{run.rows.map((r,i) => <option key={r.id} value={i}>{r.id}</option>)}</select></label>
        <figure className="processing-plot"><figcaption><strong>{t("Station coordinates","Coordenadas de estaciones")}</strong> · {row.id}</figcaption>
          <svg viewBox="0 0 640 260" role="img" aria-label={t("Station longitude and latitude","Longitud y latitud de estaciones")}>
            <path d="M75 15V210H620" fill="none" stroke="currentColor"/>
            {run.rows.map((r,i) => <circle key={r.id} cx={75+540*(r.longitude-lonRange[0])/Math.max(1e-9,lonRange[1]-lonRange[0])} cy={205-185*(r.latitude-latRange[0])/Math.max(1e-9,latRange[1]-latRange[0])} r={i===selected?7:3.5} fill="currentColor" opacity={i===selected?1:0.55} onClick={() => setSelected(i)}><title>{r.id} · {format(r.latitude)}°, {format(r.longitude)}°</title></circle>)}
            <text x="340" y="248" textAnchor="middle" fill="currentColor">{t("Longitude [°]","Longitud [°]")}</text>
            <text transform="translate(18 110) rotate(-90)" textAnchor="middle" fill="currentColor">{t("Latitude [°]","Latitud [°]")}</text>
            <text x="75" y="227" fill="currentColor">{format(lonRange[0])}</text><text x="620" y="227" textAnchor="end" fill="currentColor">{format(lonRange[1])}</text>
            <text x="68" y="23" textAnchor="end" fill="currentColor">{format(latRange[1])}</text><text x="68" y="207" textAnchor="end" fill="currentColor">{format(latRange[0])}</text>
          </svg>
        </figure>
        <svg viewBox="0 0 640 240" role="img" aria-label={t("Corrected gravity by station order","Gravedad corregida por orden de estación")}>
          <path d="M65 15V200H620" fill="none" stroke="currentColor"/>
          {run.rows.map((r,i) => { const x=65+555*i/Math.max(1,run.rows.length-1), y=190-165*(r.value-range[0])/Math.max(1e-9,range[1]-range[0]); return <circle key={r.id} cx={x} cy={y} r={i===selected?6:3} fill={r.flagged?"var(--color-warning, currentColor)":"var(--color-primary, currentColor)"} onClick={() => setSelected(i)}><title>{r.id}: {format(r.value)} mGal</title></circle>; })}
          <text x="340" y="230" textAnchor="middle" fill="currentColor">{t("Station order","Orden de estación")}</text><text transform="translate(18 110) rotate(-90)" textAnchor="middle" fill="currentColor">mGal</text>
          <text x="60" y="22" textAnchor="end" fill="currentColor">{format(range[1])}</text><text x="60" y="192" textAnchor="end" fill="currentColor">{format(range[0])}</text>
        </svg>
        <dl>{[[t("Observed gravity","Gravedad observada"),row.gravity],[t("Normal gravity","Gravedad normal"),row.normal],[t("Disturbance","Perturbación"),row.disturbance],[t("Plate removed","Lámina removida"),row.plate],[t("Corrected value","Valor corregido"),row.value],[t("Propagated SD","Desv. estándar propagada"),row.sigma]].map(([label,v]) => <div key={label}><dt>{label}</dt><dd>{format(Number(v))} mGal</dd></div>)}</dl>
        <details><summary>{t("Uncertainty contributions","Contribuciones de incertidumbre")}</summary>
          <dl>{Object.entries(row.components).map(([key,v]) => <div key={key}><dt>{{observed:t("Observed gravity","Gravedad observada"),latitude:t("Latitude","Latitud"),receiver:t("Receiver height","Altura del receptor"),surface:t("Surface height","Altura superficial"),density:t("Density","Densidad"),geoid:t("Geoid","Geoide"),terrain:t("Terrain residual","Residual de terreno")}[key]}</dt><dd>{format(v)} mGal</dd></div>)}</dl>
        </details>
        <p>{t("Source SHA-256","SHA-256 de fuente")} <code>{run.hash}</code></p>
        <button className="btn" onClick={download}>{t("Export calculation","Exportar cálculo")}</button>
        <GravityCorrectionComparison key={run.hash + JSON.stringify(run.options)} es={es} rows={run.rows}
          options={run.options} source={{filename:run.filename,sha256:run.hash,citation:run.citation,kind:run.kind,
            instrument:run.instrument,instrumentCitation:run.instrumentCitation}} />
        <GravityTransformHandoff es={es} correction={{schema:"gravity-browser-corrections-1", ...run}} />
        <section><h2>{t("Calculate equivalent sources from these stations","Calcular fuentes equivalentes desde estas estaciones")}</h2>
          <p>{t("Supply metric coordinates and a partition fixed before fitting. The browser supports independent errors or an explicitly shared plate-density error. Other correlations require the native handoff.","Proporcione coordenadas métricas y una partición fijada antes del ajuste. El navegador admite errores independientes o un error común explícito de densidad. Otras correlaciones requieren el flujo local.")}</p>
          <pre>station_id,easting_m,northing_m,partition,mask_reason</pre>
          <label className="select-control"><span>{t("Metric geometry and partition CSV","CSV de geometría métrica y partición")}</span><input className="select" type="file" accept=".csv,text/csv" onChange={e=>setGeometry(e.target.files?.[0]??null)}/></label>
          <label className="select-control"><span>{t("Projected metric CRS","CRS proyectado en metros")}</span><input className="select" value={metricCrs} onChange={e=>setMetricCrs(e.target.value)} placeholder="EPSG:…"/></label>
          <label className="select-control"><span>{t("Coordinate mapping reference","Referencia de transformación de coordenadas")}</span><input className="select" value={mappingCitation} onChange={e=>setMappingCitation(e.target.value)}/></label>
          {run.options.target==="bouguer_disturbance"&&run.options.uncertainty==="independent"&&run.options.densitySigma>0&&run.rows.every(r=>(r.geoidSigma??0)===0&&r.components.geoid===0)&&<>
            <label><input type="checkbox" checked={commonDensity} onChange={e=>setCommonDensity(e.target.checked)}/> {t("Plate density has one shared error; other primitive errors are independent across stations","La densidad tiene un error común; los demás errores primitivos son independientes entre estaciones")}</label>
            {commonDensity&&<label className="select-control"><span>{t("Shared density uncertainty reference","Referencia de incertidumbre de densidad común")}</span><input className="select" value={densityReference} onChange={e=>setDensityReference(e.target.value)}/></label>}
          </>}
          <button className="btn" disabled={!geometry||!metricCrs.trim()||!mappingCitation.trim()} onClick={()=>void prepareSources()}>{t("Open browser source fit","Abrir ajuste en navegador")}</button>
          {bridgeError&&<p role="alert">{bridgeError}</p>}
        </section>
      </section>}
    </main>
  </div>;
}
