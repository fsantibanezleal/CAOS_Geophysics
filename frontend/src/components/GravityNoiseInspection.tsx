import { useEffect, useRef, useState } from "react";
import { parseGravityNoiseView, type GravityNoiseView } from "../api/gravity-noise-view";
import { formatNumber } from "../lib/number-format";

/** Inspect a locally exported native refit packet against the selected calibration. */
export function GravityNoiseInspection({ calibrationHash, es }: { calibrationHash: string; es: boolean }) {
  const t = (en: string, sp: string) => es ? sp : en;
  const [packet, setPacket] = useState<GravityNoiseView | null>(null);
  const [error, setError] = useState("");
  const [cell, setCell] = useState(0);
  const generation = useRef(0);
  useEffect(() => {
    generation.current++;
    setPacket(null); setError(""); setCell(0);
    return () => { generation.current++; };
  }, [calibrationHash]);
  const open = async (file?: File) => {
    const current = ++generation.current;
    setPacket(null); setError(""); setCell(0);
    if (!file) return;
    try {
      if (file.size > 4 * 1024 ** 2) throw new Error(t("File exceeds 4 MiB", "Archivo supera 4 MiB"));
      const parsed = parseGravityNoiseView(JSON.parse(await file.text()), calibrationHash);
      if (current === generation.current) setPacket(parsed);
    } catch (e) { if (current === generation.current) setError(e instanceof Error ? e.message : String(e)); }
  };
  const fmt = (x: number) => formatNumber(x, es ? "es-CL" : "en-US", { maximumSignificantDigits: 6 });
  const q = packet?.quantiles_successful_only;
  const bounds = packet?.active_cell_bounds_m ?? [];
  const levels = [...new Set(bounds.map(b => (b[4] + b[5]) / 2))].sort((a, b) => a - b);
  const level = bounds[cell] ? (bounds[cell][4] + bounds[cell][5]) / 2 : null;
  const xmin = Math.min(...bounds.map(b => b[0])), xmax = Math.max(...bounds.map(b => b[1]));
  const ymin = Math.min(...bounds.map(b => b[2])), ymax = Math.max(...bounds.map(b => b[3]));
  const spread = q ? q.p95.map((v, i) => v - q.p05[i]) : [];
  const maxSpread = Math.max(0, ...spread);
  return <section>
    <h2>{t("Conditional noise refits", "Reajustes de ruido condicional")}</h2>
    <p>{t("Open the inspection JSON exported from the matching native calibration and refit archives. The packet is checked for consistency in this browser. Its scientific verification occurs in the native inspection command.",
      "Abra el JSON exportado de los archivos nativos de calibración y reajustes correspondientes. El navegador comprueba su consistencia. La verificación científica se realiza con el comando nativo.")}</p>
    <label className="select-control"><span>{t("Inspection JSON", "JSON de inspección")}</span>
      <input type="file" accept=".json,application/json" onChange={e => void open(e.target.files?.[0])} /></label>
    {error && <p role="alert">{error}</p>}
    {packet && <>
      <p>{t("Converged fits", "Ajustes convergentes")}: {packet.successful_count}/32 · {t("Seed", "Semilla")}: {packet.seed} · β {fmt(packet.beta_candidate)}</p>
      <p>{t("Quantiles use converged fits only. They condition on fixed geometry, noise and recipe. They do not establish posterior or field coverage.",
        "Los cuantiles usan solo ajustes convergentes. Son condicionales a geometría, ruido y receta fijos. No establecen cobertura posterior ni de campo.")}</p>
      {q && <><label className="select-control"><span>{t("Elevation [m]", "Elevación [m]")}</span>
        <select className="select" value={level ?? ""} onChange={e => {
          const next = Number(e.target.value);
          const index = bounds.findIndex(b => (b[4] + b[5]) / 2 === next);
          if (index >= 0) setCell(index);
        }}>{levels.map(z => <option key={z} value={z}>{fmt(z)}</option>)}</select></label>
        <svg viewBox="0 0 520 320" role="img" aria-label={t("XY slice of conditional density interquantile width", "Corte XY del ancho intercuantílico de densidad condicional")}>
          <path d="M55 20V275H500" fill="none" stroke="currentColor" />
          {bounds.map((b, i) => {
            if ((b[4] + b[5]) / 2 !== level) return null;
            const x = 55 + 445 * (b[0] - xmin) / (xmax - xmin);
            const y = 275 - 250 * (b[3] - ymin) / (ymax - ymin);
            return <rect key={i} x={x} y={y} width={445 * (b[1] - b[0]) / (xmax - xmin)}
              height={250 * (b[3] - b[2]) / (ymax - ymin)}
              fill="currentColor" fillOpacity={0.08 + 0.8 * spread[i] / (maxSpread || 1)}
              stroke="currentColor" strokeWidth={i === cell ? 3 : 0.5}
              onClick={() => setCell(i)}>
              <title>{i} · {fmt(spread[i])} kg/m³</title>
            </rect>;
          })}
          <text x="230" y="305">E [m]</text><text x="15" y="40">N [m]</text>
        </svg>
        <p>{t("Opacity represents p95 − p05 across converged refits", "La opacidad representa p95 − p05 entre reajustes convergentes")} · {fmt(maxSpread)} kg/m³ {t("maximum across cells", "máximo entre celdas")}</p>
        <label className="select-control"><span>{t("Physical cell", "Celda física")}</span>
        <select className="select" value={cell} onChange={e => setCell(Number(e.target.value))}>
          {packet.active_cell_bounds_m.map((_, i) => <option key={i} value={i}>{i}</option>)}
        </select></label>
        <p>E [{packet.active_cell_bounds_m[cell].slice(0, 2).map(fmt).join(", ")}] m · N [{packet.active_cell_bounds_m[cell].slice(2, 4).map(fmt).join(", ")}] m · Z [{packet.active_cell_bounds_m[cell].slice(4, 6).map(fmt).join(", ")}] m</p>
        <svg viewBox="0 0 500 85" role="img" aria-label={t("Density quantiles in kg/m³", "Cuantiles de densidad en kg/m³")}>
          <path d="M30 38H470" stroke="currentColor" opacity=".3" />
          <path d="M30 38H470" stroke="currentColor" strokeWidth="5" />
          <circle cx={q.p95[cell] === q.p05[cell] ? 250 : 30 + 440 * (q.p50[cell] - q.p05[cell]) / (q.p95[cell] - q.p05[cell])} cy="38" r="7" fill="currentColor" />
          <text x="30" y="72" fontSize="13">{fmt(q.p05[cell])}</text>
          <text x="250" y="16" textAnchor="middle" fontSize="13">{fmt(q.p50[cell])} kg/m³</text>
          <text x="470" y="72" textAnchor="end" fontSize="13">{fmt(q.p95[cell])}</text>
        </svg></>}
      <details><summary>{t("All 32 fit verdicts", "Los 32 veredictos")}</summary>
        <ol>{packet.fits.map(f => <li key={f.index}>{f.status} · {f.reason}</li>)}</ol></details>
      <p><code>{packet.refits_sha256}</code></p>
    </>}
  </section>;
}
