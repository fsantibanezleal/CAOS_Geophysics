import type { BrowserVelocityResult } from "../api/velocity-browser";

/** Physical acquisition geometry for the same rays used in the inverse. */
export function VelocityRayGeometry({ result, selected, onSelect, es }: {
  result: BrowserVelocityResult; selected: number; onSelect: (index: number) => void; es: boolean;
}) {
  const t = (en: string, sp: string) => es ? sp : en;
  const q = result.request, ray = q.rays_m[selected];
  if (!ray) return null;
  const [x0, z0, x1, z1] = ray;
  const path = q.rays_m.map(([a,b,c,d]) => `M${a} ${b}L${c} ${d}`).join("");
  const ticks = [0, 200, 400, 600, 800];
  const step = (direction: number) => onSelect((selected + direction + q.ray_ids.length) % q.ray_ids.length);
  return <figure className="scientific-figure">
    <figcaption>{t("First-arrival acquisition geometry", "Geometría de adquisición de primeras llegadas")}</figcaption>
    <svg viewBox="-75 -28 915 890" role="img" aria-label={t("Straight source–receiver paths in local metres", "Trayectos rectos fuente–receptor en metros locales")}
      style={{ width: "100%", maxHeight: "32rem", display: "block" }}>
      <rect x="0" y="0" width="800" height="800" fill="var(--color-surface)" stroke="var(--color-fg)" strokeOpacity=".6" strokeWidth="2" />
      {ticks.map(tick => <g key={tick} stroke="var(--color-fg)" strokeOpacity=".18" strokeWidth="1">
        <path d={`M${tick} 0V800M0 ${tick}H800`} />
        <text x={tick} y="832" textAnchor="middle" stroke="none" fill="var(--color-fg)" fontSize="23">{tick}</text>
        <text x="-12" y={tick + 7} textAnchor="end" stroke="none" fill="var(--color-fg)" fontSize="23">{tick}</text>
      </g>)}
      <path d={path} fill="none" stroke="var(--color-fg)" strokeOpacity=".16" strokeWidth="1.5" />
      <path d={`M${x0} ${z0}L${x1} ${z1}`} fill="none" stroke="var(--color-primary)" strokeWidth="5" />
      <circle cx={x0} cy={z0} r="9" fill="var(--color-primary)" />
      <rect x={x1-8} y={z1-8} width="16" height="16" fill="var(--color-surface)" stroke="var(--color-primary)" strokeWidth="4" />
      <text x="400" y="860" textAnchor="middle" fill="var(--color-fg)" fontSize="23">x [m]</text>
      <text transform="translate(-58 400) rotate(-90)" textAnchor="middle" fill="var(--color-fg)" fontSize="23">z [m]</text>
    </svg>
    <div className="processing-controls">
      <button className="btn" type="button" onClick={() => step(-1)}>{t("Previous ray", "Rayo anterior")}</button>
      <label className="select-control"><span>{t("Selected ray", "Rayo seleccionado")}</span>
        <select className="select" value={selected} onChange={e => onSelect(Number(e.target.value))}>
          {q.ray_ids.map((id, i) => <option key={id} value={i}>{id}</option>)}
        </select>
      </label>
      <button className="btn" type="button" onClick={() => step(1)}>{t("Next ray", "Rayo siguiente")}</button>
    </div>
    <p className="plot-note">{t("Source", "Fuente")} ({x0}, {z0}) m · {t("Receiver", "Receptor")} ({x1}, {z1}) m · {t("Length", "Longitud")} {Math.hypot(x1-x0,z1-z0).toFixed(2)} m · {t("Observed time", "Tiempo observado")} {q.times_s[selected].toPrecision(6)} s · σ {q.sigma_s[selected].toPrecision(4)} s</p>
  </figure>;
}
