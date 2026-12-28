import { useEffect, useMemo, useRef, useState } from "react";
import type { MagneticRow } from "../api/magnetic-result";
import { verifyMagneticLocalView, verifyOriginalBytes, type MagneticLocalView, type MagneticResolutionArrays } from "../api/magnetic-local-result";
import { color } from "../science";
import { MagneticModelVolume } from "./MagneticModelVolume";
import { residualSpectrum } from "../api/magnetic-spectrum";
import { MagneticSurveyIntakePreview } from "./MagneticSurveyIntakePreview";
import { MagneticPredictiveVerdict } from "./MagneticPredictiveVerdict";
import { MagneticCoverageMap } from "./MagneticCoverageMap";

const MAX_VIEW_BYTES = 64 * 1024 ** 2;
const number = (value: number, es: boolean) => new Intl.NumberFormat(es ? "es-CL" : "en-US", { maximumSignificantDigits: 7 }).format(value);
const finiteRange = (values: number[]): [number, number] => {
  if (!values.length) return [-1, 1];
  let low = Math.min(...values), high = Math.max(...values);
  if (low === high) { const pad = Math.max(Math.abs(low) * 0.05, 1e-12); low -= pad; high += pad; }
  return [low, high];
};
function edges(widths: number[], origin: number) { return [origin, ...widths.reduce<number[]>((out, width) => { out.push(out.at(-1)! + width); return out; }, [origin])]; }

