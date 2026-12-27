import { useEffect, useMemo, useState } from "react";
import { appBase, color } from "../science";
import { gunzipSync } from "fflate";

type Sample = [number, number, number, number, number];
type Profile = { id: string; count: number; samples: Sample[] };
type Flight = { id: string; rows: number; profiles: Profile[]; max_abs_tmi_closure_nT: number;
  full: { path: string; bytes: number; sha256: string; uncompressed_bytes: number } };
type Survey = { schema: string; source: { citation: string; metadata_url: string }; flights: Flight[];
  repeat_by_nominal_height_m: Record<string, Record<string, { pairs: number; mean_difference_nT: number | null; rms_difference_nT: number | null }>> };
const pin = "374387fa6eef5b9964b23d2714626397aac5c94b19244d66ce1ad851cb484246";
export function BoulderUasWorkbench({ es, onCurated }: { es: boolean; onCurated: () => void }) {
  const t = (en: string, sp: string) => es ? sp : en;
  const [data, setData] = useState<Survey | null>(null), [error, setError] = useState("");
  const [flightId, setFlight] = useState("F25a"), [lineId, setLine] = useState("L20");
  const [full, setFull] = useState<{ id: string; profiles: Record<string, Sample[]> } | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    void (async () => {
      try {
        const response = await fetch(`${appBase}data/field/boulder-uas/browser.json`, { signal: controller.signal });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const bytes = await response.arrayBuffer();
        if (bytes.byteLength !== 506081) throw new Error("Boulder source size mismatch");
        const hash = [...new Uint8Array(await crypto.subtle.digest("SHA-256", bytes))].map(v => v.toString(16).padStart(2, "0")).join("");
        if (hash !== pin) throw new Error("Boulder source digest mismatch");
        const result = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes)) as Survey;
        if (result.schema !== "m04-boulder-uas-browser-1" || result.flights.length !== 4) throw new Error("Boulder source schema mismatch");
        if (!controller.signal.aborted) setData(result);
      } catch (reason) { if (!controller.signal.aborted) setError(String(reason)); }
    })();
    return () => controller.abort();
  }, []);
  const flight = data?.flights.find(f => f.id === flightId) ?? data?.flights[0];
  const line = flight?.profiles.find(p => p.id === lineId) ?? flight?.profiles[0];
  useEffect(() => {
    if (!flight) return;
    const controller = new AbortController();
    void (async () => {
      try {
        const ref = flight.full;
        const response = await fetch(`${appBase}data/field/boulder-uas/${ref.path}`, { signal: controller.signal });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const bytes = new Uint8Array(await response.arrayBuffer());
        if (bytes.length !== ref.bytes || bytes.length > 400000 || ref.uncompressed_bytes > 8_000_000) throw new Error("Flight size mismatch");
        const hash = [...new Uint8Array(await crypto.subtle.digest("SHA-256", bytes))].map(v => v.toString(16).padStart(2, "0")).join("");
        if (hash !== ref.sha256) throw new Error("Flight digest mismatch");
        const decoded = gunzipSync(bytes);
        if (decoded.length !== ref.uncompressed_bytes) throw new Error("Flight expanded size mismatch");
        const payload = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(decoded));
        if (payload.schema !== "m04-boulder-uas-flight-1" || Object.values(payload.profiles as Record<string, Sample[]>).reduce((n, rows) => n + rows.length, 0) !== flight.rows) throw new Error("Flight inventory mismatch");
        if (!controller.signal.aborted) setFull({ id: flight.id, profiles: payload.profiles });
      } catch (reason) { if (!controller.signal.aborted) setError(String(reason)); }
    })();
    return () => controller.abort();
  }, [flight]);
  const lineSamples = full?.id === flight?.id ? full?.profiles[line?.id ?? ""] ?? [] : [];
  const bounds = useMemo(() => {
    const samples = data?.flights.flatMap(f => f.profiles.flatMap(p => p.samples)) ?? [];
    if (!samples.length) return [0, 1, 0, 1, 0, 1];
    const xs = samples.map(p => p[1]), ys = samples.map(p => p[2]), vs = samples.map(p => p[4]);
    return [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys), Math.min(...vs), Math.max(...vs)];
  }, [data]);
  const px = (x: number) => 65 + 610*(x-bounds[0])/(bounds[1]-bounds[0] || 1);
  const py = (y: number) => 365 - 325*(y-bounds[2])/(bounds[3]-bounds[2] || 1);
  const repeat = data?.repeat_by_nominal_height_m[flightId.includes("25") ? "25" : "40"]?.[line?.id ?? ""];
  return <div className="page-body wide workbench processing-workbench"><aside className="instrument-sidebar processing-sidebar">
    <button className="btn" onClick={onCurated}>{t("Return to experiments", "Volver a experimentos")}</button>
    <div className="instrument-brand"><span className="small-caps">USGS · BOULDER</span><h1>{t("UAS magnetic repeat survey", "Levantamiento magnético UAS repetido")}</h1></div>
    {data && flight && line && <div className="processing-controls">
      <label className="select-control"><span>{t("Flight", "Vuelo")}</span><select className="select" value={flight.id} onChange={e => setFlight(e.target.value)}>{data.flights.map(f => <option key={f.id}>{f.id}</option>)}</select></label>
      <label className="select-control"><span>{t("Original line", "Línea original")}</span><select className="select" value={line.id} onChange={e => setLine(e.target.value)}>{flight.profiles.map(p => <option key={p.id}>{p.id}</option>)}</select></label>
    </div>}
  </aside><main className="instrument-main processing-main">
    {error && <p role="alert">{error}</p>}{!data && !error && <p role="status">{t("Loading source…", "Cargando fuente…")}</p>}
    {data && flight && line && <><header className="processing-status"><strong>{flight.id} · {line.id}</strong><span>{flight.rows.toLocaleString()} {t("original rows", "filas originales")}</span></header>
      <section className="project-note"><h2>{t("Flight geometry and corrected total field", "Geometría de vuelo y campo total corregido")}</h2>
        <svg viewBox="0 0 720 425" role="img" aria-label={t("UTM flight lines colored by TMI", "Líneas UTM coloreadas por TMI")} style={{width:"100%",background:"var(--color-surface-2)"}}>
          {flight.profiles.map(p => <g key={p.id} opacity={p.id === line.id ? 1 : .6}>
            {p.samples.map(s => <circle key={s[0]} cx={px(s[1])} cy={py(s[2])} r={p.id === line.id ? 3 : 1.8} fill={color(s[4], [bounds[4],bounds[5]], "field")}><title>{`${p.id} · ${s[4].toFixed(3)} nT`}</title></circle>)}
          </g>)}<text x="370" y="404" textAnchor="middle">UTM 13N · E [m]</text><text x="20" y="205" transform="rotate(-90 20 205)" textAnchor="middle">UTM 13N · N [m]</text>
        </svg><p className="plot-note">{t("TMI is the source’s diurnally corrected total field, in nT. The map displays up to 100 original samples per line. Statistics use all rows.", "TMI es el campo total corregido por variación diurna, en nT. El mapa muestra hasta 100 muestras originales por línea. Las estadísticas usan todas las filas.")}</p>
      </section>
      <section className="project-note"><h2>{t("Selected line profile", "Perfil de línea seleccionado")}</h2>
        {lineSamples.length > 0 && (() => { const samples = lineSamples, values = samples.map(s => s[4]), lo = Math.min(...values), hi = Math.max(...values);
          return <svg viewBox="0 0 720 300" role="img" aria-label={t("TMI along original sample order", "TMI en orden original de muestras")} style={{width:"100%",background:"var(--color-surface-2)"}}>
            <path d="M70 20 V250 H690" fill="none" stroke="var(--color-border)"/>
            <polyline points={samples.map((s,i) => `${70+620*i/Math.max(1,samples.length-1)},${250-220*(s[4]-lo)/(hi-lo || 1)}`).join(" ")} stroke="var(--color-accent)" strokeWidth="2" fill="none"/>
            <text x="70" y="18">{hi.toFixed(2)} nT</text><text x="70" y="269">{lo.toFixed(2)} nT</text><text x="390" y="293" textAnchor="middle">{t("Original samples in acquisition order", "Muestras originales en orden de adquisición")}</text>
          </svg>; })()}
        {!lineSamples.length && !error && <p role="status">{t("Loading full-resolution flight…", "Cargando vuelo a resolución completa…")}</p>}
        <p>{line.count} {t("original samples", "muestras originales")} · {t("Matched repeat pairs", "Pares repetidos coincidentes")} {repeat?.pairs ?? 0} · RMS {repeat?.rms_difference_nT?.toFixed(3) ?? "–"} nT</p>
        <p className="plot-note">{t("Repeat pairs use mutual nearest locations within 1 m horizontally and 2 m vertically. Differences include positioning and temporal effects. They are not independent noise estimates. No susceptibility inversion is admitted from this source alone.", "Los pares usan vecinos mutuos a menos de 1 m horizontal y 2 m vertical. Las diferencias incluyen efectos de posición y tiempo. No son estimaciones independientes de ruido. Esta fuente por sí sola no admite inversión de susceptibilidad.")}</p>
      </section><p><a href={data.source.metadata_url} target="_blank" rel="noreferrer">{data.source.citation}</a></p>
    </>}
  </main></div>;
}
