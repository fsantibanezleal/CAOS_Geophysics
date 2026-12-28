import { useEffect, useRef, useState } from "react";
import { checkM02Acquisition, inspectM02FieldSeal, type M02Inspection, type M02Station } from "../api/m02-field-intake";

const colors: Record<M02Station["partition"], string> = {
  development: "#16867a", outer: "#d17b28", embargo: "#9670bc", excluded: "#858585",
};

export function M02FieldIntakeWorkbench({ es, onCurated }: { es: boolean; onCurated: () => void }) {
  const t = (en: string, sp: string) => es ? sp : en;
  const [metadata, setMetadata] = useState<File | null>(null), [geometry, setGeometry] = useState<File | null>(null);
  const [seal, setSeal] = useState<File | null>(null), [evidence, setEvidence] = useState<File[]>([]);
  const [acquisition, setAcquisition] = useState<File | null>(null), [covariance, setCovariance] = useState<File | null>(null);
  const [view, setView] = useState<M02Inspection | null>(null), [error, setError] = useState("");
  const [busy, setBusy] = useState(false), [custody, setCustody] = useState(false), [station, setStation] = useState(0);
  const epoch = useRef(0);
  useEffect(() => () => { epoch.current++; }, []);
  function reset() {
    epoch.current++; setView(null); setError(""); setBusy(false); setCustody(false); setStation(0);
    setAcquisition(null); setCovariance(null);
  }
  async function inspect() {
    if (!metadata || !geometry || !seal) return;
    reset(); const token = epoch.current; setBusy(true);
    try {
      const result = await inspectM02FieldSeal(metadata, geometry, seal, evidence);
      if (epoch.current === token) setView(result);
    } catch (reason) {
      if (epoch.current === token) setError(reason instanceof Error ? reason.message : String(reason));
    } finally { if (epoch.current === token) setBusy(false); }
  }
  async function check() {
    if (!view || !acquisition) return;
    const token = epoch.current; setBusy(true); setError(""); setCustody(false);
    try {
      await checkM02Acquisition(acquisition, view, covariance);
      if (epoch.current === token) setCustody(true);
    } catch (reason) {
      if (epoch.current === token) setError(reason instanceof Error ? reason.message : String(reason));
    } finally { if (epoch.current === token) setBusy(false); }
  }
  const labels = {
    development: t("Development", "Desarrollo"), outer: t("Sealed outer", "Externo sellado"),
    embargo: t("Buffer exclusion", "Exclusión por margen"), excluded: t("Excluded", "Excluido"),
  };
  const extent = view ? {
    minX: Math.min(...view.stations.map(s => s.x)), maxX: Math.max(...view.stations.map(s => s.x)),
    minY: Math.min(...view.stations.map(s => s.y)), maxY: Math.max(...view.stations.map(s => s.y)),
  } : null;
  const px = (x: number) => 65 + 620 * (x - extent!.minX) / (extent!.maxX - extent!.minX || 1);
  const py = (y: number) => 330 - 290 * (y - extent!.minY) / (extent!.maxY - extent!.minY || 1);
  const current = view?.stations[station];
  return <div className="page-body wide workbench processing-workbench">
    <aside className="instrument-sidebar processing-sidebar">
      <nav className="processing-actions"><button className="btn" onClick={onCurated}>{t("Return to experiments", "Volver a experimentos")}</button></nav>
      <div className="instrument-brand"><span className="small-caps">M02 · LOCAL FIELD INTAKE</span>
        <h1>{t("Supplied gravity survey", "Levantamiento gravimétrico aportado")}</h1>
        <p>{t("Inspect a prospectively sealed geometry and its evidence before preparing a development-only L2 request.", "Inspeccione la geometría sellada y su evidencia antes de preparar una solicitud L2 solo de desarrollo.")}</p></div>
      <div className="processing-controls">
        <label className="select-control"><span>{t("Metadata JSON", "JSON de metadatos")}</span><input type="file" accept=".json" onChange={e => { reset(); setMetadata(e.target.files?.[0] ?? null); }} /></label>
        <label className="select-control"><span>{t("Geometry CSV", "CSV de geometría")}</span><input type="file" accept=".csv" onChange={e => { reset(); setGeometry(e.target.files?.[0] ?? null); }} /></label>
        <label className="select-control"><span>{t("Native seal JSON", "JSON del sello nativo")}</span><input type="file" accept=".json" onChange={e => { reset(); setSeal(e.target.files?.[0] ?? null); }} /></label>
        <label className="select-control"><span>{t("Evidence records and supporting files", "Registros y archivos de evidencia")}</span><input type="file" multiple onChange={e => { reset(); setEvidence(Array.from(e.target.files ?? [])); }} /></label>
        <button className="btn primary" disabled={!metadata || !geometry || !seal || !evidence.length || busy} onClick={() => void inspect()}>{t("Inspect sealed geometry", "Inspeccionar geometría sellada")}</button>
        {view && <>
          <label className="select-control"><span>{t("Exact acquisition CSV", "CSV exacto de adquisición")}</span><input type="file" accept=".csv" onChange={e => { epoch.current++; setBusy(false); setCustody(false); setError(""); setAcquisition(e.target.files?.[0] ?? null); }} /></label>
          {view.covarianceSha256 && <label className="select-control"><span>{t("Bound covariance JSON", "JSON de covarianza vinculado")}</span><input type="file" accept=".json" onChange={e => { epoch.current++; setBusy(false); setCustody(false); setError(""); setCovariance(e.target.files?.[0] ?? null); }} /></label>}
          <button className="btn" disabled={!acquisition || !!view.covarianceSha256 && !covariance || busy} onClick={() => void check()}>{t("Check acquisition custody", "Comprobar custodia de adquisición")}</button>
        </>}
        {busy && <p role="status">{t("Checking local files…", "Comprobando archivos locales…")}</p>}
        {error && <p role="alert" className="project-error">{t("Intake rejected", "Entrada rechazada")}: {error}</p>}
        {custody && <p role="status">{t("Acquisition bytes match the declared source. Run native preparation for numerical admission.", "Los bytes coinciden con la fuente declarada. Ejecute la preparación nativa para la admisión numérica.")}</p>}
      </div>
    </aside>
    <main className="instrument-main processing-main">
      <section className="project-note"><h2>{t("Development-only boundary", "Límite de desarrollo")}</h2>
        <p>{t("Files stay in this browser. This view checks hashes and the recorded split. It cannot authenticate evidence, replay the native planner, validate uncertainty values or establish field acceptance. No gravity values are decoded here.", "Los archivos permanecen en el navegador. Esta vista comprueba hashes y la partición registrada. No autentica evidencia, reproduce el planificador nativo, valida valores de incertidumbre ni establece aceptación de campo. Aquí no se decodifican valores de gravedad.")}</p>
        <p>{t("Create the seal first with the local M02 CLI. Select all hash-named .json and .bin evidence files together. Keep outer measurements in separate custody.", "Cree primero el sello con la CLI local M02. Seleccione juntos los archivos .json y .bin identificados por hash. Mantenga las mediciones externas en custodia separada.")}</p></section>
      {view && extent && <>
        <section className="project-note"><h2>{view.sourceId}</h2><p>{view.rights} · {view.quantity} · {view.unit} · {view.positive}</p>
          <p>{t("Declared uncertainty", "Incertidumbre declarada")} · {view.noiseKind} · {view.noiseBasis}. {t("Numerical values and scientific basis require native and independent review.", "Los valores numéricos y su fundamento requieren revisión nativa e independiente.")}</p>
          <p><code>{view.planSha256}</code> · {t("Native plan SHA-256", "SHA-256 del plan nativo")}</p></section>
        <section className="project-note" data-testid="m02-sealed-map"><h2>{t("Sealed station geometry", "Geometría sellada de estaciones")}</h2>
          <div className="processing-summary">{(Object.keys(labels) as M02Station["partition"][]).map(part => <span key={part}><i style={{ display: "inline-block", width: 10, height: 10, background: colors[part], marginRight: 5 }}/>{labels[part]} · {view.stations.filter(s => s.partition === part).length}</span>)}</div>
          <svg viewBox="0 0 720 380" role="img" aria-label={t("Station map by sealed partition", "Mapa de estaciones por partición sellada")} style={{ width: "100%", background: "var(--color-surface-2)" }}>
            <path d="M65 35 V330 H685" stroke="currentColor" fill="none"/>
            {view.stations.map((s, i) => <circle key={s.id} cx={px(s.x)} cy={py(s.y)} r={i === station ? 7 : 3.5} fill={colors[s.partition]} stroke={i === station ? "currentColor" : "none"} onClick={() => setStation(i)} style={{ cursor: "pointer" }}><title>{s.id} · {labels[s.partition]}</title></circle>)}
            <text x="370" y="365" textAnchor="middle" fill="currentColor">E [m]</text><text x="20" y="180" transform="rotate(-90 20 180)" textAnchor="middle" fill="currentColor">N [m]</text>
          </svg>
          <label className="select-control"><span>{t("Inspect station", "Inspeccionar estación")}</span><select className="select" value={station} onChange={e => setStation(Number(e.target.value))}>{view.stations.map((s, i) => <option key={s.id} value={i}>{s.id} · {labels[s.partition]}</option>)}</select></label>
          {current && <p>{current.group} · E {current.x} m · N {current.y} m · U {current.z} m · {labels[current.partition]}{current.validationFold !== null && ` · ${t("Validation fold", "Pliegue de validación")} ${current.validationFold + 1}`}</p>}
        </section>
      </>}
      <section className="project-note"><h2>{t("Native handoff", "Entrega nativa")}</h2>
        <p>{t("Use the supplied-field intake guide to create the seal and native development archive. The browser cannot issue a native L2 archive or authorize a fit.", "Use la guía de entrada para crear el sello y el archivo nativo de desarrollo. El navegador no genera archivos L2 nativos ni autoriza ajustes.")}</p>
        <pre style={{ overflowX: "auto" }}>{'python -B scripts/run_m02_field_intake.py --help'}</pre>
        <p>{t("Follow docs/guides/m02-supplied-field-intake.md in the product repository for the exact seal, prepare and verify commands. Missing uncertainty requires source evidence; no default is supplied.", "Consulte docs/guides/m02-supplied-field-intake.md para los comandos exactos de sellado, preparación y verificación. La incertidumbre faltante requiere evidencia; no se asigna un valor predeterminado.")}</p>
      </section>
    </main>
  </div>;
}
