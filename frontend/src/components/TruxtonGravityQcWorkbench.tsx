import { useEffect, useMemo, useState } from "react";
import { appBase, color } from "../science";
import { loadTruxtonQc, plotExtent, TRUXTON_QC_PATH, type TruxtonQc } from "../api/truxton-gravity-qc";
import { stationMeanSigma } from "../lib/truxton-uncertainty";

type Quantity = "cba_mgal" | "station_gravity_sd_mgal" | "navd88_height_m" | "cba_closure_mgal";
type Point = { x: number; y: number; value: number; name: string };

function StationPlot({ points, selected, select, xLabel, yLabel, label, equalScale, fmt }: {
  points: Point[]; selected: number; select: (i: number) => void; xLabel: string; yLabel: string;
  label: string; equalScale?: boolean; fmt: (n: number, digits?: number) => string;
}) {
  let [xmin, xmax] = plotExtent(points.map(p => p.x)), [ymin, ymax] = plotExtent(points.map(p => p.y));
  const left = 94, top = 24, width = 604, height = 310;
  if (equalScale) {
    const scale = Math.max((xmax - xmin) / width, (ymax - ymin) / height);
    const xc = (xmin + xmax) / 2, yc = (ymin + ymax) / 2;
    xmin = xc - scale * width / 2; xmax = xc + scale * width / 2;
    ymin = yc - scale * height / 2; ymax = yc + scale * height / 2;
  }
  const x = (v: number) => left + width * (v - xmin) / (xmax - xmin);
  const y = (v: number) => top + height - height * (v - ymin) / (ymax - ymin);
  const [lo, hi] = plotExtent(points.map(p => p.value));
  return <svg viewBox="0 0 760 405" role="img" aria-label={label}
    style={{ width: "100%", background: "var(--color-surface-2)" }}>
    <path d={`M${left} ${top} V${top + height} H${left + width}`} fill="none" stroke="currentColor" />
    {[0, .25, .5, .75, 1].map(f => <g key={f} fontSize="12" fill="currentColor">
      <text x={x(xmin + f * (xmax - xmin))} y="352" textAnchor="middle">{fmt(xmin + f * (xmax - xmin), 2)}</text>
      <text x="86" y={y(ymin + f * (ymax - ymin)) + 4} textAnchor="end">{fmt(ymin + f * (ymax - ymin), 2)}</text>
    </g>)}
    {points.map((p, i) => <circle key={p.name} cx={x(p.x)} cy={y(p.y)} r={selected === i ? 7 : 4}
      fill={color(p.value, [lo, hi], "field")} stroke={selected === i ? "currentColor" : "none"}
      strokeWidth={selected === i ? 2 : 0} onClick={() => select(i)} style={{ cursor: "pointer" }}>
      <title>{p.name} · {fmt(p.x, 3)}, {fmt(p.y, 3)}</title>
    </circle>)}
    <text x="396" y="390" textAnchor="middle" fill="currentColor">{xLabel}</text>
    <text x="19" y="180" transform="rotate(-90 19 180)" textAnchor="middle" fill="currentColor">{yLabel}</text>
  </svg>;
}

