import { useEffect, useMemo, useRef, useState } from "react";
import { PROFILE_MAX_BYTES, runProfileQc, type ProfileFormat, type ProfileQcResult } from "../api/profile-qc";
import { flatErtReceipt, flatErtReference } from "../api/ert-flat-reference";
import { ErtFlatReferenceView } from "./ErtFlatReferenceView";
import { Plot } from "./ScientificPlots";

export function ProfileQcWorkbench({ es, onCurated }: { es: boolean; onCurated: () => void }) {
  const t = (en: string, sp: string) => es ? sp : en;
  const [format, setFormat] = useState<ProfileFormat | "">("");
  const [file, setFile] = useState<File | null>(null);
  const [source, setSource] = useState(""), [citation, setCitation] = useState("");
  const [holder, setHolder] = useState(""), [frame, setFrame] = useState("");
  const [vertical, setVertical] = useState(""), [permission, setPermission] = useState(false);
  const [units, setUnits] = useState(false), [busy, setBusy] = useState(false), [error, setError] = useState("");
  const [result, setResult] = useState<ProfileQcResult | null>(null);
  const [row, setRow] = useState(0), [sensor, setSensor] = useState(0), [expanded, setExpanded] = useState(false);
  const active = useRef<AbortController | null>(null), epoch = useRef(0);
  useEffect(() => () => { epoch.current++; active.current?.abort(); }, []);
  function reset() {
    epoch.current++; active.current?.abort(); active.current = null;
    setResult(null); setBusy(false); setError(""); setRow(0); setSensor(0);
  }
  const ert = format === "pygimli-ert-ohm";
  const ready = !!format && !!file && !!source.trim() && !!citation.trim() && !!holder.trim() && !!frame.trim() &&
    !!vertical && permission && units;
  async function run() {
    if (!ready || !file || !format) return;
    if (file.size > PROFILE_MAX_BYTES) { setError(t("File exceeds 1,000,000 bytes.", "El archivo supera 1.000.000 bytes.")); return; }
    active.current?.abort();
    const controller = new AbortController(), token = ++epoch.current;
    active.current = controller; setBusy(true); setError(""); setResult(null);
    try {
      const value = await runProfileQc(file, format, controller.signal);
      if (token === epoch.current) { setResult(value); setRow(0); setSensor(0); setExpanded(false); }
    } catch (e) {
      if (token === epoch.current && !controller.signal.aborted) setError(e instanceof Error ? e.message : String(e));
    } finally { if (token === epoch.current) { active.current = null; setBusy(false); } }
  }
  const pairs = result?.screen.arrays[ert ? "abmn_zero_based" : "shot_geophone_zero_based"] as number[][] | undefined;
  const sensors = result?.screen.arrays[ert ? "sensor_xz_m" : "sensor_xy_m"] as number[][] | undefined;
  const observations = result?.screen.arrays[ert ? "resistance_ohm" : "time_s"] as number[] | undefined;
  const flatRows = useMemo(() => ert && sensors && pairs && observations
    ? flatErtReference(sensors, pairs, observations) : null, [ert, sensors, pairs, observations]);
  const selected = pairs?.[row];
  const flags = result?.screen.qc[ert ? "flagged_rows" : "gross_speed_flag_rows"];
  const reversals = result?.screen.qc.time_reversal_flag_rows;
  const flagged = (Array.isArray(flags) && flags.includes(row)) || (Array.isArray(reversals) && reversals.includes(row));
  function selectRow(i: number) { if (pairs && i >= 0 && i < pairs.length) { setRow(i); setSensor(pairs[i][0]); } }
  function exportReceipt() {
    if (!result || !file) return;
    const receipt = { schema: "geophysics.browser-profile-qc/v1", source: { filename: file.name, bytes: file.size,
      sha256: result.source_sha256, source_id: source.trim(), citation: citation.trim(), rights_holder: holder.trim(),
      processing_permission: "operator-declared-not-independently-verified" },
      declarations: { format, horizontal_reference: frame.trim(), vertical_positive: vertical,
        coordinate_unit: "m", observation_unit: ert ? "ohm" : "s" },
      ...result, ...(flatRows ? { flat_reference: flatErtReceipt(flatRows) } : {}),
      raw_uploaded: false, inversion_performed: false, model_eligible: false };
    const url = URL.createObjectURL(new Blob([JSON.stringify(receipt, null, 2)], { type: "application/json" }));
    const a = document.createElement("a"); a.href = url; a.download = "local-profile-qc.json"; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }
  return <div className="page-body wide workbench processing-workbench">
    <aside className={`instrument-sidebar processing-sidebar ${expanded ? "expanded" : ""}`}>
      <button className="btn" onClick={onCurated}>{t("Return to experiments", "Volver a experimentos")}</button>
      <div className="instrument-brand"><span className="small-caps">M07 · M09</span><h1>{t("Local profile QC", "Control local de perfiles")}</h1></div>
      <button className="btn mobile-controls-toggle" aria-expanded={expanded} onClick={() => setExpanded(!expanded)}>{t("Profile controls", "Controles de perfil")}</button>
      <div className="processing-controls">
        <p>{t("Screen a supported original in this browser. The file is not uploaded. Runtime packages require an internet connection.",
          "Revise un original compatible en este navegador. El archivo no se carga al servidor. Los paquetes del entorno requieren conexión a internet.")}</p>
        <label className="select-control"><span>{t("Profile format", "Formato de perfil")}</span><select value={format} onChange={e => {
          reset(); setFormat(e.target.value as typeof format); setVertical(""); setUnits(false);
        }}><option value="">{t("Select format", "Seleccione formato")}</option><option value="pygimli-ert-ohm">{t("ERT · Wenner .ohm", "ERT · Wenner .ohm")}</option>
          <option value="pygimli-traveltime-sgt">{t("First arrivals · .sgt", "Primeras llegadas · .sgt")}</option></select></label>
        <label className="select-control"><span>{t("Original profile file", "Archivo de perfil original")}</span><input type="file" accept=".ohm,.sgt" onChange={e => { reset(); setFile(e.target.files?.[0] ?? null); }}/></label>
        <p className="plot-note">{t("Maximum 1,000,000 bytes.", "Máximo 1.000.000 bytes.")}</p>
        {([
          [t("Source identifier", "Identificador de fuente"), source, setSource],
          [t("Source citation", "Cita de fuente"), citation, setCitation],
          [t("Rights holder", "Titular de derechos"), holder, setHolder],
          [t("Horizontal reference or local frame", "Referencia horizontal o marco local"), frame, setFrame],
        ] as const).map(([label, value, setter]) => <label className="select-control" key={label}><span>{label}</span>
          <input maxLength={256} value={value} onChange={e => { reset(); setter(e.target.value); }}/></label>)}
        <label className="select-control"><span>{t("Vertical axis convention", "Convención del eje vertical")}</span><select value={vertical} onChange={e => { reset(); setVertical(e.target.value); }}>
          <option value="">{t("Select convention", "Seleccione convención")}</option><option value="up">{t("Positive up", "Positivo hacia arriba")}</option>
          {!ert && <><option value="down">{t("Positive down", "Positivo hacia abajo")}</option><option value="unknown">{t("Unknown", "Desconocida")}</option></>}
        </select></label>
        <label><input type="checkbox" checked={units} onChange={e => { reset(); setUnits(e.target.checked); }}/>{" "}
          {ert ? t("Coordinates are metres, z is up, and R is in ohms.", "Las coordenadas están en metros, z es positivo hacia arriba y R en ohmios.") :
            t("Coordinates are metres and arrival times are seconds.", "Las coordenadas están en metros y los tiempos en segundos.")}</label>
        <label><input type="checkbox" checked={permission} onChange={e => { reset(); setPermission(e.target.checked); }}/>{" "}
          {t("I have permission to process this file locally.", "Tengo permiso para procesar este archivo localmente.")}</label>
        <button className="btn primary" disabled={!ready || busy} onClick={() => void run()}>{busy ? t("Screening…", "Revisando…") : t("Run local profile QC", "Ejecutar control local")}</button>
        {busy && <button className="btn" onClick={reset}>{t("Cancel", "Cancelar")}</button>}
        {error && <p role="alert">{error}</p>}
      </div>
    </aside>
    <main className="instrument-main processing-main" aria-label={t("Profile QC results", "Resultados de control de perfil")}>
      {!result || !pairs || !sensors || !observations || !selected ? <section className="project-note"><h2>{t("Awaiting a profile", "Esperando un perfil")}</h2>
        <p>{t("Declare the source and physical conventions, then run the strict local parser.", "Declare la fuente y las convenciones físicas y ejecute el lector local estricto.")}</p></section> : <>
        <header className="processing-status"><strong>{t("Local QC complete", "Control local completado")}</strong><span>{sensors.length} {t("sensors", "sensores")} · {pairs.length} {t("measurements", "mediciones")}</span></header>
        <section className="project-note"><h2>{t("Profile geometry", "Geometría del perfil")}</h2>
          <p>{t("Select a sensor on the plot or inspect a measurement below. Coordinates retain the declared frame.", "Seleccione un sensor en el gráfico o inspeccione una medición. Las coordenadas conservan el marco declarado.")}</p>
          <Plot interactive x={sensors.map(p => p[0])} selectedIndex={sensor} onSelect={setSensor} title={t("Sensor profile", "Perfil de sensores")}
            xLabel={t("Local x [m]", "x local [m]")} yLabel={ert ? "z [m]" : "y [m]"} series={[{ name: t("Sensors", "Sensores"), values: sensors.map(p => p[1]), points: true }]}/>
          <label className="select-control"><span>{t("Sensor index (zero-based)", "Índice de sensor (desde cero)")}</span><input type="number" min={0} max={sensors.length-1} value={sensor} onChange={e => {
            const i = Number(e.target.value); if (Number.isInteger(i) && i >= 0 && i < sensors.length) setSensor(i);
          }}/></label><output>{sensors[sensor].join(" / ")} m</output>
        </section>
        <section className="project-note"><h2>{t("Measurement inspection", "Inspección de mediciones")}</h2>
          <label className="select-control"><span>{t("Measurement row (zero-based)", "Fila de medición (desde cero)")}</span><input type="number" min={0} max={pairs.length-1} value={row} onChange={e => selectRow(Number(e.target.value))}/></label>
          <button className="btn" disabled={row === 0} onClick={() => selectRow(row-1)}>{t("Previous row", "Fila anterior")}</button>{" "}
          <button className="btn" disabled={row === pairs.length-1} onClick={() => selectRow(row+1)}>{t("Next row", "Fila siguiente")}</button>
          <p>{ert ? "R" : "t"} · {observations[row]} {ert ? "Ω" : "s"} · {flagged ? t("Flagged for review", "Marcada para revisión") : t("Not flagged", "Sin marca")}</p>
          <table><thead><tr><th>{t("Role", "Rol")}</th><th>ID</th><th>x [m]</th><th>{ert ? "z [m]" : "y [m]"}</th></tr></thead>
            <tbody>{selected.map((id, i) => <tr key={i}><th>{(ert ? ["A", "B", "M", "N"] : ["S", "G"])[i]}</th><td>{id}</td><td>{sensors[id][0]}</td><td>{sensors[id][1]}</td></tr>)}</tbody></table>
        </section>
        {flatRows && <ErtFlatReferenceView rows={flatRows} selected={row} onSelect={selectRow} es={es}/>}
        <section className="project-note"><h2>{t("QC and provenance", "QC y procedencia")}</h2>
          <p>{t("Flags retain all rows. Instrument uncertainty is not supplied. No inversion or geological interpretation was performed.", "Las marcas conservan todas las filas. No se proporcionó incertidumbre instrumental. No se realizó inversión ni interpretación geológica.")}</p>
          <p>SHA-256 · <code>{result.source_sha256}</code></p>
          <details><summary>{t("Canonical QC details", "Detalles del control canónico")}</summary><pre>{JSON.stringify(result.screen.qc, null, 2)}</pre></details>
          <button className="btn" onClick={exportReceipt}>{t("Export local QC receipt", "Exportar recibo de control local")}</button>
        </section>
      </>}
    </main>
  </div>;
}
