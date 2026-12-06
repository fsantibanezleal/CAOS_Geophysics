import { useEffect, useMemo, useRef, useState } from "react";
import type { MagneticLocalResult } from "../api/magnetic-local";
import { color } from "../science";

export type MagneticSurveySample = MagneticLocalResult["survey_samples"][number];
export type MagneticSurveyLine = { key: string; role: "flight" | "tie"; samples: MagneticSurveySample[] };

export function buildMagneticSurveyLines(samples: MagneticSurveySample[]): MagneticSurveyLine[] {
  const lines = new Map<string, MagneticSurveyLine>();
  for (const sample of samples) {
    if (!Number.isSafeInteger(sample.row) || sample.row < 0 || !sample.line_id ||
        !["flight", "tie"].includes(sample.role) ||
        ![sample.sample_order, sample.easting_m, sample.northing_m, sample.value, sample.sensor_height_m].every(Number.isFinite))
      throw new Error("M03 measured survey sample has invalid identity or physical values.");
    const key = JSON.stringify([sample.role, sample.line_id]);
    let line = lines.get(key);
    if (!line) { line = { key, role: sample.role, samples: [] }; lines.set(key, line); }
    line.samples.push(sample);
  }
  return [...lines.values()].map(line => {
    line.samples.sort((a, b) => a.sample_order - b.sample_order || a.row - b.row);
    if (line.samples.some((sample, i) => i > 0 && sample.sample_order === line.samples[i - 1].sample_order))
      throw new Error(`M03 line ${line.samples[0].line_id} has duplicate acquisition order.`);
    return line;
  }).sort((a, b) => a.role.localeCompare(b.role) || a.samples[0].line_id.localeCompare(b.samples[0].line_id));
}

export function measuredLineProfile(line: MagneticSurveyLine) {
  let distance = 0;
  return line.samples.map((sample, index) => {
    if (index) {
      const previous = line.samples[index - 1];
      distance += Math.hypot(sample.easting_m - previous.easting_m, sample.northing_m - previous.northing_m);
    }
    return { row: sample.row, sample_order: sample.sample_order, distance_m: distance,
      value: sample.value, height_m: sample.sensor_height_m };
  });
}

function format(value: number, es: boolean, digits = 3) {
  return new Intl.NumberFormat(es ? "es-CL" : "en-US", { maximumSignificantDigits: digits }).format(value);
}