export function TruxtonGravityQcWorkbench({ es, onCurated }: { es: boolean; onCurated: () => void }) {
  const t = (en: string, sp: string) => es ? sp : en;
  const fmt = (v: number, digits = 3) => v.toLocaleString(es ? "es-CL" : "en-US", { maximumFractionDigits: digits });
  const [data, setData] = useState<TruxtonQc | null>(null);
  const [error, setError] = useState(false);
  const [selected, setSelected] = useState(0);
  const [quantity, setQuantity] = useState<Quantity>("cba_mgal");
  const [rho, setRho] = useState(0.1);
  useEffect(() => {
    const abort = new AbortController();
    void loadTruxtonQc(appBase + TRUXTON_QC_PATH, abort.signal)
      .then(v => { if (!abort.signal.aborted) setData(v); })
      .catch(() => { if (!abort.signal.aborted) setError(true); });
    return () => abort.abort();
  }, []);
  const names: Record<Quantity, string> = {
    cba_mgal: t("Complete Bouguer anomaly [mGal]", "Anomalía Bouguer completa [mGal]"),
    station_gravity_sd_mgal: t("Station gravity SD [mGal]", "Desviación estándar de gravedad [mGal]"),
    navd88_height_m: t("NAVD88 elevation [m]", "Elevación NAVD88 [m]"),
    cba_closure_mgal: t("CBA rounding closure [mGal]", "Cierre CBA por redondeo [mGal]"),
  };
  const plots = useMemo(() => data ? {
    map: data.stations.map(r => ({ x: r.enu_e_m / 1000, y: r.enu_n_m / 1000, value: r[quantity], name: r.station })),
    anomaly: data.stations.map(r => ({ x: r.navd88_height_m, y: r.cba_mgal, value: r.cba_mgal, name: r.station })),
    sd: data.stations.map(r => ({ x: r.source_index, y: r.station_gravity_sd_mgal, value: r.station_gravity_sd_mgal, name: r.station })),
  } : null, [data, quantity]);
  const row = data?.stations[selected];
  return <div className="page-body wide workbench processing-workbench">
    <aside className="instrument-sidebar processing-sidebar">
      <nav className="processing-actions"><button className="btn" onClick={onCurated}>{t("Return to experiments", "Volver a experimentos")}</button></nav>
      <div className="instrument-brand"><span className="instrument-kicker">M02 · USGS</span>
        <h1>{t("Truxton gravity field QC", "Control gravimétrico de Truxton")}</h1>
        <p>{t("Inspect published station reductions and their physical references.", "Inspeccione las reducciones publicadas y sus referencias físicas.")}</p></div>
      <label className="select-control"><span>{t("Map quantity", "Magnitud del mapa")}</span>
        <select className="select" value={quantity} onChange={e => setQuantity(e.target.value as Quantity)}>
          {Object.entries(names).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select></label>
      {data && <label className="select-control"><span>{t("Station", "Estación")}</span>
        <select className="select" value={selected} onChange={e => setSelected(Number(e.target.value))}>
          {data.stations.map((r, i) => <option key={r.station} value={i}>{r.station}</option>)}
        </select></label>}
      <p className="project-note"><a href="https://doi.org/10.5066/P9ONSNAH">USGS · CC0 1.0</a></p>
    </aside>
    <main className="instrument-main processing-main">
      {error && <p role="alert">{t("Truxton data could not be verified or loaded.", "No se pudieron verificar o cargar los datos de Truxton.")}</p>}
      {!data && !error && <p role="status">{t("Loading stations…", "Cargando estaciones…")}</p>}
      {data && plots && row && <>
        <section className="processing-summary"><span>{data.stations.length} {t("stations", "estaciones")}</span>
          <span>{t("QC only · inversion ineligible", "Solo control · inversión no elegible")}</span></section>
        <section className="project-note"><h2>{names[quantity]}</h2>
          <StationPlot points={plots.map} selected={selected} select={setSelected} equalScale fmt={fmt}
            label={t("Truxton station ENU map", "Mapa ENU de estaciones de Truxton")}
            xLabel={t("Local east [km]", "Este local [km]")} yLabel={t("Local north [km]", "Norte local [km]")} />
          <p>{t("Colour shows the selected quantity. Select a point or use the station list.", "El color muestra la magnitud seleccionada. Seleccione un punto o use la lista de estaciones.")}</p>
          <div style={{ display: "flex", gap: ".75rem", alignItems: "center" }}>
            <span>{fmt(Math.min(...plots.map.map(p => p.value)))}</span>
            <span style={{ flex: 1, height: ".7rem", background: `linear-gradient(to right, ${[0,.25,.5,.75,1].map(v => color(v, [0,1], "field")).join(",")})` }}/>
            <span>{fmt(Math.max(...plots.map.map(p => p.value)))}</span>
          </div>
        </section>
        <section className="project-note" aria-live="polite"><h2>{t("Selected station", "Estación seleccionada")} · {row.station}</h2>
          <dl>{[[names.cba_mgal, row.cba_mgal], [names.station_gravity_sd_mgal, row.station_gravity_sd_mgal],
            [t("Ellipsoid height [m]", "Altura elipsoidal [m]"), row.ellipsoid_height_m],
            [names.navd88_height_m, row.navd88_height_m], ["ENU E [m]", row.enu_e_m], ["ENU N [m]", row.enu_n_m],
            ["ENU U [m]", row.enu_u_m], ["UTM E [m]", row.utm_e_m], ["UTM N [m]", row.utm_n_m],
            [names.cba_closure_mgal, row.cba_closure_mgal],
            [t("Coordinate check [m]", "Control de coordenadas [m]"), row.coordinate_check_delta_m]]
            .map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{fmt(Number(value), 4)}</dd></div>)}</dl>
        </section>
        <section className="project-note"><h2>{t("Anomaly and elevation", "Anomalía y elevación")}</h2>
          <StationPlot points={plots.anomaly} selected={selected} select={setSelected} fmt={fmt}
            label={t("CBA versus elevation", "CBA frente a elevación")} xLabel={names.navd88_height_m} yLabel={names.cba_mgal} />
        </section>
        <section className="project-note"><h2>{t("Station gravity uncertainty", "Incertidumbre de gravedad de estación")}</h2>
          <StationPlot points={plots.sd} selected={selected} select={setSelected} fmt={fmt}
            label={t("Station gravity SD by source index", "Desviación de gravedad por índice original")}
            xLabel={t("Source index [1]", "Índice original [1]")} yLabel={names.station_gravity_sd_mgal} />
          <p>{t("SD describes adjusted station gravity. CBA uncertainty and network covariance are unavailable.", "La desviación describe la gravedad ajustada de estación. No se dispone de incertidumbre CBA ni covarianza de red.")}</p>
        </section>
        <section className="project-note">
          <h2>{t("Sensitivity to shared station errors", "Sensibilidad a errores compartidos")}</h2>
          <p>{t("Assume a common correlation between standardized station-gravity errors. The result is the standard deviation of their unweighted mean, under this assumption.",
            "Suponga una correlación común entre los errores estandarizados de gravedad de estación. El resultado es la desviación estándar de su media sin ponderar bajo este supuesto.")}</p>
          <label className="select-control">
            <span>{t("Assumed correlation ρ", "Correlación supuesta ρ")} · {fmt(rho, 2)}</span>
            <input type="range" min="0" max="1" step="0.01" value={rho} onChange={e => setRho(Number(e.target.value))} />
          </label>
          <dl aria-live="polite">
            <div><dt>{t("Independent errors", "Errores independientes")}</dt><dd>{fmt(stationMeanSigma(data.stations.map(r => r.station_gravity_sd_mgal), 0), 6)} mGal</dd></div>
            <div><dt>{t("Selected correlation", "Correlación seleccionada")}</dt><dd>{fmt(stationMeanSigma(data.stations.map(r => r.station_gravity_sd_mgal), rho), 6)} mGal</dd></div>
            <div><dt>{t("Fully correlated errors", "Errores totalmente correlacionados")}</dt><dd>{fmt(stationMeanSigma(data.stations.map(r => r.station_gravity_sd_mgal), 1), 6)} mGal</dd></div>
          </dl>
          <p>{t("Correlation is a scenario, not a measured estimate. These values exclude correction errors and cannot qualify CBA inversion.",
            "La correlación es un escenario, no una estimación medida. Estos valores excluyen errores de corrección y no habilitan la inversión CBA.")}</p>
        </section>
        <section className="project-note"><h2>{t("References and limits", "Referencias y límites")}</h2>
          <p>{t("ENU uses GRS80 ellipsoidal heights at the mean geographic origin. NAVD88 heights remain separate. Reprojecting rounded NAD83(2011) coordinates (EPSG:6318 to 6341) differs from published UTM by a mean of",
            "ENU usa alturas elipsoidales GRS80 en el origen geográfico medio. La reproyección de coordenadas NAD83(2011) redondeadas (EPSG:6318 a 6341) difiere de UTM publicada en promedio")}
            {" "}{fmt(data.coordinate_check.mean_difference_m, 4)} m, {t("maximum", "máximo")} {fmt(data.coordinate_check.max_difference_m, 4)} m.</p>
          <p>{t("This check reflects coordinate representation and does not establish survey accuracy. No inversion or field acceptance is performed.",
            "Este control refleja la representación de coordenadas y no demuestra exactitud del levantamiento. No se realiza inversión ni aceptación de campo.")}</p>
          <a href={data.source.doi}>{data.source.attribution} · CC0 1.0</a>
          <p>{t("Pinned FGDC metadata citation", "Cita de metadatos FGDC fijados")} · {data.source.fgdc_citation}</p>
          <p>{t("CSV SHA-256", "SHA-256 CSV")} <code>{data.source.csv_sha256}</code></p>
          <p>{t("Metadata SHA-256", "SHA-256 metadatos")} <code>{data.source.xml_sha256}</code></p>
        </section>
      </>}
    </main>
  </div>;
}
