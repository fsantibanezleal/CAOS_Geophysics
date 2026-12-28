import { useEffect, useRef, useState } from "react";
import type { MtLocalOptions } from "../api/mt-local";
import { canExploreStation, MAX_STATIONS, mtSample, nearestFrequency, screenMtCollection, type StationScreen } from "../api/mt-collection";
import { Plot } from "./ScientificPlots";
import { MtLocalInversePanel } from "./MtLocalInversePanel";

export function MtCollectionPanel({ es }: { es: boolean }) {
  const t = (en: string, sp: string) => es ? sp : en;
  const [files, setFiles] = useState<File[]>([]);
  const [units, setUnits] = useState<MtLocalOptions["units"] | "">("");
  const [sign, setSign] = useState<MtLocalOptions["sign_convention"] | "">("");
  const [variance, setVariance] = useState<MtLocalOptions["variance_convention"] | "">("");
  const [rows, setRows] = useState<StationScreen[] | null>(null);
  const [options, setOptions] = useState<MtLocalOptions | null>(null);
  const [busy, setBusy] = useState(false), [error, setError] = useState("");
  const [selected, setSelected] = useState(0), [target, setTarget] = useState(1);
  const active = useRef<AbortController | null>(null);
  const epoch = useRef(0);
  useEffect(() => () => { epoch.current++; active.current?.abort(); }, []);
  const reset = () => {
    epoch.current++; active.current?.abort(); active.current = null;
    setRows(null); setOptions(null); setBusy(false); setError(""); setSelected(0); setTarget(1);
  };
  const ready = files.length >= 2 && files.length <= MAX_STATIONS && !!units && !!sign && !!variance;
  async function run() {
    if (!ready || !units || !sign || !variance) return;
    const token = ++epoch.current;
    active.current?.abort();
    const controller = new AbortController();
    active.current = controller;
    const declarations: MtLocalOptions = { units, sign_convention: sign, variance_convention: variance,
      rotation: "preserve", rotation_reference: null };
    setBusy(true); setError(""); setRows(null);
    try {
      const result = await screenMtCollection(files, declarations, controller.signal);
      if (epoch.current !== token) return;
      const first = result.findIndex(r => r.status === "screened" && r.preview);
      setRows(result); setOptions(declarations);
      setSelected(Math.max(0, first));
      if (first >= 0) setTarget(result[first].preview!.frequencies_hz[0]);
    } catch (reason) {
      if (epoch.current === token) setError(reason instanceof Error ? reason.message : String(reason));
    } finally {
      if (epoch.current === token) { active.current = null; setBusy(false); }
    }
  }
  function exportReceipt() {
    if (!rows || !options) return;
    const receipt = { schema: "caos/edi-local-collection/v1", declarations: options, stations: rows,
      official_parser_verified: false, one_d_inversion_eligible: false, inversion_performed: false,
      comparison: "Nearest original frequency in log space; no interpolation." };
    const url = URL.createObjectURL(new Blob([JSON.stringify(receipt, null, 2)], { type: "application/json" }));
    const link = document.createElement("a"); link.href = url; link.download = "edi-station-collection.json"; link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 30000);
  }
  const current = rows?.[selected]?.preview;
  const index = current ? nearestFrequency(current.frequencies_hz, target) : 0;
  const samples = current ? current.frequencies_hz.map((_, i) => mtSample(current, i)) : [];
  return <details className="project-note">
    <summary>{t("Compare multiple EDI stations", "Comparar varias estaciones EDI")}</summary>
    <h2>{t("Local EDI station comparison", "Comparación local de estaciones EDI")}</h2>
    <p>{t("Select 2–6 original files. The declarations below must apply to every file. Frames are preserved; files stay in this browser.",
      "Seleccione entre 2 y 6 archivos originales. Las declaraciones deben aplicarse a todos. Se conservan los marcos y los archivos permanecen en el navegador.")}</p>
    <label className="select-control"><span>{t("EDI station files", "Archivos EDI de estaciones")}</span>
      <input type="file" accept=".edi" multiple onChange={e => { reset(); setFiles(Array.from(e.target.files ?? [])); }} /></label>
    <label className="select-control"><span>{t("Collection impedance units", "Unidades de impedancia de la colección")}</span>
      <select value={units} onChange={e => { reset(); setUnits(e.target.value as typeof units); }}>
        <option value="">{t("Select units", "Seleccione unidades")}</option><option value="ohm">E/H · Ω</option><option value="mt">mV/km/nT</option>
      </select></label>
    <label className="select-control"><span>{t("Collection time sign", "Signo temporal de la colección")}</span>
      <select value={sign} onChange={e => { reset(); setSign(e.target.value as typeof sign); }}>
        <option value="">{t("Select sign", "Seleccione signo")}</option><option value="+">+iωt</option><option value="-">−iωt</option>
      </select></label>
    <label className="select-control"><span>{t("Collection variance convention", "Convención de varianza de la colección")}</span>
      <select value={variance} onChange={e => { reset(); setVariance(e.target.value as typeof variance); }}>
        <option value="">{t("Select convention", "Seleccione convención")}</option><option value="complex">{t("Complex variance", "Varianza compleja")}</option>
        <option value="per-real-component">{t("Per real component", "Por componente real")}</option>
      </select></label>
    <button className="btn primary" disabled={!ready || busy} onClick={() => void run()}>
      {busy ? t("Screening stations…", "Controlando estaciones…") : t("Screen station collection", "Controlar colección de estaciones")}</button>
    {error && <p role="alert">{error}</p>}
    {rows && <section aria-label={t("Station comparison", "Comparación de estaciones")}>
      <h3>{t("Station receipts", "Recibos por estación")}</h3>
      <table><thead><tr><th>{t("Station / file", "Estación / archivo")}</th><th>{t("Screen", "Control")}</th>
        <th>WRMS xx / yy / xy+yx</th></tr></thead><tbody>{rows.map((r, i) => <tr key={i}>
          <th>{r.status === "screened" ? <button className="btn" aria-pressed={i === selected} onClick={() => setSelected(i)}>
            {r.preview!.id}</button> : r.preview?.id ?? r.filename}<small> · {r.filename}</small></th>
          <td>{r.status === "duplicate_station" ? t("Duplicate station ID", "ID de estación duplicado") :
            r.status === "error" ? t("Rejected", "Rechazado") :
            r.scores?.passes_screen ? t("Preliminary pass", "Aprobación preliminar") : t("Preliminary fail", "Rechazo preliminar")}
            {r.error && <p>{r.error}</p>}</td>
          <td>{r.scores ? [r.scores.xx_component_wrms, r.scores.yy_component_wrms, r.scores.antisymmetry_conservative_wrms]
            .map(v => v.toPrecision(4)).join(" / ") : t("Unavailable", "No disponible")}</td>
        </tr>)}</tbody></table>
      <p>{t("All results are preliminary. Official parser verification is pending. No station is admitted to M06 inversion.",
        "Todos los resultados son preliminares. La verificación del lector oficial está pendiente. Ninguna estación está admitida para inversión M06.")}</p>
      {current && rows[selected].status === "screened" && <>
        <h3>{t("Linked frequency views", "Vistas de frecuencia vinculadas")}</h3>
        <label className="select-control"><span>{t("Selected station", "Estación seleccionada")}</span>
          <select value={selected} onChange={e => setSelected(Number(e.target.value))}>
            {rows.map((r, i) => r.status === "screened" && <option key={i} value={i}>{r.preview!.id}</option>)}
          </select></label>
        <label className="select-control"><span>{t("Selected frequency", "Frecuencia seleccionada")}</span>
          <select value={index} onChange={e => setTarget(current.frequencies_hz[Number(e.target.value)])}>
            {current.frequencies_hz.map((f, i) => <option key={i} value={i}>{f} Hz</option>)}
          </select></label>
        <Plot x={current.frequencies_hz} series={[{ name: "Zxy", values: samples.map(s => s.xy_phase_deg), points: true }]}
          title={t("Observed Zxy phase", "Fase observada Zxy")} xLabel={t("Frequency [Hz]", "Frecuencia [Hz]")}
          yLabel="°" logX interactive selectedIndex={index} onSelect={i => {
            if (i >= 0 && i < current.frequencies_hz.length) setTarget(current.frequencies_hz[i]);
          }} />
        <p>{t("Each row uses its nearest measured frequency in log space. No interpolation is applied. Rotations are preserved.",
          "Cada fila usa su frecuencia medida más cercana en escala logarítmica. No se interpola. Se conservan las rotaciones.")}</p>
        <table><thead><tr><th>{t("Station", "Estación")}</th><th>Hz</th><th>ρxy [Ω m]</th><th>φxy [°]</th><th>{t("Rotation", "Rotación")} [°]</th></tr></thead>
          <tbody>{rows.map((r, i) => {
            if (r.status !== "screened" || !r.preview) return null;
            const sample = mtSample(r.preview, nearestFrequency(r.preview.frequencies_hz, target));
            return <tr key={i}><th><button className="btn" aria-pressed={i === selected} onClick={() => setSelected(i)}>{r.preview.id}</button></th>
              <td>{sample.frequency_hz.toPrecision(5)}</td><td>{sample.xy_apparent_ohm_m.toPrecision(5)}</td>
              <td>{sample.xy_phase_deg.toPrecision(5)}</td><td>{sample.rotation_deg.toPrecision(5)}</td></tr>;
          })}</tbody></table>
        {canExploreStation(rows[selected]) && options && files[selected] ? <>
          <p>{t("Exploratory solver available for this station only. The original file is screened again before fitting. Official M06 admission remains unverified.",
            "El solver exploratorio está disponible solo para esta estación. El archivo original se controla nuevamente antes del ajuste. La admisión oficial M06 sigue sin verificar.")}</p>
          <MtLocalInversePanel key={`${selected}:${rows[selected].sha256}`} es={es} file={files[selected]}
            options={options} screenPassed={true}/>
        </> : <p>{t("Exploratory inversion requires a unique station, a passing tensor screen and 12 to 64 frequencies.",
          "La inversión exploratoria requiere una estación única, un control tensorial aprobado y entre 12 y 64 frecuencias.")}</p>}
      </>}
      <button className="btn" onClick={exportReceipt}>{t("Export collection receipt", "Exportar recibo de colección")}</button>
    </section>}
  </details>;
}