export function MagneticSurveyGeometry({ samples, crs, unit, es }: {
  samples: MagneticSurveySample[]; crs: string; unit: string; es: boolean;
}) {
  const t = (en: string, sp: string) => es ? sp : en;
  const lines = useMemo(() => buildMagneticSurveyLines(samples), [samples]);
  const [lineKey, setLineKey] = useState(() => lines.find(line => line.role === "flight")?.key ?? lines[0]?.key ?? "");
  const [sampleIndex, setSampleIndex] = useState(0), [playing, setPlaying] = useState(false);
  const mapRef = useRef<SVGSVGElement>(null), profileRef = useRef<SVGSVGElement>(null);
  const [mapPixelWidth, setMapPixelWidth] = useState(940), [profilePixelWidth, setProfilePixelWidth] = useState(940);
  const [reducedMotion, setReducedMotion] = useState(() => typeof window !== "undefined" && (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false));
  useEffect(() => {
    const query = window.matchMedia?.("(prefers-reduced-motion: reduce)");
    if (!query) return;
    const update = () => setReducedMotion(query.matches);
    query.addEventListener?.("change", update);
    return () => query.removeEventListener?.("change", update);
  }, []);
  useEffect(() => {
    const observe = (element: SVGSVGElement | null, setWidth: (width: number) => void) => {
      if (!element || typeof ResizeObserver === "undefined") return () => undefined;
      const update = () => {
        const width = element.getBoundingClientRect().width;
        if (width > 0) setWidth(width);
      };
      const observer = new ResizeObserver(update);
      observer.observe(element);
      update();
      return () => observer.disconnect();
    };
    const stopMap = observe(mapRef.current, setMapPixelWidth);
    const stopProfile = observe(profileRef.current, setProfilePixelWidth);
    return () => { stopMap(); stopProfile(); };
  }, []);
  const selectedLine = lines.find(line => line.key === lineKey) ?? lines[0];
  const profile = useMemo(() => selectedLine ? measuredLineProfile(selectedLine) : [], [selectedLine]);
  const current = selectedLine?.samples[Math.min(sampleIndex, Math.max(0, (selectedLine?.samples.length ?? 1) - 1))];
  useEffect(() => { setSampleIndex(0); setPlaying(false); }, [lineKey]);
  useEffect(() => {
    if (!playing || reducedMotion || !selectedLine) return;
    const timer = window.setInterval(() => setSampleIndex(index => {
      if (index + 1 >= selectedLine.samples.length) { setPlaying(false); return index; }
      return index + 1;
    }), 140);
    return () => window.clearInterval(timer);
  }, [playing, reducedMotion, selectedLine]);
  if (!selectedLine || !current) return null;

  const xmin = Math.min(...samples.map(sample => sample.easting_m)), xmax = Math.max(...samples.map(sample => sample.easting_m));
  const ymin = Math.min(...samples.map(sample => sample.northing_m)), ymax = Math.max(...samples.map(sample => sample.northing_m));
  const xspan = Math.max(1e-9, xmax - xmin), yspan = Math.max(1e-9, ymax - ymin);
  const width = 940, left = 76, right = 24, top = 30, bottom = 66;
  const height = Math.max(320, Math.min(1200, top + bottom + (width - left - right) * yspan / xspan));
  const scale = Math.min((width - left - right) / xspan, (height - top - bottom) / yspan);
  const plotWidth = xspan * scale, plotHeight = yspan * scale;
  const offsetX = left + ((width - left - right) - plotWidth) / 2;
  const offsetY = top + ((height - top - bottom) - plotHeight) / 2;
  const point = (sample: MagneticSurveySample) => [offsetX + (sample.easting_m - xmin) * scale, height - bottom - offsetY + top - (sample.northing_m - ymin) * scale] as const;
  const values = samples.map(sample => sample.value), low = Math.min(...values), high = Math.max(...values);
  const profileDistance = Math.max(1e-9, profile.at(-1)?.distance_m ?? 0);
  const profileLow = Math.min(...profile.map(item => item.value)), profileHigh = Math.max(...profile.map(item => item.value));
  const valueRange = Math.max(1e-12, profileHigh - profileLow), pLeft = 76, pRight = 22, pTop = 26, pBottom = 52, pWidth = 940, pHeight = 270;
  const px = (distance: number) => pLeft + distance / profileDistance * (pWidth - pLeft - pRight);
  const py = (value: number) => pTop + (profileHigh - value) / valueRange * (pHeight - pTop - pBottom);
  const profilePath = profile.map((item, index) => `${index ? "L" : "M"}${px(item.distance_m).toFixed(2)},${py(item.value).toFixed(2)}`).join(" ");
  const selectedProfile = profile[Math.min(sampleIndex, profile.length - 1)];
  const mapLabelSize = Math.max(11, Math.min(44, width / Math.max(1, mapPixelWidth) * 11));
  const profileLabelSize = Math.max(11, Math.min(44, pWidth / Math.max(1, profilePixelWidth) * 11));
  const showAllLineLabels = mapPixelWidth >= 600;
  const stride = Math.max(1, Math.ceil(selectedLine.samples.length / 500));
  const ramp = `linear-gradient(90deg,${Array.from({ length: 9 }, (_, i) => color(low + (i * (high - low)) / 8, [low, high], "field")).join(",")})`;

  return <section className="project-note" data-testid="magnetic-survey-geometry">
    <h2>{t("Measured survey geometry and line profile", "Geometría medida del levantamiento y perfil por línea")}</h2>
    <p>{t("Every trace follows the supplied projected coordinates in metres; the profile uses cumulative distance along the recorded sample order. No path is reconstructed from line extents.", "Cada trayectoria sigue las coordenadas proyectadas entregadas en metros; el perfil usa distancia acumulada según el orden de muestras registrado. No se reconstruye ninguna trayectoria desde sus extensiones.")} · {crs}</p>
    <label className="select-control"><span>{t("Recorded acquisition line", "Línea de adquisición registrada")}</span><select className="select" value={selectedLine.key} onChange={event => { setLineKey(event.target.value); setSampleIndex(0); }}>
      {lines.map(line => <option key={line.key} value={line.key}>{line.role === "flight" ? t("Flight", "Vuelo") : t("Tie", "Amarre")} · {line.samples[0].line_id} · n={line.samples.length}</option>)}
    </select></label>
    <div className="scale-legend"><span>{format(low,es)}</span><i style={{ background: ramp }}/><span>{format(high,es)} {unit}</span></div>
    <svg ref={mapRef} viewBox={`0 0 ${width} ${height}`} role="img" aria-label={t("Survey map with original measured flight and tie line coordinates", "Mapa con coordenadas originales medidas de líneas de vuelo y amarre")} data-testid="magnetic-measured-map">
      <path d={`M${left},${height-bottom}H${width-right} M${left},${height-bottom}V${top}`} fill="none" stroke="currentColor" strokeOpacity=".45"/>
      {lines.map(line => {
        const coords = line.samples.map(sample => point(sample).map(value => value.toFixed(2)).join(",")).join(" ");
        const selected = line.key === selectedLine.key;
        return <g key={line.key}><polyline points={coords} fill="none" stroke={line.role === "tie" ? "var(--color-fg-subtle)" : "var(--color-accent)"} strokeWidth={selected ? 3.5 : 1.3} strokeDasharray={line.role === "tie" ? "7 5" : undefined} opacity={selected ? 1 : .45}/><title>{`${line.samples[0].line_id} · ${line.role} · ${line.samples.length} ${t("original samples", "muestras originales")}`}</title></g>;
      })}
      {selectedLine.samples.filter((_, index) => index % stride === 0).map(sample => { const [x,y] = point(sample); return <circle key={sample.row} cx={x} cy={y} r="2.4" fill={color(sample.value, [low, high], "field")} fillOpacity=".9"><title>{`${t("Original row", "Fila original")} ${sample.row + 1} · ${sample.line_id} · ${sample.easting_m} E, ${sample.northing_m} N m · ${sample.value} ${unit} · ${sample.sensor_height_m} m`}</title></circle>; })}
      {lines.filter(line => showAllLineLabels || line.key === selectedLine.key).map(line => { const first = line.samples[0], [x,y] = point(line.samples[Math.floor(line.samples.length/2)]); return <text key={`label-${line.key}`} x={x+5} y={y-5} fontSize={mapLabelSize} fill="currentColor" fillOpacity={line.key===selectedLine.key?1:.6}>{first.line_id}</text>; })}
      {point(current) && <g data-testid="magnetic-selected-sample"><circle cx={point(current)[0]} cy={point(current)[1]} r="8" fill="var(--color-surface)" stroke="var(--color-fg)" strokeWidth="2.5"/><circle cx={point(current)[0]} cy={point(current)[1]} r="3" fill="var(--color-accent)"/></g>}
      <text x={(left+width-right)/2} y={height-20} fontSize={mapLabelSize} textAnchor="middle">{t("Easting [m]", "Este [m]")}</text><text x="17" y={(top+height-bottom)/2} fontSize={mapLabelSize} transform={`rotate(-90 17 ${(top+height-bottom)/2})`} textAnchor="middle">{t("Northing [m]", "Norte [m]")}</text>
    </svg>
    <div className="processing-view-controls">
      <button className="btn" disabled={sampleIndex===0} onClick={() => setSampleIndex(index => Math.max(0,index-1))}>{t("Previous sample", "Muestra anterior")}</button>
      <button className="btn" disabled={sampleIndex===selectedLine.samples.length-1 || reducedMotion} aria-pressed={playing} onClick={() => setPlaying(value => !value)}>{playing ? t("Pause recorded path", "Pausar recorrido registrado") : t("Play recorded path", "Reproducir recorrido registrado")}</button>
      <button className="btn" disabled={sampleIndex===selectedLine.samples.length-1} onClick={() => setSampleIndex(index => Math.min(selectedLine.samples.length-1,index+1))}>{t("Next sample", "Muestra siguiente")}</button>
    </div>
    <label className="select-control"><span>{t("Original sample along selected line", "Muestra original en la línea seleccionada")}</span><input type="range" min="0" max={selectedLine.samples.length-1} step="1" value={sampleIndex} onChange={event => { setPlaying(false); setSampleIndex(Number(event.target.value)); }}/></label>
    <output className="processing-station-readout" data-testid="magnetic-survey-readout">{current.line_id} · {current.role} · {t("source row", "fila fuente")} {current.row+1} · {t("sample order", "orden")} {format(current.sample_order,es)} · E {format(current.easting_m,es)} m · N {format(current.northing_m,es)} m · {current.value} {unit} · {t("sensor height", "altura del sensor")} {current.sensor_height_m} m · {t("distance", "distancia")} {format(selectedProfile.distance_m,es)} m</output>
    <h3>{t("Recorded values along this line", "Valores registrados en esta línea")}</h3>
    <svg ref={profileRef} viewBox={`0 0 ${pWidth} ${pHeight}`} role="img" aria-label={t("Measured magnetic field versus cumulative line distance", "Campo magnético medido versus distancia acumulada de línea")} data-testid="magnetic-line-profile">
      <path d={`M${pLeft},${pTop}V${pHeight-pBottom}H${pWidth-pRight}`} fill="none" stroke="currentColor" strokeOpacity=".45"/><path d={profilePath} fill="none" stroke="var(--color-accent)" strokeWidth="2"/>
      <path d={`M${px(selectedProfile.distance_m)},${pTop}V${pHeight-pBottom}`} stroke="var(--color-fg-subtle)" strokeDasharray="4 4"/>
      <circle cx={px(selectedProfile.distance_m)} cy={py(selectedProfile.value)} r="5" fill="var(--color-accent)" stroke="var(--color-surface)" strokeWidth="2"/>
      <text x={(pLeft+pWidth-pRight)/2} y={pHeight-10} fontSize={profileLabelSize} textAnchor="middle">{t("Cumulative along-line distance [m]", "Distancia acumulada a lo largo de la línea [m]")}</text><text x="17" y={(pTop+pHeight-pBottom)/2} fontSize={profileLabelSize} transform={`rotate(-90 17 ${(pTop+pHeight-pBottom)/2})`} textAnchor="middle">{`${t("Measured field", "Campo medido")} [${unit}]`}</text>
      <text x={pLeft} y={pTop+12} fontSize={profileLabelSize}>{format(profileHigh,es)} {unit}</text><text x={pLeft} y={pHeight-pBottom-4} fontSize={profileLabelSize}>{format(profileLow,es)} {unit}</text>
    </svg>
    <p>{t("Map line width and dot thinning are display-only. The highlighted sample, readout, profile cursor and exported source row refer to the exact original record. Tie lines are shown dashed and are not used to fit the flight-line interpolation.", "El grosor de líneas y la reducción de puntos del mapa son solo visuales. La muestra resaltada, lectura, cursor del perfil y fila exportada se refieren al registro original exacto. Las líneas de amarre se muestran discontinuas y no ajustan la interpolación de líneas de vuelo.")}</p>
    {reducedMotion && <p>{t("Reduced-motion preference is active; use the sample controls manually.", "La preferencia de movimiento reducido está activa; avance con controles manuales.")}</p>}
  </section>;
}