export function MagneticSurveyResultWorkbench({ es, onCurated }: { es: boolean; onCurated: () => void }) {
  const t = (en: string, sp: string) => es ? sp : en;
  const [viewFile, setViewFile] = useState<File | null>(null), [originalFile, setOriginalFile] = useState<File | null>(null);
  const [view, setView] = useState<MagneticLocalView | null>(null), [error, setError] = useState("");
  const [busy, setBusy] = useState(false), [component, setComponent] = useState(0), [quantity, setQuantity] = useState<"observed" | "predicted" | "residual">("residual");
  const [layer, setLayer] = useState(0), [angle, setAngle] = useState(25), [angleStep, setAngleStep] = useState(10), [orbit, setOrbit] = useState(false);
  const [selectedRow, setSelectedRow] = useState<MagneticRow | null>(null), [mobileOpen, setMobileOpen] = useState(false);
  const [resolutionColumn, setResolutionColumn] = useState(0);
  const [sensitivityMode, setSensitivityMode] = useState<"physical" | "whitened">("physical");
  const groups = useMemo(() => [...new Set(view?.rows.map(row => row.group_id) ?? [])], [view]);
  const [spectrumGroup, setSpectrumGroup] = useState("");
  const group = groups.includes(spectrumGroup) ? spectrumGroup : groups[0];
  const spectrum = useMemo(() => view && group ? residualSpectrum(view.rows, group, component) : null, [view, group, component]);
  const lineRows = useMemo(() => view?.rows.filter(row => row.group_id === group) ?? [], [view, group]);
  const selectRow = (row: MagneticRow) => { setSelectedRow(row); setSpectrumGroup(row.group_id); };
  const epoch = useRef(0);

  useEffect(() => () => { epoch.current++; }, []);
  useEffect(() => {
    if (!orbit || matchMedia("(prefers-reduced-motion: reduce)").matches) { setOrbit(false); return; }
    const timer = window.setInterval(() => setAngle(value => (value + angleStep) % 360), 500);
    return () => window.clearInterval(timer);
  }, [orbit, angleStep]);

  const open = async () => {
    if (!viewFile || !originalFile) return;
    const token = ++epoch.current;
    setBusy(true); setError(""); setView(null); setSelectedRow(null);
    try {
      if (viewFile.size < 1 || viewFile.size > MAX_VIEW_BYTES) throw new Error(t("Result view exceeds its 64 MiB limit.", "La vista de resultados supera el límite de 64 MiB."));
      const raw = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(await viewFile.arrayBuffer())) as unknown;
      const checked = await verifyMagneticLocalView(raw);
      await verifyOriginalBytes(originalFile, checked);
      if (epoch.current !== token) return;
      setComponent(0); setLayer(0); setAngle(25); setResolutionColumn(0); setView(checked);
    } catch (reason) {
      if (epoch.current === token) setError(reason instanceof Error ? reason.message : String(reason));
    } finally { if (epoch.current === token) setBusy(false); }
  };
  const reset = (kind: "view" | "original", file: File | null) => {
    epoch.current++; setView(null); setSelectedRow(null); setError(""); setOrbit(false);
    if (kind === "view") setViewFile(file); else setOriginalFile(file);
  };
  const cells = useMemo(() => view ? view.model.active_indices.data.map((rawIndex, activeIndex) => {
    const index = Number(rawIndex), nx = view.mesh.widths_x_m.data.length, ny = view.mesh.widths_y_m.data.length;
    const x = index % nx, y = Math.floor(index / nx) % ny, z = Math.floor(index / (nx * ny));
    const wx = Number(view.mesh.widths_x_m.data[x]), wy = Number(view.mesh.widths_y_m.data[y]), wz = Number(view.mesh.widths_z_m.data[z]);
    const ox = Number(view.mesh.origin_m.data[0]), oy = Number(view.mesh.origin_m.data[1]), oz = Number(view.mesh.origin_m.data[2]);
    const x0 = ox + view.mesh.widths_x_m.data.slice(0, x).reduce<number>((a, b) => a + Number(b), 0);
    const y0 = oy + view.mesh.widths_y_m.data.slice(0, y).reduce<number>((a, b) => a + Number(b), 0);
    const z0 = oz + view.mesh.widths_z_m.data.slice(0, z).reduce<number>((a, b) => a + Number(b), 0);
    return { index, activeIndex, x, y, z, x0, y0, z0, wx, wy, wz, chi: Number(view.model.chi_si.data[activeIndex]) };
  }) : [], [view]);
  const chiRange = useMemo(() => finiteRange(cells.map(cell => cell.chi)), [cells]);
  const resolution = view?.diagnostics.resolution_kind === "local_fixed_objective"
    ? view.diagnostics.resolution_arrays as unknown as MagneticResolutionArrays : null;
  const responseCells = useMemo(() => resolution ? cells.map(cell => ({ ...cell,
    chi: Number(resolution.point_spread.data[cell.activeIndex * resolution.selected_indices.data.length + resolutionColumn])
  })) : [], [cells, resolution, resolutionColumn]);
  const responseRange = useMemo(() => finiteRange(responseCells.map(cell => cell.chi)), [responseCells]);
  const sensitivity = view?.sensitivity;
  const sensitivityCells = useMemo(() => sensitivity ? cells.map(cell => ({ ...cell,
    chi: Number((sensitivityMode === "physical" ? sensitivity.physical_nT_per_si : sensitivity.whitened_per_si).data[cell.activeIndex])
  })) : [], [cells, sensitivity, sensitivityMode]);
  const sensitivityRange = useMemo(() => finiteRange(sensitivityCells.map(cell => cell.chi)), [sensitivityCells]);
  const rows = view?.rows ?? [];
  const sampleValues = rows.filter(row => row.usable).map(row => quantity === "observed" ? row.observed_nT[component] : quantity === "predicted" ? row.predicted_nT?.[component] : row.residual_nT?.[component]).filter((value): value is number => typeof value === "number" && Number.isFinite(value));
  const sampleRange = finiteRange(sampleValues);
  const xExtent = finiteRange(rows.map(row => row.xyz_m[0])), yExtent = finiteRange(rows.map(row => row.xyz_m[1]));
  const selectedMetrics = view?.metrics.outer as Record<string, unknown> | undefined;

  const download = () => {
    if (!view) return;
    const blob = new Blob([JSON.stringify(view, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob), link = document.createElement("a");
    link.href = url; link.download = `${view.source.id}-magnetic-result-view.json`; link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 30_000);
  };

  return <div className="page-body wide workbench processing-workbench m04-local-result-workbench">
    <aside className={`instrument-sidebar processing-sidebar ${mobileOpen ? "expanded" : ""}`}>
      <nav className="processing-actions"><button className="btn" onClick={onCurated}>{t("Return to experiments", "Volver a experimentos")}</button></nav>
      <div className="instrument-brand"><span className="small-caps">M04 · MAGNETIC SURVEY · LOCAL RESULT</span><h1>{t("Inspect an inversion bundle", "Inspeccionar un paquete de inversión")}</h1><p>{t("Open the browser view exported by the local M04 pipeline together with the exact original acquisition file.", "Abra la vista de navegador exportada por la tubería M04 local junto con el archivo original exacto de adquisición.")}</p></div>
      <button className="btn mobile-controls-toggle" aria-expanded={mobileOpen} onClick={() => setMobileOpen(value => !value)}>{mobileOpen ? t("Close controls", "Cerrar controles") : t("Open result files", "Abrir archivos de resultados")}</button>
      <div className="processing-controls">
        <MagneticSurveyIntakePreview es={es} />
        <label className="select-control"><span>{t("M04 result-view.json", "result-view.json de M04")}</span><input className="select" type="file" accept=".json,application/json" onChange={event => reset("view", event.currentTarget.files?.[0] ?? null)} /></label>
        <label className="select-control"><span>{t("Exact original acquisition file", "Archivo original exacto de adquisición")}</span><input className="select" type="file" onChange={event => reset("original", event.currentTarget.files?.[0] ?? null)} /></label>
        <button className="btn primary" disabled={!viewFile || !originalFile || busy} onClick={() => void open()}>{busy ? t("Verifying bundle and source…", "Verificando paquete y fuente…") : t("Verify and inspect", "Verificar e inspeccionar")}</button>
        {error && <p role="alert" className="project-error">{error}</p>}
        <p className="project-note">{t("Files stay in this browser. The original SHA-256 and byte count are checked against the result projection; every exported numeric descriptor is checked again. A local digest detects accidental changes but does not authenticate the solver or prove a field result.", "Los archivos permanecen en este navegador. Se comprueban el SHA-256 y el tamaño del original frente a la proyección; también se verifican los descriptores numéricos. Un digest local detecta cambios accidentales, pero no autentica el solver ni demuestra un resultado de campo.")}</p>
        <details className="processing-provenance"><summary>{t("Calculate with your survey", "Calcular con su levantamiento")}</summary>
          <p>{t("The local M04 pipeline accepts a georeferenced CSV and explicit physical metadata. Export the synthetic example to inspect the required columns and metadata, then adapt them to your survey. The full inverse runs locally.", "La tubería M04 local acepta un CSV georreferenciado y metadatos físicos explícitos. Exporte el ejemplo sintético para consultar las columnas y los metadatos, y adáptelos a su levantamiento. La inversión completa se ejecuta localmente.")}</p>
          <pre><code>{"python scripts/export_m04_intake_example.py --output-dir <new-data-dir>\npython data-pipeline/run_magnetic_survey.py intake --metadata <metadata.json> --table <acquisition.csv> --output-dir <new-intake-dir>\npython data-pipeline/run_magnetic_survey.py run --request <intake-dir>/request.json --original <intake-dir>/observations.csv --output-dir <new-result-dir>"}</code></pre>
          <p>{t("Open result-view.json from the result directory and observations.csv from the intake directory. See docs/guides/m04-magnetic-inversion.md for the complete input contract.", "Abra result-view.json del directorio de resultados y observations.csv del directorio de entrada. Consulte docs/guides/m04-inversion-magnetica.md para el contrato completo.")}</p>
        </details>
      </div>
    </aside>
    <main className="instrument-main processing-main" aria-label={t("Magnetic inversion result inspection", "Inspección del resultado de inversión magnética")}>
      {!view && <section className="project-note"><h2>{t("No result loaded", "No hay resultados cargados")}</h2><p>{t("This viewer never supplies a sample result or runs a second calculation. Select a completed local result view and the original file whose bytes it records.", "Esta vista nunca carga un ejemplo ni ejecuta un segundo cálculo. Seleccione una vista local de resultados completa y el archivo original cuyos bytes registra.")}</p></section>}
      {view && <>
        <header className="processing-status"><strong>{t("Local M04 result", "Resultado local M04")}</strong><span>{view.source.id} · {view.quantity} · {view.components.join(" / ")}</span></header>
        <section className="processing-summary">
          <span>{t("Rows", "Filas")} {view.rows.length} · {t("usable", "utilizables")} {view.rows.filter(row => row.usable).length}</span>
          <span>{t("Selected candidate", "Candidato elegido")} {view.selected}</span>
          <span>{t("Outer RMS", "RMS externo")} {number(Number(selectedMetrics?.rms_nT ?? NaN), es)} nT</span>
          <span>φd {number(Number(selectedMetrics?.phi_d ?? NaN), es)}</span>
          <button className="btn" onClick={download}>{t("Export verified view JSON", "Exportar JSON de la vista verificada")}</button>
        </section>
        <MagneticPredictiveVerdict view={view} es={es} />
        <section className="project-note" data-testid="m04-local-source-identity"><h2>{t("Source and acceptance boundary", "Fuente y límite de aceptación")}</h2><p><code>{view.source.original_sha256}</code> · {view.source.original_bytes.toLocaleString(es ? "es-CL" : "en-US")} bytes · {view.source.rights}</p><p>{t("This artifact records a local replay. Its own claims remain false for field source verification, known geology, method acceptance and online admission. The outer score is displayed as stored and is not recomputed or used for tuning here.", "Este artefacto registra una reproducción local. Sus afirmaciones siguen en falso para fuente de campo verificada, geología conocida, aceptación del método y admisión en línea. El puntaje externo se muestra como fue guardado; aquí no se recalcula ni se usa para ajustar.")}</p></section>

        <section className="project-note" data-testid="m04-linked-observation-view"><h2>{t("Acquisition rows and signed data residuals", "Filas de adquisición y residuos de datos con signo")}</h2>
          <div className="processing-summary"><label className="select-control"><span>{t("Displayed quantity", "Magnitud mostrada")}</span><select className="select" value={quantity} onChange={event => setQuantity(event.target.value as typeof quantity)}><option value="observed">{t("Observed", "Observado")}</option><option value="predicted">{t("Predicted", "Predicho")}</option><option value="residual">{t("Observed − predicted", "Observado − predicho")}</option></select></label>
            {view.components.length > 1 && <label className="select-control"><span>{t("Vector component", "Componente vectorial")}</span><select className="select" value={component} onChange={event => setComponent(Number(event.target.value))}>{view.components.map((name, index) => <option key={name} value={index}>{name}</option>)}</select></label>}
            <span>{t("Color scale", "Escala de color")} {number(sampleRange[0], es)}–{number(sampleRange[1], es)} nT</span></div>
          <svg viewBox="0 0 820 430" role="img" aria-label={t("Original magnetic acquisition geometry colored by selected value", "Geometría magnética original coloreada por la magnitud elegida")} style={{ width: "100%", minHeight: 260, maxHeight: 520, background: "var(--color-surface-2)" }}>
            <line x1="82" y1="350" x2="780" y2="350" stroke="var(--color-border)"/><line x1="82" y1="35" x2="82" y2="350" stroke="var(--color-border)"/>
            {rows.map(row => {
              const x = 92 + 678 * (row.xyz_m[0] - xExtent[0]) / (xExtent[1] - xExtent[0]);
              const y = 342 - 294 * (row.xyz_m[1] - yExtent[0]) / (yExtent[1] - yExtent[0]);
              const value = quantity === "observed" ? row.observed_nT[component] : quantity === "predicted" ? row.predicted_nT?.[component] : row.residual_nT?.[component];
              const fill = row.usable && typeof value === "number" ? color(value, sampleRange, "field") : "var(--color-fg-subtle)";
              return <g key={row.row_id} onMouseEnter={() => selectRow(row)} onFocus={() => selectRow(row)} onClick={() => selectRow(row)} onKeyDown={event => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); selectRow(row); } }} tabIndex={0} role="button" aria-label={`${row.row_id} · ${row.role} · ${value ?? "QC only"}`}>
                <circle cx={x} cy={y} r={row.role === "outer" ? 5 : 4} fill={fill} stroke={row.role === "outer" ? "var(--color-fg)" : "var(--color-surface)"} strokeWidth={row.role === "outer" ? 2 : 1}/><title>{row.row_id} · {row.group_id} · {row.role} · {value === undefined ? t("no prediction", "sin predicción") : `${number(value, es)} nT`}</title>
              </g>;
            })}
            <text x="430" y="395" textAnchor="middle">Easting [m]</text><text x="22" y="195" transform="rotate(-90 22 195)" textAnchor="middle">Northing [m]</text><text x="90" y="24">{quantity === "residual" ? t("Residual = observed − predicted", "Residuo = observado − predicho") : t(quantity, quantity === "observed" ? "observado" : "predicho")} · {t("outer rows outlined", "filas externas delineadas")}</text>
          </svg>
          <p className="project-note" aria-live="polite">{selectedRow ? `${selectedRow.row_id} · ${selectedRow.group_id} · row ${selectedRow.row + 1} · ${selectedRow.role} · ${selectedRow.qc_reason ?? t("usable", "utilizable")} · E ${number(selectedRow.xyz_m[0], es)} m · N ${number(selectedRow.xyz_m[1], es)} m · Z ${number(selectedRow.xyz_m[2], es)} m · ${quantity === "observed" ? number(selectedRow.observed_nT[component], es) : quantity === "predicted" ? number(selectedRow.predicted_nT?.[component] ?? NaN, es) : number(selectedRow.residual_nT?.[component] ?? NaN, es)} nT` : t("Focus or point to a row to inspect its original identity and values.", "Enfoque o apunte a una fila para inspeccionar su identidad original y sus valores.")}</p>
        </section>

        <section className="project-note" data-testid="m04-linked-model-view"><h2>{t("3D susceptibility model and physical section", "Modelo 3D de susceptibilidad y sección física")}</h2>
          <div className="processing-summary"><label className="range-control"><span>{t("View angle", "Ángulo de vista")}<output>{angle}°</output></span><input className="range" type="range" min="0" max="359" step={angleStep} value={angle} onChange={event => { setOrbit(false); setAngle(Number(event.target.value)); }}/></label>
            <label className="select-control"><span>{t("Angle step", "Paso angular")}</span><select className="select" value={angleStep} onChange={event => setAngleStep(Number(event.target.value))}>{[1, 5, 10, 15, 30, 45, 90].map(value => <option key={value} value={value}>{value}°</option>)}</select></label>
            <button className="btn" onClick={() => setOrbit(value => !value)} disabled={matchMedia("(prefers-reduced-motion: reduce)").matches}>{orbit ? t("Pause orbit", "Pausar órbita") : t("Start orbit", "Iniciar órbita")}</button>
            <label className="range-control"><span>{t("Depth cell layer", "Capa de profundidad")}<output>{layer + 1}/{view.mesh.widths_z_m.data.length}</output></span><input className="range" type="range" min="0" max={view.mesh.widths_z_m.data.length - 1} step="1" value={layer} onChange={event => setLayer(Number(event.target.value))}/></label></div>
          <div className="two-plots"><div><h3>{t("3D cell volume · E/N/U", "Volumen de celdas 3D · E/N/U")}</h3><MagneticModelVolume cells={cells} range={chiRange} angle={angle} es={es}/>
            <div className="scale-legend" role="img" aria-label={t("Sequential susceptibility color scale in dimensionless SI units", "Escala secuencial de susceptibilidad en unidades SI adimensionales")}><span>{number(chiRange[0], es)} SI</span><i style={{ background: `linear-gradient(90deg, ${color(chiRange[0], chiRange, "earth")}, ${color(chiRange[0] + (chiRange[1] - chiRange[0]) * .25, chiRange, "earth")}, ${color((chiRange[0] + chiRange[1]) / 2, chiRange, "earth")}, ${color(chiRange[0] + (chiRange[1] - chiRange[0]) * .75, chiRange, "earth")}, ${color(chiRange[1], chiRange, "earth")})` }}/><span>{number(chiRange[1], es)} SI</span></div>
            <p className="plot-note">{t("Magnetic susceptibility χ is dimensionless (SI). Drag to orbit, scroll to zoom, and use arrow keys when the volume is focused. Cell widths and values are the exported solver arrays; camera motion changes only the view.", "La susceptibilidad magnética χ es adimensional (SI). Arrastre para orbitar, use la rueda para acercar y las flechas cuando el volumen esté enfocado. Los anchos y valores provienen de los arreglos exportados del solver; la cámara solo cambia la vista.")}</p></div>
            <div><h3>{t("XY slice at selected depth layer", "Sección XY en la capa seleccionada")}</h3><svg viewBox="0 0 720 440" role="img" aria-label={t(`Susceptibility section, depth layer ${layer + 1}`, `Sección de susceptibilidad, capa ${layer + 1}`)} style={{ width: "100%", background: "var(--color-surface-2)" }}>
              {(() => { const xw = view.mesh.widths_x_m.data.map(Number), yw = view.mesh.widths_y_m.data.map(Number), xe = edges(xw, Number(view.mesh.origin_m.data[0])), ye = edges(yw, Number(view.mesh.origin_m.data[1])); const width = xe.at(-1)! - xe[0], height = ye.at(-1)! - ye[0]; return cells.filter(cell => cell.z === layer).map(cell => { const x = 55 + 610 * (cell.x0 - xe[0]) / width, y = 375 - 340 * (cell.y0 + cell.wy - ye[0]) / height, w = 610 * cell.wx / width, h = 340 * cell.wy / height; return <rect key={cell.index} x={x} y={y} width={Math.max(.2,w)} height={Math.max(.2,h)} fill={color(cell.chi, chiRange, "earth")} stroke="var(--color-surface)" strokeWidth=".5"><title>{`cell ${cell.index} · χ=${cell.chi} SI · depth ${number(cell.z0, es)}–${number(cell.z0+cell.wz, es)} m`}</title></rect>; }); })()}
              <text x="360" y="420" textAnchor="middle">Easting [m]</text><text x="22" y="190" transform="rotate(-90 22 190)" textAnchor="middle">Northing [m]</text></svg><p className="plot-note">{t("The selected layer retains the mesh cell widths and origin. Susceptibility is shown in SI; a zero-valued model remains zero.", "La capa seleccionada conserva anchos y origen de las celdas. La susceptibilidad se muestra en SI; un modelo cero permanece en cero.")}</p></div></div>
        </section>

        {sensitivity && <section className="project-note" data-testid="m04-local-sensitivity"><h2>{t("Magnetic sensitivity by cell", "Sensibilidad magnética por celda")}</h2>
          <p>{t("Each value is the L2 norm of one physical susceptibility derivative column, using development observations at the final model. Whitening applies the declared observation noise covariance. Outer observations are excluded.", "Cada valor es la norma L2 de una columna de derivadas respecto de la susceptibilidad física, usando observaciones de desarrollo en el modelo final. El blanqueo aplica la covarianza de ruido declarada. Se excluyen las observaciones externas.")}</p>
          <label className="select-control"><span>{t("Sensitivity measure", "Medida de sensibilidad")}</span><select className="select" value={sensitivityMode} onChange={event => setSensitivityMode(event.target.value as "physical" | "whitened")}><option value="physical">{t("Physical · nT / SI", "Física · nT / SI")}</option><option value="whitened">{t("Whitened · 1 / SI", "Blanqueada · 1 / SI")}</option></select></label>
          <MagneticModelVolume cells={sensitivityCells} range={sensitivityRange} angle={angle} es={es} sensitivity />
          <div className="scale-legend"><span>{number(sensitivityRange[0], es)} {sensitivityMode === "physical" ? "nT/SI" : "1/SI"}</span><i style={{ background: `linear-gradient(90deg, ${color(sensitivityRange[0], sensitivityRange, "earth")}, ${color((sensitivityRange[0]+sensitivityRange[1])/2, sensitivityRange, "earth")}, ${color(sensitivityRange[1], sensitivityRange, "earth")})` }}/><span>{number(sensitivityRange[1], es)} {sensitivityMode === "physical" ? "nT/SI" : "1/SI"}</span></div>
        </section>}
        {resolution && <section className="project-note" data-testid="m04-local-resolution"><h2>{t("Local model resolution", "Resolución local del modelo")}</h2>
          <p>{t("Each column gives the linearized recovered response to a unit change in one true active cell. Bound-locked output cells remain fixed. Sparse results use the frozen IRLS quadratic. These values do not represent posterior uncertainty.", "Cada columna da la respuesta recuperada linealizada a un cambio unitario en una celda activa verdadera. Las celdas de salida fijadas por límites permanecen fijas. Los resultados dispersos usan la cuadrática IRLS congelada. Estos valores no representan incertidumbre posterior.")}</p>
          <label className="select-control"><span>{t("Perturbed active cell", "Celda activa perturbada")}</span><select className="select" value={resolutionColumn} onChange={event => setResolutionColumn(Number(event.target.value))}>{resolution.selected_indices.data.map((index, i) => <option key={Number(index)} value={i}>{Number(index) + 1}</option>)}</select></label>
          <p aria-live="polite">{(() => { const cell = cells[Number(resolution.selected_indices.data[resolutionColumn])]; return cell ? `${t("Cell centre", "Centro de celda")} · E ${number(cell.x0 + cell.wx/2, es)} m · N ${number(cell.y0 + cell.wy/2, es)} m · U ${number(cell.z0 + cell.wz/2, es)} m` : ""; })()}</p>
          <MagneticModelVolume cells={responseCells} range={responseRange} angle={angle} es={es} resolution />
          <div className="scale-legend"><span>{number(responseRange[0], es)}</span><i style={{ background: `linear-gradient(90deg, ${color(responseRange[0], responseRange, "earth")}, ${color((responseRange[0]+responseRange[1])/2, responseRange, "earth")}, ${color(responseRange[1], responseRange, "earth")})` }}/><span>{number(responseRange[1], es)}</span></div>
          <p className="plot-note">{t("Dimensionless local response. Orbit and zoom the physical mesh; the angle control above also applies to this volume.", "Respuesta local adimensional. Orbite y acerque la malla física. El control angular anterior también se aplica a este volumen.")}</p>
          {resolution.diagonal && <p>{t("Diagonal response range", "Rango de respuesta diagonal")} {finiteRange(resolution.diagonal.data.map(Number)).map(value => number(value, es)).join(" – ")}</p>}
          {resolution.singular_values && <details className="processing-provenance"><summary>{t("Whitened free-face singular values", "Valores singulares de la cara libre blanqueada")}</summary><p>{resolution.singular_values.data.map(value => number(Number(value), es)).join(" · ")}</p></details>}
        </section>}
        <section className="project-note" data-testid="m04-coverage"><h2>{t("Survey coverage by source group", "Cobertura por grupo de origen")}</h2>
          <MagneticCoverageMap rows={view.rows} selected={selectedRow} onSelect={selectRow} es={es}/>
          <div style={{overflowX:"auto"}}><table className="data-table"><thead><tr><th>{t("Group", "Grupo")}</th><th>{t("Usable / original", "Utilizables / originales")}</th><th>{t("Partition", "Partición")}</th></tr></thead><tbody>
            {groups.map(id => { const rows = view.rows.filter(row => row.group_id === id), usable = rows.filter(row => row.usable).length; return <tr key={id}><td><button className="btn" aria-pressed={group === id} onClick={() => selectRow(rows[0])}>{id}</button></td><td>{usable} / {rows.length}</td><td>{[...new Set(rows.map(row => row.role))].join(" / ")}</td></tr>; })}
          </tbody></table></div>
        </section>
        <section className="project-note" data-testid="m04-line-profile"><h2>{t("Original line samples", "Muestras originales por línea")}</h2>
          <label className="select-control"><span>{t("Source group", "Grupo de origen")}</span><select className="select" value={group ?? ""} onChange={event => setSpectrumGroup(event.target.value)}>{groups.map(id => <option key={id} value={id}>{id}</option>)}</select></label>
          {(() => {
            const values = lineRows.flatMap(row => row.usable ? [row.observed_nT[component], row.predicted_nT?.[component]].filter((v): v is number => typeof v === "number" && Number.isFinite(v)) : []);
            if (!values.length) return <p>{t("No usable values in this group.", "No hay valores utilizables en este grupo.")}</p>;
            const [lo, hi] = finiteRange(values), px = (i: number) => 85 + 690 * i / Math.max(1, lineRows.length - 1), py = (v: number) => 250 - 210 * (v - lo) / (hi - lo);
            return <svg viewBox="0 0 820 300" role="img" aria-label={t("Observed and predicted values by original sample order", "Valores observados y predichos por orden original")} style={{width:"100%", background:"var(--color-surface-2)"}}>
              <path d="M85 30 V250 H775" fill="none" stroke="var(--color-border)"/>
              {(["observed", "predicted"] as const).map(series => <g key={series}>{lineRows.map((row,i) => { const v = series === "observed" ? row.observed_nT[component] : row.predicted_nT?.[component]; return row.usable && typeof v === "number" && Number.isFinite(v) ? <circle key={row.row_id} cx={px(i)} cy={py(v)} r={selectedRow?.row_id === row.row_id ? 6 : 3} fill={series === "observed" ? "var(--color-accent)" : "var(--color-fg-muted)"} stroke="var(--color-surface)" onMouseEnter={() => selectRow(row)}><title>{`${row.row_id} · ${series} · ${number(v,es)} nT`}</title></circle> : null; })}</g>)}
              <text x="80" y="35" textAnchor="end">{number(hi,es)}</text><text x="80" y="250" textAnchor="end">{number(lo,es)}</text><text x="85" y="18">nT</text>
              <text x="430" y="287" textAnchor="middle">{t("Original sample order", "Orden original de muestras")}</text>
            </svg>;
          })()}
          <p className="plot-note">{t("Accent points are observed; muted points are predicted. Missing or excluded rows are left blank.", "Los puntos destacados son observados y los atenuados son predichos. Las filas faltantes o excluidas quedan en blanco.")}</p>
        </section>
        <section className="project-note" data-testid="m04-residual-spectrum"><h2>{t("Along-line residual spectrum", "Espectro del residuo por línea")}</h2>
          <label className="select-control"><span>{t("Source group", "Grupo de origen")}</span><select className="select" value={group ?? ""} onChange={event => setSpectrumGroup(event.target.value)}>{groups.map(id => <option key={id} value={id}>{id}</option>)}</select></label>
          {spectrum && "reason" in spectrum ? <p>{t("Spectrum unavailable for this group. At least four contiguous, uniformly spaced horizontal samples with valid residuals are required.", "Espectro no disponible para este grupo. Se requieren al menos cuatro muestras horizontales contiguas, equiespaciadas y con residuos válidos.")}</p> : spectrum && <>
            <svg viewBox="0 0 820 310" role="img" aria-label={t("One-sided horizontal-distance residual power spectrum", "Espectro unilateral de potencia residual en distancia horizontal")} style={{width:"100%", background:"var(--color-surface-2)"}}>
              {(() => { const max = Math.max(...spectrum.power, 1e-15), fmax = spectrum.frequencies.at(-1)!; return <>
                <path d="M80 25 V255 H790" fill="none" stroke="var(--color-border)"/>
                <polyline points={spectrum.power.map((p,i) => `${80 + 710*spectrum.frequencies[i]/fmax},${255-220*p/max}`).join(" ")} fill="none" stroke="var(--color-accent)" strokeWidth="2"/>
                <text x="80" y="20">{number(max,es)} nT²·m</text><text x="80" y="273">0</text><text x="790" y="273" textAnchor="end">{number(fmax,es)}</text>
                <text x="435" y="300" textAnchor="middle">{t("Horizontal frequency [cycles/m]", "Frecuencia horizontal [ciclos/m]")}</text>
              </>; })()}
            </svg><p className="plot-note">{t("Horizontal spacing", "Espaciado horizontal")} {number(spectrum.spacing,es)} m · {t("Hann window, mean removed, one-sided periodogram. Uses horizontal distance, not 3D arc length.", "Ventana Hann, media removida, periodograma unilateral. Usa distancia horizontal, no longitud de arco 3D.")}</p>
          </>}
        </section>
        <section className="project-note" data-testid="m04-objective-history"><h2>{t("Recorded objective history", "Historial de objetivo registrado")}</h2>
          {view.history.length ? <svg viewBox="0 0 820 300" role="img" aria-label={t("Recorded objective by solver evaluation", "Objetivo registrado por evaluación del solver")} style={{ width: "100%", background: "var(--color-surface-2)" }}>{(() => { const values = view.history.map(item => Number(item.objective)).filter(Number.isFinite), range = finiteRange(values), points = view.history.map((item, index) => `${80 + 720 * index / Math.max(1,view.history.length-1)},${270 - 230 * (Number(item.objective)-range[0]) / (range[1]-range[0])}`).join(" "); return <><line x1="80" y1="270" x2="800" y2="270" stroke="var(--color-border)"/><line x1="80" y1="30" x2="80" y2="270" stroke="var(--color-border)"/><polyline points={points} fill="none" stroke="var(--color-accent)" strokeWidth="2"/>{view.history.map((item,index)=><circle key={`${String(item.candidate)}-${String(item.outer_iteration)}-${String(item.inner_iteration)}`} cx={80+720*index/Math.max(1,view.history.length-1)} cy={270-230*(Number(item.objective)-range[0])/(range[1]-range[0])} r="3" fill="var(--color-accent)"><title>{`${item.candidate} · ${item.phase} · step ${item.outer_iteration} · objective ${item.objective} · KKT∞ ${item.kkt_inf}`}</title></circle>)}<text x="440" y="294" textAnchor="middle">{t("Recorded evaluation index", "Índice de evaluación registrado")}</text><text x="18" y="150" transform="rotate(-90 18 150)" textAnchor="middle">Objective · {number(range[0],es)}–{number(range[1],es)}</text></>; })()}</svg> : <p>{t("This bundle contains no optimizer history rows; no trajectory is inferred or synthesized.", "Este paquete no contiene filas del historial del optimizador; no se infiere ni sintetiza una trayectoria.")}</p>}
          <details className="processing-provenance"><summary>{t("Candidate and provenance records", "Registros de candidatos y procedencia")}</summary><p>{t("Outer metrics are retained separately from candidate selection. Failed candidates remain in the result.", "Las métricas externas se conservan separadas de la selección de candidatos. Los candidatos fallidos permanecen en el resultado.")}</p><pre>{JSON.stringify({metrics:view.metrics,candidates:view.candidates,provenance:view.provenance,diagnostics:view.diagnostics},null,2)}</pre></details>
        </section>
      </>}
    </main>
  </div>;
}
