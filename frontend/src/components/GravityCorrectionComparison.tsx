import { useMemo, useState } from "react";
import { compareGravityCorrections } from "../api/gravity-correction-comparison";
import type { GravityInput, GravityOptions, GravityTarget } from "../api/gravity-local-corrections";
import { formatNumber } from "../lib/number-format";

const PAGE_SIZE = 50;

export function GravityCorrectionComparison({ es, rows, options, source }: {
  es: boolean;
  rows: GravityInput[];
  options: GravityOptions;
  source: { filename: string; sha256: string; citation: string; kind: string;
    instrument: { calibration: string; drift: string; tide: string }; instrumentCitation: string };
}) {
  const t = (en: string, sp: string) => es ? sp : en;
  const fmt = (n: number) => formatNumber(n, es ? "es-CL" : "en-US", { maximumFractionDigits: 4 });
  const [target, setTarget] = useState<GravityTarget>("bouguer_disturbance");
  const [result, setResult] = useState<ReturnType<typeof compareGravityCorrections> | null>(null);
  const [query, setQuery] = useState(""), [flaggedOnly, setFlaggedOnly] = useState(false);
  const [largest, setLargest] = useState(false), [page, setPage] = useState(0), [error, setError] = useState(false);
  const filtered = useMemo(() => {
    const term = query.trim().toLocaleLowerCase();
    const list = (result?.rows ?? []).filter(r => (!flaggedOnly || r.flagged) && r.id.toLocaleLowerCase().includes(term));
    return largest ? list.sort((a, b) => Math.abs(b.delta) - Math.abs(a.delta)) : list;
  }, [result, query, flaggedOnly, largest]);
  const pages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));

  function calculate() {
    setResult(null); setError(false); setPage(0);
    try {
      setResult(compareGravityCorrections(rows, options, target));
    } catch {
      setError(true);
    }
  }

  function download() {
    if (!result) return;
    const blob = new Blob([JSON.stringify({
      schema: "gravity-browser-correction-comparison-1",
      source, options, target: result.target,
      baseline: "gravity_disturbance", units: "mGal",
      delta: "corrected_minus_disturbance",
      uncertainty: "Target marginal SD; uncertainty of the difference is not estimated.",
      rows: result.rows,
    }, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob), a = document.createElement("a");
    a.href = url; a.download = "gravity-correction-comparison.json"; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }

  return <section data-testid="gravity-correction-comparison">
    <h2>{t("Compare corrections on these stations", "Comparar correcciones en estas estaciones")}</h2>
    <p>{t("Compare the gravity disturbance with a correction using the same observations and height reference. All stations are retained. Flags follow the selected correction's median absolute deviation rule.",
      "Compare la perturbación gravimétrica con una corrección usando las mismas observaciones y referencia de altura. Se conservan todas las estaciones. Las marcas siguen la regla de desviación absoluta mediana de la corrección seleccionada.")}</p>
    <div className="processing-controls">
      <label className="select-control"><span>{t("Correction to compare", "Corrección a comparar")}</span>
        <select className="select" value={target} onChange={e => {
          setTarget(e.target.value as GravityTarget); setResult(null); setError(false); setPage(0);
        }}>
          <option value="bouguer_disturbance">{t("Simple Bouguer", "Bouguer simple")}</option>
          {options.target === "terrain_adjusted_disturbance" &&
            <option value="terrain_adjusted_disturbance">{t("Terrain adjusted", "Ajustada por terreno")}</option>}
        </select>
      </label>
      <button className="btn" onClick={calculate}>{t("Compare corrections", "Comparar correcciones")}</button>
    </div>
    {error && <p role="alert">{t("The comparison could not be calculated. Check the correction inputs and assumptions.",
      "No se pudo calcular la comparación. Revise las entradas y los supuestos de corrección.")}</p>}
    {result && <>
      <p role="status">{result.rows.length} {t("stations", "estaciones")} · Δ {fmt(result.minDelta)}–{fmt(result.maxDelta)} mGal ·
        {" "}{result.flaggedCount} {t("flagged", "marcadas")}</p>
      <p>{t("Δ is corrected minus disturbance. The displayed SD belongs to the corrected value. Difference uncertainty is not estimated.",
        "Δ es el valor corregido menos la perturbación. La desviación estándar corresponde al valor corregido. No se estima la incertidumbre de la diferencia.")}</p>
      <div className="processing-controls">
        <label className="select-control"><span>{t("Find station", "Buscar estación")}</span>
          <input className="select" value={query} onChange={e => {setQuery(e.target.value); setPage(0);}}/>
        </label>
        <label><input type="checkbox" checked={flaggedOnly} onChange={e => {setFlaggedOnly(e.target.checked); setPage(0);}}/>
          {" "}{t("Flagged only", "Solo marcadas")}</label>
        <label><input type="checkbox" checked={largest} onChange={e => {setLargest(e.target.checked); setPage(0);}}/>
          {" "}{t("Largest absolute change first", "Mayor cambio absoluto primero")}</label>
      </div>
      <table><thead><tr>
        <th>{t("Station", "Estación")}</th><th>{t("Disturbance", "Perturbación")} [mGal]</th>
        <th>{t("Corrected", "Corregida")} [mGal]</th><th>Δ [mGal]</th><th>SD [mGal]</th>
        <th>QC</th>
      </tr></thead><tbody>{filtered.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE).map(r =>
        <tr key={r.id}><th scope="row">{r.id}</th><td>{fmt(r.disturbance)}</td><td>{fmt(r.corrected)}</td>
          <td>{fmt(r.delta)}</td><td>{fmt(r.sigma)}</td><td>{r.flagged ? t("Flagged", "Marcada") : "—"}</td></tr>
      )}</tbody></table>
      {!filtered.length && <p>{t("No matching stations.", "No hay estaciones coincidentes.")}</p>}
      <nav className="processing-actions" aria-label={t("Comparison pages", "Páginas de comparación")}>
        <button className="btn" disabled={page === 0} onClick={() => setPage(p => p - 1)}>{t("Previous", "Anterior")}</button>
        <span>{page + 1} / {pages}</span>
        <button className="btn" disabled={page + 1 >= pages} onClick={() => setPage(p => p + 1)}>{t("Next", "Siguiente")}</button>
      </nav>
      <button className="btn" onClick={download}>{t("Export all comparison results", "Exportar toda la comparación")}</button>
    </>}
  </section>;
}
