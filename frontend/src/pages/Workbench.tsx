import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useSearchParams } from "react-router";
import {
  Download,
  Pause,
  Play,
  RotateCcw,
  ChevronRight,
  ChevronLeft,
} from "lucide-react";
import { CaseWorkbench, useShellLang, type CaseDef } from "@fasl-work/caos-app-shell";
import { M11ScientificCourse } from "../components/M11ScientificCourse";
import { MtFrequencyPicker, MtSelectedCaseResponse } from "../components/MtSelectedCaseResponse";
import {
  Heatmap,
  LayerColumn,
  Legend,
  Plot,
} from "../components/ScientificPlots";
import {
  extent,
  familyLabels,
  flatten,
  format,
  loadArtifact,
  preferredSection,
  sliceVolume,
  type Catalog,
  type Curves,
  type Run,
} from "../science";
import { methodName, methodOptionName, metricInfo, historyInfo } from "../data/metrics";
import { lessons } from "../data/lessons";
import { absoluteThreshold, casePropertyScale, physicalTarget, selectedModel, sharedScale, type ModelState } from "../recovery";
import { waveFrameSample } from "../lib/seismic-frame-link";
import { ApplicabilityWarning, DetectionEvidence, EvidenceMetrics, EvaluationStatus, PetrophysicalView, TargetEvidence, UncertaintyView } from "../components/ScientificEvidence";
import { provenanceDescription } from "../data/evidence";
import { deploymentMode } from "../lib/deployment";
import { formatForCurrentLocale } from "../lib/number-format";
import { ProjectDrawer } from "../components/ProjectDrawer";
import { ProjectProcessingWorkbench } from "../components/ProjectProcessingWorkbench";
import { projectInstrument, withProjectInstrument, type ProjectInstrument } from "../lib/project-instrument";
import { VelocityLocalWorkbench } from "../components/VelocityLocalWorkbench";
import { ProfileLocalWorkbench } from "../components/ProfileLocalWorkbench";
import { FwiLocalWorkbench } from "../components/FwiLocalWorkbench";
import styles from "./Workbench.module.css";

const EarthScene = lazy(() => import("../components/EarthScene").then((module) => ({ default: module.EarthScene })));
const MagneticLocalWorkbench = lazy(() => import("../components/MagneticLocalWorkbench").then((module) => ({ default: module.MagneticLocalWorkbench })));
const MtLocalWorkbench = lazy(() => import("../components/MtLocalWorkbench").then((module) => ({ default: module.MtLocalWorkbench })));
const SegyTraceQcWorkbench = lazy(() => import("../components/SegyTraceQcWorkbench").then((module) => ({ default: module.SegyTraceQcWorkbench })));
const ProfileQcWorkbench = lazy(() => import("../components/ProfileQcWorkbench").then((module) => ({ default: module.ProfileQcWorkbench })));
const MagneticSurveyResultWorkbench = lazy(() => import("../components/MagneticSurveyResultWorkbench").then((module) => ({ default: module.MagneticSurveyResultWorkbench })));
const FrenchmanFlatWorkbench = lazy(() => import("../components/FrenchmanFlatWorkbench").then((module) => ({ default: module.FrenchmanFlatWorkbench })));
const BoulderUasWorkbench = lazy(() => import("../components/BoulderUasWorkbench").then((module) => ({ default: module.BoulderUasWorkbench })));
const MadoiMagneticWorkbench = lazy(() => import("../components/MadoiMagneticWorkbench").then((module) => ({ default: module.MadoiMagneticWorkbench })));
const IvreaGravityWorkbench = lazy(() => import("../components/IvreaGravityWorkbench").then((module) => ({ default: module.IvreaGravityWorkbench })));
const TruxtonGravityQcWorkbench = lazy(() => import("../components/TruxtonGravityQcWorkbench").then((module) => ({ default: module.TruxtonGravityQcWorkbench })));
const M02FieldIntakeWorkbench = lazy(() => import("../components/M02FieldIntakeWorkbench").then((module) => ({ default: module.M02FieldIntakeWorkbench })));
const UsgsGravityWorkbench = lazy(() => import("../components/UsgsGravityWorkbench").then((module) => ({ default: module.UsgsGravityWorkbench })));
const GravityLocalCorrections = lazy(() => import("../components/GravityLocalCorrections").then((module) => ({ default: module.GravityLocalCorrections })));
const GravityTransformReader = lazy(() => import("../components/GravityTransformReader").then((module) => ({ default: module.GravityTransformReader })));
const GravityEquivalentWorkbench = lazy(() => import("../components/GravityEquivalentWorkbench").then((module) => ({ default: module.GravityEquivalentWorkbench })));

const matrix = (v: number[], rows = 16, cols = 16) =>
  Array.from({ length: rows }, (_, i) => v.slice(i * cols, (i + 1) * cols));
const transpose = (v: number[][]) => v[0].map((_, j) => v.map((row) => row[j]));
const indices = (n: number) => Array.from({ length: n }, (_, i) => i);
const parameterText = (key: string, value: unknown, es: boolean): string => {
  if (typeof value !== "string" || !es) return String(value);
  const translations: Record<string, string> = {
    initial_policy: "Tendencia independiente de 1.800 + 0,88 z m/s; luego fondo 1D ajustado sólo a datos",
    data_origin: "Presión sintética del mismo operador con ruido gaussiano aditivo independiente",
    withheld_policy: "Receptores con índice módulo 5 igual a 2, excluidos del objetivo y de la selección del estado",
    iterations_semantics: "Máximo de llamadas L-BFGS por etapa espacial (cuatro etapas)",
  };
  return translations[key] ?? value;
};
const signed = (v: number[]): [number, number] => {
  const bounds = extent(v);
  const m = Math.max(Math.abs(bounds[0]), Math.abs(bounds[1]), 1e-12);
  return [-m, m];
};
function Range({
  label,
  value,
  min,
  max,
  step = 1,
  onChange,
  unit = "",
}: {
  label: string;
  value: number;
  min: number;
  max: number;
  step?: number;
  onChange: (v: number) => void;
  unit?: string;
}) {
  return (
    <label className="range-control">
      <span>
        {label}
        <output>
          {format(value)} {unit}
        </output>
      </span>
      <input
        aria-label={label}
        type="range"
        className="range"
        data-control={label}
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(+e.target.value)}
      />
    </label>
  );
}

export default function Workbench() {
  const es = useShellLang() === "es";
  const t = (a: string, b: string) => (es ? b : a);
  const [searchParams, setSearchParams] = useSearchParams();
  const [catalog, setCatalog] = useState<Catalog>();
  const [selected, setSelected] = useState(() => searchParams.get("case") ?? "GRAVITY_INTRUSION");
  const [variant, setVariant] = useState("reference");
  const [run, setRun] = useState<Run>();
  const [methodId, setMethodId] = useState("irls");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [mode, setMode] = useState("recovered");
  const [section, setSection] = useState(12);
  const [cut, setCut] = useState(960);
  const [representation, setRepresentation] = useState<"surface" | "cells">(
    "cells",
  );
  const [threshold, setThreshold] = useState<number | null>(null);
  const [opacity, setOpacity] = useState(1);
  const [survey, setSurvey] = useState(true);
  const [angle, setAngle] = useState(0);
  const [angleStep, setAngleStep] = useState(15);
  const [speed, setSpeed] = useState(8);
  const [orbit, setOrbit] = useState(false);
  const [reset, setReset] = useState(0);
  const [frame, setFrame] = useState(0);
  const [modelState, setModelState] = useState<ModelState>("final");
  const [playing, setPlaying] = useState(false);
  const [reducedMotion, setReducedMotion] = useState(() => window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  const [pageHidden, setPageHidden] = useState(() => document.hidden);
  const blend = 0; // Only stored wavefield frames are displayed during playback.
  const [shot, setShot] = useState(1);
  const [receiver, setReceiver] = useState(20);
  const [sample, setSample] = useState(0);
  const [mtFrequency, setMtFrequency] = useState(0);
  const [controlsOpen, setControlsOpen] = useState(false);
  const [scientificView, setScientificView] = useState(() => searchParams.get("view") ?? "model");
  const [railOpen, setRailOpen] = useState(false);
  const [sidebarPanel, setSidebarPanel] = useState<"experiment" | "replay" | "evidence">("experiment");
  const [projectsOpen, setProjectsOpen] = useState(false);
  const requestedProjectId = searchParams.get("project") ?? "";
  const processingProjectId = deploymentMode === "single-origin" && /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(requestedProjectId) ? requestedProjectId : "";
  const selectProcessingProject = (id: string) => {
    setSearchParams(current => {
      const next = new URLSearchParams(current);
      if (id) next.set("project", id); else next.delete("project");
      next.delete("instrument");
      return next;
    }, {replace: true});
    if (id) { setOrbit(false); setPlaying(false); }
  };
  const selectProjectInstrument = (instrument: ProjectInstrument) => {
    setSearchParams(current => withProjectInstrument(current, instrument));
  };
  const projectLauncher = useRef<HTMLButtonElement>(null);
  const closeProjects = () => {
    setProjectsOpen(false);
    queueMicrotask(() => projectLauncher.current?.focus());
  };
  const [gain, setGain] = useState(8);
  const [playbackKind, setPlaybackKind] = useState("inverse");
  useEffect(() => {
    const controller = new AbortController();
    loadArtifact<Catalog>("catalog.json", controller.signal)
      .then(setCatalog)
      .catch((e) => {
        if (e.name !== "AbortError") setError(String(e));
      });
    return () => controller.abort();
  }, []);
  useEffect(() => {
    if (!catalog) return;
    const requested = searchParams.get("case");
    if (requested && catalog.cases.some((item) => item.id === requested)) {
      if (requested !== selected) setSelected(requested);
      return;
    }
    if (requested) {
      const next = new URLSearchParams(searchParams);
      next.delete("case");
      setSearchParams(next, { replace: true });
    }
  }, [catalog, searchParams, selected, setSearchParams]);
  const entry = catalog?.cases.find((c) => c.id === selected);
  useEffect(() => {
    setScientificView(new URLSearchParams(window.location.search).get("view") ?? "model");
    // Start a newly selected experiment in the same focus state as a direct
    // link, instead of carrying an expanded rail over from the previous case.
    setRailOpen(false);
  }, [selected]);
  useEffect(() => {
    const restoreView = () => setScientificView(new URLSearchParams(window.location.search).get("view") ?? "model");
    window.addEventListener("popstate", restoreView);
    return () => window.removeEventListener("popstate", restoreView);
  }, []);
  const lastScientificView = useRef(scientificView);
  useEffect(() => {
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const motion = () => { setReducedMotion(media.matches); if (media.matches) setPlaying(false); };
    const visibility = () => { setPageHidden(document.hidden); if (document.hidden) setPlaying(false); };
    media.addEventListener("change", motion);
    document.addEventListener("visibilitychange", visibility);
    return () => { media.removeEventListener("change", motion); document.removeEventListener("visibilitychange", visibility); };
  }, []);
  useEffect(() => {
    if (lastScientificView.current !== scientificView) setRailOpen(false);
  }, [scientificView]);
  useEffect(() => {
    if (lastScientificView.current === scientificView) return;
    lastScientificView.current = scientificView;
    setPlaying(false);
    // Keep a newly selected scientific panel anchored at its own tab row.
    // Long case views can otherwise retain the previous panel's scroll
    // offset and open halfway through the next panel, hiding its first data
    // plot and its context from both readers and visual QA.
    const tabs = document.querySelector<HTMLElement>(".caos-cw > .tabs > .tablist");
    if (!tabs) return;
    const headerBottom = document.querySelector<HTMLElement>("header")?.getBoundingClientRect().bottom ?? 0;
    const top = tabs.getBoundingClientRect().top + window.scrollY - headerBottom - 8;
    window.scrollTo({ top: Math.max(0, top), behavior: "instant" });
  }, [scientificView]);
  const artifact = entry?.variants.find((v) => v.id === variant) ?? entry?.variants[0];
  useEffect(() => {
    if (!artifact) return;
    const controller = new AbortController();
    setLoading(true);
    setModelState("final");
    setPlaybackKind("inverse");
    setError("");
    setPlaying(false);
    setFrame(0);
    setShot(1);
    setReceiver(20);
    setSample(0);
    setMtFrequency(0);
    loadArtifact<Run>(artifact.path, controller.signal)
      .then((r) => {
        setRun(r);
        const preferred = {
          gravity: "irls",
          magnetics: "l2",
          mt: "mt-lm",
          seismic: "fwi-multiscale",
          joint: "joint",
          learned: selected === "LEARNED_AUTOENCODER" ? "autoencoder" : "cnn",
        }[r.family];
        const nextId =
          run?.id === r.id && r.methods[methodId] ? methodId : r.methods[preferred] ? preferred : Object.keys(r.methods)[0];
        setMethodId(nextId);
        if (r.grid) setSection(preferredSection(flatten(physicalTarget(r, nextId)), r.grid.shape));
        setFrame(0);
        setLoading(false);
      })
      .catch((e) => {
        if (e.name !== "AbortError") {
          setError(String(e));
          setLoading(false);
        }
      });
    return () => controller.abort();
  }, [artifact, selected]);
  const method = run?.methods[methodId] ?? Object.values(run?.methods ?? {})[0];
  const count =
    run?.family === "seismic" && playbackKind === "wave"
      ? (run.wavefields?.length ?? 0)
      : (method?.frames.length ?? 0);
  useEffect(() => {
    if (!playing) return;
    if (reducedMotion || pageHidden || count < 2 || frame >= count - 1) {
      setPlaying(false);
      return;
    }
    const timer = window.setTimeout(() => {
      setFrame(frame + 1);
      if (frame + 1 === count - 1) setPlaying(false);
    }, 120);
    return () => window.clearTimeout(timer);
  }, [playing, count, frame, reducedMotion, pageHidden]);
  useEffect(() => {
    if (run?.family !== "seismic" || playbackKind !== "wave" || !run.wavefield_dt || !run.dt) return;
    const observed = run.observed as number[][][] | undefined;
    const index = waveFrameSample(frame, run.wavefield_dt, run.dt, observed?.[1]?.[0]?.length ?? 0);
    if (index !== null) setSample(index);
  }, [run, playbackKind, frame]);
  const waveRange = useMemo(
    () =>
      run?.wavefields
        ? signed(run.wavefields.flat(2))
        : ([-1, 1] as [number, number]),
    [run],
  );
  const comparisonScale = useMemo(() => {
    if (!run || !method) return sharedScale([]);
    return casePropertyScale(run, methodId, entry?.display_scales);
  }, [run, methodId, method, entry]);
  const thresholdGroup = methodId === "vector" ? "vector-amplitude" : "volume";
  const displayThreshold = threshold === null
    ? entry?.default_thresholds?.[thresholdGroup] ?? absoluteThreshold(comparisonScale, 0.35)
    : absoluteThreshold(comparisonScale, threshold);
  const displayedModel = useMemo(() => method ? selectedModel(method, modelState, frame) : [], [method, modelState, frame]);
  const values = useMemo(() => !run ? [] : flatten(mode === "truth" ? physicalTarget(run, methodId) : displayedModel), [run, displayedModel, mode, methodId]);
  const returnToFinal = () => {
    setModelState("final"); setPlaying(false); setPlaybackKind("inverse"); setMode("recovered");
  };
  const displayedState = modelState === "final"
    ? t("Selected final model", "Modelo final seleccionado")
    : t("Model replay · saved state", "Reproducción del modelo · estado guardado") + " " + (frame + 1);
  const pickCell = useCallback(
    (i: number) => {
      if (run?.grid)
        setSection(Math.floor(i / run.grid.shape[2]) % run.grid.shape[1]);
    },
    [run],
  );
  const select = (id: string) => {
    setSelected(id);
    setSearchParams(current => {
      const next = new URLSearchParams(current);
      next.set("case", id);
      return next;
    }, { replace: true });
    setControlsOpen(false);
    setSidebarPanel("experiment");
    setVariant("reference");
    setMode("recovered");
    setModelState("final");
    setPlaybackKind("inverse");
    setFrame(0);
    setReset((n) => n + 1);
    setCut(960);
    setThreshold(null);
    setPlaying(false);
  };
  const lesson = lessons[selected];
  const lang = es ? 1 : 0;
  const physical =
    (run && ["gravity", "magnetics", "joint"].includes(run.family)) ||
    (run?.family === "learned" && ["l2", "irls"].includes(methodId));
  const exportRun = () => {
    if (!run) return;
    const url = URL.createObjectURL(
      new Blob([JSON.stringify(run)], { type: "application/json" }),
    );
    const link = document.createElement("a");
    link.href = url;
    link.download = `${run.id}-${variant}.json`;
    link.click();
    URL.revokeObjectURL(url);
  };
  let earth: React.ReactNode = null,
    measurements: React.ReactNode = null,
    recovery: React.ReactNode = null;
  if (run && method) {
    const final = flatten(method.model);
    const truth = flatten(physicalTarget(run, methodId));
    const h = historyInfo(methodId, es);
    const history = (
        <div className="convergence-panel">
        {method.history.length > 1 ? <Plot
          title={h.label}
          x={method.history_indices ?? method.states?.map(s => s.step) ?? indices(method.history.length).map((i) => i * h.stride)}
          series={[{ name: h.label, values: method.history }]}
          xLabel={h.axis}
          yLabel={h.label + " · 1"}
          logY={method.history.every((v) => v > 0)}
        /> : <div className="single-history-state" role="status">
          <span>{t("Recorded solver states", "Estados guardados del solver")}</span>
          <strong>{method.history.length}</strong>
          <span>{t("One selected solution; no convergence curve was recorded.", "Una solución seleccionada; no se registró una curva de convergencia.")}</span>
          <code>{h.label}: {format(method.history[0])} · {h.axis}: {method.history_indices?.[0] ?? method.states?.[0]?.step ?? 0}</code>
        </div>}
        <div className="metric-grid">
          {Object.entries(method.metrics).map(([key, value]) => (
            <div
              key={key}
              title={metricInfo(key, run.family, methodId, es).description}
            >
              <span>{metricInfo(key, run.family, methodId, es).label}</span>
              <strong>
                {typeof value === "boolean"
                  ? value
                    ? t("Yes", "Sí")
                    : t("No", "No")
                  : value == null ? t("Unavailable", "No disponible") : format(value)}{" "}
                {metricInfo(key, run.family, methodId, es).unit}
              </strong>
            </div>
          ))}
        </div>
        <p className="plot-note">{h.description}</p>
        <p className="plot-note">
          {t(
            "Metrics describe the final selected solution, not the replay frame. Lower data error does not guarantee correct geology.",
            "Las métricas describen la solución final, no el cuadro reproducido. Menor error de datos no garantiza geología correcta.",
          )}
        </p>
      </div>
    );
    if (physical && run.grid && run.survey) {
      const s = run.survey;
      const eastingRange = extent(s.locations.map((point) => point[0]));
      const northingRange = extent(s.locations.map((point) => point[1]));
      const bounds = sharedScale([s.observed, ...Object.values(run.methods).flatMap(m => Array.isArray(m.predicted) && !Array.isArray(m.predicted[0]) ? [m.predicted as number[]] : [])], true).range;
      const predicted = method.predicted as number[];
      earth = (
        <div className="earth-view">
          <div className="scene-toolbar">
            <div className="segmented">
              <button
                className={`chip ${mode === "truth" ? "on" : ""}`}
                onClick={() => { setMode("truth"); setPlaying(false); }}
              >
                {t("Synthetic target", "Objetivo sintético")}
              </button>
              <button
                className={`chip ${mode === "recovered" ? "on" : ""}`}
                onClick={() => {
                  setMode("recovered");
                  returnToFinal();
                }}
              >
                {t("Final model", "Modelo final")}
              </button>
            </div>
            <label>
                <input
                type="checkbox"
                checked={survey}
                onChange={(e) => setSurvey(e.target.checked)}
              />
              {t("Survey plane", "Plano de medición")}
            </label>
            <button
              className="btn text-button"
              onClick={() => setOrbit((v) => !v)}
            >
              {orbit ? <Pause size={14} /> : <Play size={14} />}{" "}
              {t("Orbit", "Orbitar")}
            </button>
          </div>
          <Suspense
            fallback={
              <div className="load-state" data-state="loading" role="status">
                {es ? "Cargando escena 3D…" : "Loading 3D scene…"}
              </div>
            }
          >
            <EarthScene
              run={run}
              values={values}
              opacity={opacity}
              cut={cut}
              showSurvey={survey}
              surveyMaxAbs={entry?.survey_max_abs}
              angle={angle}
              speed={speed}
              playing={orbit}
              reset={reset}
              label={
                mode === "truth"
                  ? t("Synthetic target", "Objetivo sintético")
                  : displayedState
              }
              onCell={pickCell}
              representation={representation}
              threshold={displayThreshold}
              range={comparisonScale.range}
            />
          </Suspense>
          <div className="scene-bottom">
            <Legend
              range={comparisonScale.range}
              unit={method.target?.units ?? run.units}
              palette={comparisonScale.signed ? "field" : "earth"}
            />
            <span>
              {run.grid.shape.slice().reverse().join(" × ")} {t("computed cells", "celdas calculadas")}; Δx, Δy, Δz = {run.grid.spacing.join(", ")} m ({t("voxel height = Δz; colour = property", "altura del voxel = Δz; color = propiedad")}).{" "}
              {entry?.display_scales ? t(
                "Shared colour scale and reference-inverse threshold (display-only; adjustable). Surfaces add no resolution.",
                "Escala de color y umbral de referencia-inversión compartidos (solo visualización; ajustable). Las superficies no agregan resolución.",
              ) : t(
                "Fixed scale and absolute threshold across target, methods and saved states; surfaces add no resolution.",
                "Escala y umbral absolutos fijos para objetivo, métodos y estados; las superficies no agregan resolución.",
              )}
              {survey && entry?.survey_max_abs ? ` ${t("Survey colours", "Colores del levantamiento")} ±${format(entry.survey_max_abs)} ${run.data_units}.` : ""}
            </span>
          </div>
          <details className={`scene-settings ${styles.sceneSettings}`}>
            <summary>
              {t(
                "View controls: threshold, cut and rotation",
                "Controles de vista: umbral, corte y rotación",
              )}
            </summary>
            <div className="scene-adjustments">
              <label className="select-control">
                <span>{t("Representation", "Representación")}</span>
                <select
                  className="select"
                  data-control="representation"
                  aria-label={t("Representation", "Representación")}
                  value={representation}
                  onChange={(e) =>
                    setRepresentation(e.target.value as "surface" | "cells")
                  }
                >
                  <option value="surface">
                    {t("Isosurfaces", "Isosuperficies")}
                  </option>
                  <option value="cells">
                    {t("Computed cells", "Celdas calculadas")}
                  </option>
                </select>
              </label>
              <Range
                label={t("Property threshold", "Umbral de propiedad")}
                value={displayThreshold}
                min={0}
                max={comparisonScale.maximum || 1}
                step={(comparisonScale.maximum || 1) / 100}
                unit={method.target?.units ?? run.units}
                onChange={(v) => setThreshold(v / (comparisonScale.maximum || 1))}
              />
              <Range
                label={t("Northing cut", "Corte norte")}
                value={cut}
                min={-960}
                max={960}
                step={80}
                unit="m"
                onChange={setCut}
              />
              <Range
                label={t("Opacity", "Opacidad")}
                value={opacity}
                min={0.2}
                max={1}
                step={0.05}
                onChange={setOpacity}
              />
              <Range
                label={t("Orbit speed", "Velocidad orbital")}
                value={speed}
                min={1}
                max={24}
                unit="°/s"
                onChange={setSpeed}
              />
              <div className="angle-control">
                <Range
                  label={t("Angle step", "Paso angular")}
                  value={angleStep}
                  min={1}
                  max={90}
                  unit="°"
                  onChange={setAngleStep}
                />
                <button
                  className="btn"
                  aria-label={t("Rotate left", "Girar izquierda")}
                  onClick={() => setAngle((v) => (v - angleStep + 360) % 360)}
                >
                  <ChevronLeft size={16} />
                </button>
                <button
                  className="btn"
                  aria-label={t("Rotate right", "Girar derecha")}
                  onClick={() => setAngle((v) => (v + angleStep) % 360)}
                >
                  <ChevronRight size={16} />
                </button>
              </div>
            </div>
          </details>
        </div>
      );
      measurements = (
        <div className="evidence-layout">
          <Plot
            title={t(
              "Central survey line · shared scale",
              "Línea central · escala compartida",
            )}
            x={s.locations.slice(Math.floor(s.shape[0] / 2) * s.shape[1], (Math.floor(s.shape[0] / 2) + 1) * s.shape[1]).map((p) => p[0])}
            series={[
              {
                name: t("Observed", "Observado"),
                values: s.observed.slice(Math.floor(s.shape[0] / 2) * s.shape[1], (Math.floor(s.shape[0] / 2) + 1) * s.shape[1]),
                points: true,
              },
              {
                name: t("Predicted", "Predicho"),
                values: predicted.slice(Math.floor(s.shape[0] / 2) * s.shape[1], (Math.floor(s.shape[0] / 2) + 1) * s.shape[1]),
              },
            ]}
            xLabel={t("Easting · m", "Este · m")}
            yLabel={run.data_units}
          />
          <div className="three-plots">
            {[
              [s.observed, t("Observed field", "Campo observado")],
              [predicted, t("Final-model predicted field", "Campo predicho por el modelo final")],
              [
                method.residual as number[],
                t("Data residual", "Residuo de datos"),
              ],
            ].map(([data, title], i) => (
              <Heatmap
                key={i}
                title={title as string}
                data={matrix(data as number[], s.shape[0], s.shape[1])}
                range={bounds}
                interpolation
                showSampleNodes
                unit={run.data_units}
                xLabel={t("Easting · m", "Este · m")}
                yLabel={t("Northing · m", "Norte · m")}
                xRange={eastingRange}
                yRange={northingRange}
                aspectRatio={(eastingRange[1] - eastingRange[0]) / (northingRange[1] - northingRange[0])}
              />
            ))}
          </div>
          <p className="plot-note">
            {t(
              "Survey markers identify active stations. Coverage experiments fit alternate stations; predictions at omitted stations remain visible.",
              "Los marcadores identifican estaciones activas. Los experimentos de cobertura ajustan estaciones alternas; las predicciones en estaciones omitidas siguen visibles.",
            )}
          </p>
        </div>
      );
      recovery = (
        <div className="evidence-layout section-recovery-layout">
          <Range
            label={t("Northing section", "Sección norte")}
            value={section}
            min={0}
            max={run.grid.shape[1] - 1}
            onChange={setSection}
          />
          <div className="two-plots">
            {[
              [truth, t("Known section", "Sección conocida")],
              [final, t("Recovered section", "Sección recuperada")],
            ].map(([v, title], i) => (
              <Heatmap
                key={i}
                data={sliceVolume(v as number[], run.grid!.shape, section)}
                title={title as string}
                unit={run.units}
                range={comparisonScale.range}
                xLabel={t("Easting · m", "Este · m")}
                yLabel={t("Depth · m", "Profundidad · m")}
                xRange={[-1120, 1120]}
                yRange={[0, 1120]}
                showMesh
              />
            ))}
          </div>
          {run.family === "joint" && <details className="joint-support-evidence">
            <summary>{t("Show secondary property and petrophysical prior", "Mostrar propiedad secundaria y prior petrofísico")}</summary>
            <PetrophysicalView run={run} methodId={methodId} section={section} caseRange={entry?.display_scales?.secondary?.range} />
          </details>}
          <details className="recovery-analysis">
            <summary>{t("Solver history and evaluation", "Historial del solver y evaluación")}</summary>
            {history}
          </details>
        </div>
      );
    } else if (run.family === "mt") {
      const obs = run.observed as Curves,
        fit = method.predicted as Curves;
      const f = run.frequencies!;
      const resistivityRange = extent([truth, ...Object.values(run.methods).flatMap(m => [flatten(m.model), ...m.frames.map(flatten)])].flat().filter(v => v > 0).map(Math.log10));
      const curves = (
        key: keyof Curves,
        title: string,
        unit: string,
        logY = false,
      ) => (
        <Plot
          title={title}
          x={f}
          interactive selectedIndex={Math.min(mtFrequency, f.length - 1)} onSelect={setMtFrequency}
          series={[
            {
              name: t("Observed", "Observado"),
              values: obs[key],
              points: true,
            },
            { name: t("Fitted", "Ajustado"), values: fit[key] },
          ]}
          xLabel={t("Frequency · Hz", "Frecuencia · Hz")}
          yLabel={unit}
          logX
          logY={logY}
        />
      );
      earth = (
        <div className="mt-view" data-plot={t("Layered-earth model with impedance response", "Modelo estratificado con respuesta de impedancia")}>
          <div className="mt-column">
            <LayerColumn
              rho={flatten(displayedModel)}
              thickness={run.thickness!}
              range={resistivityRange}
              title={displayedState}
            />
            <p className="plot-note">
              {t(
                "Known layer thicknesses. Bottom layer is a half-space; its drawn height is symbolic.",
                "Espesores conocidos. La capa inferior es un semiespacio; su altura dibujada es simbólica.",
              )}
            </p>
          </div>
          <div className="mt-curves">
            {curves(
              "apparent",
              t("Apparent resistivity", "Resistividad aparente"),
              "Ω m",
              true,
            )}
            {curves("phase", t("Impedance phase", "Fase de impedancia"), "°")}
            <MtFrequencyPicker run={run} fitted={fit} index={mtFrequency} onIndex={setMtFrequency} es={es} />
            <p className="plot-note">
              {t(
                "Impedance curves and metrics always use the selected final model. Model replay changes only the layer column; no replay-frame predictions are claimed.",
                "Las curvas de impedancia y métricas siempre usan el modelo final seleccionado. La reproducción sólo cambia la columna; no se muestran predicciones del cuadro.",
              )}
            </p>
          </div>
        </div>
      );
      measurements = <MtSelectedCaseResponse key={run.id} run={run} fitted={fit} index={mtFrequency} onIndex={setMtFrequency} es={es} />;
      recovery = (
        <div className="evidence-layout" data-plot={t("MT resistivity sections and inversion history", "Secciones de resistividad MT e historial de inversión")}>
          <div className="two-columns">
            <LayerColumn
              rho={truth}
              thickness={run.thickness!}
              range={resistivityRange}
              title={t("Known resistivities", "Resistividades conocidas")}
            />
            <LayerColumn
              rho={final}
              thickness={run.thickness!}
              range={resistivityRange}
              title={t("Recovered resistivities", "Resistividades recuperadas")}
            />
          </div>
          {history}
        </div>
      );
    } else if (run.family === "seismic") {
      const obs = run.observed as number[][][],
        pred = method.predicted as number[][][],
        res = method.residual as number[][][];
      const [nz, nx] = run.grid!.shape;
      const dx = run.grid!.spacing[0];
      const seismicX: [number, number] = [-dx / 2, (nx - 0.5) * dx];
      const seismicY: [number, number] = [-dx / 2, (nz - 0.5) * dx];
      const gather = obs[Math.min(shot, obs.length - 1)];
      const nt = gather[0].length;
      const time = indices(nt).map((i) => i * run.dt!);
      const selectedReceiver = Math.min(receiver, gather.length - 1);
      const selectedSample = Math.min(sample, nt - 1);
      const gatherRange = signed([...gather.flat(), ...pred[shot].flat()]).map(v => v / gain) as [number, number];
      const receiverPositions = run.receivers!;
      const receiverExtent: [number, number] = [receiverPositions[0] - (receiverPositions[1] - receiverPositions[0]) / 2,
        receiverPositions.at(-1)! + (receiverPositions.at(-1)! - receiverPositions.at(-2)!) / 2];
      const savedWave =
        playbackKind === "wave"
          ? run.wavefields![Math.min(frame, count - 1)]
          : (displayedModel as number[][]);
      const wave = savedWave;
      const fullWaveRange = waveRange;
      const wr: [number, number] = [
        fullWaveRange[0] / gain,
        fullWaveRange[1] / gain,
      ];
      const bounds = comparisonScale.range;
      const vel = (data: number[][], title: string, showMesh = false) => (
        <Heatmap
          data={data}
          title={title}
          palette="velocity"
          range={bounds}
          unit="m/s"
          xLabel={t("Distance · m", "Distancia · m")}
          yLabel={t("Depth · m", "Profundidad · m")}
          xRange={seismicX}
          yRange={seismicY}
          showMesh={showMesh}
        />
      );
      const gatherPlot = (data: number[][], title: string) => (
        <Heatmap
          data={transpose(data)}
          title={title}
          unit={t("relative amplitude", "amplitud relativa")}
          range={gatherRange}
          cursorY={(selectedSample + 0.5) / nt}
          physicalX
          cursorX={(receiverPositions[selectedReceiver] - receiverExtent[0]) / (receiverExtent[1] - receiverExtent[0])}
          onPick={(x, y) => { if (playbackKind === "wave") returnToFinal(); setReceiver(x); setSample(y); setPlaying(false); }}
          xLabel={t("Receiver position · m", "Posición receptor · m")}
          yLabel={t("Time · s", "Tiempo · s")}
          xRange={receiverExtent}
          yRange={[-run.dt! / 2, (nt - 0.5) * run.dt!]}
          xCoordinates={run.receivers}
          yCoordinates={time}
          aspectRatio={1.22}
        />
      );
      earth = (
        <div className="seismic-view">
          <div className="wave-stage">
            <Heatmap
              data={wave}
              title={
                playbackKind === "wave"
                  ? t(
                      "Propagating wave · central shot",
                      "Onda propagándose · disparo central",
                    )
                  : t(
                      "Velocity update · inversion replay",
                      "Actualización de velocidad · inversión",
                    )
              }
              unit={
                playbackKind === "wave"
                  ? t("relative pressure", "presión relativa")
                  : "m/s"
              }
              range={playbackKind === "wave" ? wr : bounds}
              palette={playbackKind === "wave" ? "field" : "velocity"}
              boundaries={run.truth as number[][]}
              xLabel={t("Distance · m", "Distancia · m")}
              yLabel={t("Depth · m", "Profundidad · m")}
              xRange={seismicX}
              yRange={seismicY}
              markers={[
                {
                  x: (run.sources![playbackKind === "wave" ? 1 : shot][0] + dx / 2) / (nx * dx),
                  y: (run.sources![playbackKind === "wave" ? 1 : shot][1] + dx / 2) / (nz * dx),
                  label: `S${(playbackKind === "wave" ? 1 : shot) + 1}`,
                },
              ]}
            />
            <div className="wave-clock">
              <strong>
                {playbackKind === "wave"
                  ? formatForCurrentLocale(frame * run.wavefield_dt!, { minimumFractionDigits: 3, maximumFractionDigits: 3 })
                  : modelState === "final" ? method.state_identity?.selected_iteration ?? t("final", "final") : method.frame_history_indices?.[frame] ?? method.frame_indices?.[frame] ?? frame + 1}{" "}
                <small>
                  {playbackKind === "wave" ? "s" : t("update", "paso")}
                </small>
              </strong>
              <span>
                {playbackKind === "wave"
                  ? t(
                      "Computed pressure · stored frames",
                      "Presión calculada · cuadros guardados",
                    )
                  : t(
                      "Outlines: known interfaces",
                      "Contornos: interfaces conocidas",
                    )}{" "}
                · {run.frequency} Hz
              </span>
            </div>
          </div>
          <div className="two-plots">
            {vel(
              run.truth as number[][],
              t("Known velocity", "Velocidad conocida"),
            )}
            {gatherPlot(
              gather,
              t("Recorded receiver arrivals", "Arribos registrados"),
            )}
          </div>
        </div>
      );
      measurements = (
        <div className="evidence-layout" data-testid="seismic-linked-gathers">
          <div className="processing-view-controls">
            <label className="select-control"><span>{t("Selected receiver", "Receptor seleccionado")}</span>
              <select className="select" value={selectedReceiver} onChange={event => setReceiver(Number(event.target.value))}>
                {receiverPositions.map((position, i) => <option key={i} value={i}>R{i + 1} · {formatForCurrentLocale(position)} m</option>)}
              </select>
            </label>
            <label className="select-control"><span>{t("Selected time sample", "Muestra temporal seleccionada")}</span>
              <input className="range" type="range" min={0} max={nt - 1} step={1} value={selectedSample}
                aria-valuetext={`${formatForCurrentLocale(time[selectedSample])} s`}
                onChange={event => { if (playbackKind === "wave") returnToFinal(); setSample(Number(event.target.value)); }} />
            </label>
            <p role="status" data-testid="seismic-sample-readout">
              {t("Source", "Fuente")} S{shot + 1} · R{selectedReceiver + 1} · {formatForCurrentLocale(receiverPositions[selectedReceiver])} m · {formatForCurrentLocale(time[selectedSample])} s
              {" · "}{t("Observed", "Observado")} {formatForCurrentLocale(gather[selectedReceiver][selectedSample])}
              {" · "}{t("Predicted", "Predicho")} {formatForCurrentLocale(pred[shot][selectedReceiver][selectedSample])}
              {" · "}{t("Residual", "Residuo")} {formatForCurrentLocale(res[shot][selectedReceiver][selectedSample])}
              {" · "}{t("relative amplitude", "amplitud relativa")}
            </p>
          </div>
          <div className="three-plots">
            {gatherPlot(gather, t("Observed", "Observado"))}
            {gatherPlot(pred[shot], t("Predicted", "Predicho"))}
            {gatherPlot(res[shot], t("Residual", "Residuo"))}
          </div>
          <Plot
            title={t("Selected receiver trace", "Traza del receptor seleccionado")}
            x={time} interactive selectedIndex={selectedSample} onSelect={index => { if (playbackKind === "wave") returnToFinal(); setSample(index); }}
            series={[
              { name: t("Observed", "Observado"), values: gather[selectedReceiver] },
              { name: t("Predicted", "Predicho"), values: pred[shot][selectedReceiver] },
              { name: t("Residual", "Residuo"), values: res[shot][selectedReceiver] },
            ]}
            xLabel={t("Time · s", "Tiempo · s")} yLabel={t("Relative amplitude", "Amplitud relativa")}
          />
          <p className="plot-note">{t("Select a gather cell or trace sample to link the receiver and time across all three gathers. Observed and predicted gathers share a scale; residuals use a symmetric signed scale.", "Seleccione una celda o muestra para vincular receptor y tiempo en los tres registros. Observado y predicho comparten escala; los residuos usan escala firmada simétrica.")}</p>
        </div>
      );
      recovery = (
        <div className="evidence-layout">
          <div className="three-plots fwi-recovery-plots">
            {run.initial && vel(run.initial as number[][], t("Starting model", "Modelo inicial"), true)}
            {vel(
              method.model as number[][],
              t("Recovered velocity", "Velocidad recuperada"),
              true,
            )}
            <Heatmap
              title={t("Velocity error", "Error de velocidad")}
              data={(method.model as number[][]).map((r, i) =>
                r.map((v, j) => v - (run.truth as number[][])[i][j]),
              )}
              unit="m/s"
              xLabel={t("Distance · m", "Distancia · m")}
              yLabel={t("Depth · m", "Profundidad · m")}
              xRange={seismicX}
              yRange={seismicY}
            />
          </div>
          {history}
        </div>
      );
    } else if (run.family === "learned") {
      const cnn = methodId === "cnn";
      const survey = run.survey!;
      const [surveyRows, surveyCols] = survey.shape;
      const observedField = matrix(survey.observed, surveyRows, surveyCols);
      const surveyEasting = extent(survey.locations.map((point) => point[0]));
      const surveyNorthing = extent(survey.locations.map((point) => point[1]));
      const networkInput = !cnn && method.network_input?.length === run.survey!.observed.length
        ? method.network_input : undefined;
      const networkField = matrix(networkInput ?? survey.observed, surveyRows, surveyCols);
      const ref = cnn ? run.column_truth! : networkField;
      const predicted = cnn
        ? (method.model as number[][])
        : matrix(method.predicted as number[]);
      const errorMap = cnn
        ? (method.residual as unknown as number[][])
        : (method.model as number[][]);
      const classicalColumns = cnn ? Object.entries(run.methods).filter(([, m]) => m.column_model) : [];
      const bounds = sharedScale([ref, predicted, ...classicalColumns.map(([, m]) => m.column_model!)], cnn).range;
      const observedRange = signed(survey.observed);
      const reconstructionRange = cnn ? bounds : signed([...survey.observed, ...flatten(predicted)]);
      earth = (
        <div className="learned-view">
          <ApplicabilityWarning method={method} />
          <div className="two-plots learned-primary-plots">
            <Heatmap
              data={observedField}
              title={t("Observed survey field supplied to the method", "Campo medido suministrado al método")}
              range={observedRange}
              unit={run.data_units}
              xLabel="E · m"
              yLabel="N · m"
              xRange={surveyEasting}
              yRange={surveyNorthing}
            />
            <Heatmap
              data={predicted}
              title={cnn ? t("CNN depth-integrated density result", "Resultado CNN de densidad integrada en profundidad") : t("Autoencoder reconstruction", "Reconstrucción del autoencoder")}
              range={reconstructionRange}
              unit={cnn ? "g/cm³ m" : "mGal"}
              xLabel="E · m"
              yLabel="N · m"
              xRange={[-1120, 1120]}
              yRange={[-960, 960]}
            />
          </div>
          <details className="learned-support-plots">
            <summary>{t("Show network input, target and error maps", "Mostrar entrada de red, objetivo y mapas de error")}</summary>
            <div className="two-plots">
            <Heatmap
              data={cnn ? ref : networkField}
              title={cnn ? t("Known synthetic depth-integrated target", "Objetivo sintético conocido integrado en profundidad") : t("Network input after survey coverage handling", "Entrada de red tras tratar la cobertura del levantamiento")}
              range={cnn ? bounds : observedRange}
              unit={cnn ? "g/cm³ m" : "mGal"}
              xLabel="E · m"
              yLabel="N · m"
              xRange={cnn ? [-1120, 1120] : surveyEasting}
              yRange={cnn ? [-960, 960] : surveyNorthing}
            />
            <Heatmap
              data={errorMap}
              title={cnn ? t("Prediction error against synthetic target", "Error de predicción frente al objetivo sintético") : t("Normalized squared reconstruction error", "Error cuadrático normalizado de reconstrucción")}
              unit={
                cnn
                  ? "g/cm³ m"
                  : t(
                      "normalized squared error",
                      "error cuadrático normalizado",
                    )
              }
              xLabel="E · m"
              yLabel="N · m"
              xRange={[-1120, 1120]}
              yRange={[-960, 960]}
              palette={cnn ? "field" : "error"}
            />
            </div>
          </details>
          <div className="learning-contract">
            <span className="small-caps">
              {cnn ? "CNN · 800 / 160 / 160" : "AUTOENCODER · LATENT 12"}
            </span>
            <h2>
              {cnn
                ? t("Depth-integrated density prediction", "Predicción de densidad integrada")
                : t("Observation reconstruction error", "Error de reconstrucción de observaciones")}
            </h2>
            <details className="learning-explanation">
              <summary>{t("Method interpretation and data limits", "Interpretación del método y límites de datos")}</summary>
              <p>{lesson.read[lang]}</p>
              {!cnn && !networkInput && <p role="note" className="plot-note">{t(
                "This artifact does not export the network input. The first map shows recorded observations; its preprocessing support cannot be checked against the exported error map here.",
                "Este artefacto no exporta la entrada de la red. El primer mapa muestra observaciones registradas; aquí no se puede comprobar su soporte de preprocesamiento frente al mapa de error exportado.",
              )}</p>}
              {!cnn && networkInput && run.variant === "coverage" && <p className="plot-note">{t(
                "Missing stations are interpolated in the network input. The score and error map compare reconstruction with that input; the separate raw-observation MSE retains the comparison with recorded stations.",
                "Las estaciones omitidas se interpolan en la entrada de la red. Puntaje y mapa de error comparan reconstrucción con esa entrada; el MSE separado frente a observaciones originales conserva la comparación con estaciones registradas.",
              )}</p>}
            </details>
          </div>
          {!!classicalColumns.length && <section>
            <h3>{t("Matched classical column estimates", "Estimaciones clásicas de columna comparables")}</h3>
            <p className="plot-note">{t("These are exported depth integrals of the classical 3D estimates, compared with the same column target and observations as the CNN. All column maps share the same signed physical colour scale.", "Son integrales de profundidad exportadas de estimados 3D clásicos, comparadas con el mismo objetivo y observaciones que la CNN. Todos los mapas comparten escala física con signo.")}</p>
            <div className="two-plots">{classicalColumns.map(([id, m]) => <Heatmap key={id} data={m.column_model!} title={methodName(id, es)} unit="g/cm³ m" range={bounds} xLabel="E · m" yLabel="N · m" xRange={[-1120,1120]} yRange={[-960,960]} />)}</div>
          </section>}
          {!cnn && <DetectionEvidence data={method.detection_validation} />}
          <p className="plot-note">
            {t(
              "Oblique and ring geometries are excluded from training. Weights are selected on validation data, never on this case.",
              "Las geometrías oblicua y anular se excluyen del entrenamiento. Los pesos se seleccionan en validación, nunca con este caso.",
            )}
          </p>
        </div>
      );
      measurements = earth;
      recovery = (
        <div className="evidence-layout learned-recovery-layout">
          <div className="three-plots learned-recovery-plots">
            <Heatmap
              data={ref}
              title={cnn ? t("Known held-out density-column target", "Objetivo conocido de columna de densidad retenido") : t("Network input used for reconstruction", "Entrada de red usada para la reconstrucción")}
              unit={cnn ? "g/cm³ m" : "mGal"}
              range={reconstructionRange}
              xLabel="E · m"
              yLabel="N · m"
              xRange={cnn ? [-1120, 1120] : surveyEasting}
              yRange={cnn ? [-960, 960] : surveyNorthing}
            />
            <Heatmap
              data={predicted}
              title={cnn ? t("Held-out density-column estimate", "Estimado de columna de densidad retenido") : t("Reconstructed observation field", "Campo de observaciones reconstruido")}
              unit={cnn ? "g/cm³ m" : "mGal"}
              range={reconstructionRange}
              xLabel="E · m"
              yLabel="N · m"
              xRange={cnn ? [-1120, 1120] : surveyEasting}
              yRange={cnn ? [-960, 960] : surveyNorthing}
            />
            <Heatmap
              data={errorMap}
              title={cnn ? t("Signed column-density error", "Error con signo de columna de densidad") : t("Normalized reconstruction error", "Error normalizado de reconstrucción")}
              unit={cnn ? "g/cm³ m" : t("normalized squared error", "error cuadrático normalizado")}
              range={signed(flatten(errorMap))}
              palette="error"
              xLabel="E · m"
              yLabel="N · m"
              xRange={[-1120, 1120]}
              yRange={[-960, 960]}
            />
          </div>
          {history}
          <p className="plot-note">
            {t(
              "Learning curves are validation MSE recorded every five epochs. Checkpoint SHA-256:",
              "Las curvas son MSE de validación cada cinco épocas. SHA-256 del checkpoint:",
            )}{" "}
            <code>{method.checkpoint}</code>
          </p>
        </div>
      );
    }
  }
  // A project URL owns the instrument selection. Never mount an unrelated
  // public case from a stale or manually edited instrument parameter.
  if (processingProjectId) return <>
    <ProjectProcessingWorkbench key={processingProjectId} projectId={processingProjectId} es={es} instrument={projectInstrument(searchParams.get("instrument"))} onInstrumentChange={selectProjectInstrument} onManage={() => setProjectsOpen(true)} onCurated={() => selectProcessingProject("")} />
    {projectsOpen && <ProjectDrawer es={es} onClose={closeProjects} onOwnerCleared={() => selectProcessingProject("")} onOpenWorkbench={id => { selectProcessingProject(id); setProjectsOpen(false); }} />}
  </>;
  if (searchParams.get("instrument") === "gravity-equivalent") return <Suspense fallback={<p role="status">{t("Loading equivalent sources…", "Cargando fuentes equivalentes…")}</p>}><GravityEquivalentWorkbench es={es} onCurated={() => setSearchParams(current => { const next = new URLSearchParams(current); next.delete("instrument"); return next; }, {replace:true})}/></Suspense>;
  if (searchParams.get("instrument") === "gravity-transform") return <Suspense fallback={<p role="status">{t("Loading gravity transform…", "Cargando transformación gravimétrica…")}</p>}><GravityTransformReader es={es} onCurated={() => setSearchParams(current => { const next = new URLSearchParams(current); next.delete("instrument"); return next; }, {replace:true})}/></Suspense>;
  if (searchParams.get("instrument") === "gravity-local") return <Suspense fallback={<p role="status">{t("Loading gravity corrections…", "Cargando correcciones gravimétricas…")}</p>}><GravityLocalCorrections es={es} onCurated={() => setSearchParams(current => { const next = new URLSearchParams(current); next.delete("instrument"); return next; }, {replace:true})}/></Suspense>;
  if (searchParams.get("instrument") === "magnetic-local") return <Suspense fallback={<div className="page-body wide workbench"><p role="status">{t("Loading local magnetic processing…", "Cargando procesamiento magnético local…")}</p></div>}><MagneticLocalWorkbench es={es} onCurated={() => setSearchParams(current => { const next = new URLSearchParams(current); next.delete("instrument"); return next; }, {replace:true})}/></Suspense>;
  if (searchParams.get("instrument") === "mt-local") return <Suspense fallback={<p role="status">{t("Loading local EDI screening…", "Cargando control EDI local…")}</p>}><MtLocalWorkbench es={es} onCurated={() => setSearchParams(current => { const next = new URLSearchParams(current); next.delete("instrument"); return next; }, {replace:true})}/></Suspense>;
  if (searchParams.get("instrument") === "velocity-local") return <VelocityLocalWorkbench es={es} onCurated={() => setSearchParams(current => { const next = new URLSearchParams(current); next.delete("instrument"); return next; }, {replace:true})}/>;
  if (searchParams.get("instrument") === "segy-qc") return <Suspense fallback={<p role="status">{t("Loading local SEG-Y QC", "Cargando control SEG-Y local")}</p>}><SegyTraceQcWorkbench es={es} onCurated={() => setSearchParams(current => { const next = new URLSearchParams(current); next.delete("instrument"); return next; }, {replace:true})}/></Suspense>;
  if (searchParams.get("instrument") === "profile-qc") return <Suspense fallback={<p role="status">{t("Loading profile QC…", "Cargando control de perfiles…")}</p>}><ProfileQcWorkbench es={es} onCurated={() => setSearchParams(current => { const next = new URLSearchParams(current); next.delete("instrument"); return next; }, {replace:true})}/></Suspense>;
  if (searchParams.get("instrument") === "profile-local") return <ProfileLocalWorkbench es={es} onCurated={() => setSearchParams(current => { const next = new URLSearchParams(current); next.delete("instrument"); return next; }, {replace:true})}/>;
  if (searchParams.get("instrument") === "fwi-local") return <FwiLocalWorkbench es={es} onCurated={() => setSearchParams(current => { const next = new URLSearchParams(current); next.delete("instrument"); return next; }, {replace:true})}/>;
  if (searchParams.get("instrument") === "magnetic-survey-result") return <Suspense fallback={<div className="page-body wide workbench"><p role="status">{t("Loading local M04 result inspection…", "Cargando la inspección local de resultados M04…")}</p></div>}><MagneticSurveyResultWorkbench es={es} onCurated={() => setSearchParams(current => { const next = new URLSearchParams(current); next.delete("instrument"); return next; }, {replace:true})}/></Suspense>;
  if (searchParams.get("instrument") === "usgs-gravity") return <Suspense fallback={<p role="status">{t("Loading USGS stations…", "Cargando estaciones USGS…")}</p>}><UsgsGravityWorkbench es={es} onCurated={() => setSearchParams(current => { const next = new URLSearchParams(current); next.delete("instrument"); return next; }, {replace:true})}/></Suspense>;
  if (searchParams.get("instrument") === "ivrea-gravity") return <Suspense fallback={<p role="status">{t("Loading Ivrea stations…", "Cargando estaciones de Ivrea…")}</p>}><IvreaGravityWorkbench es={es} onCurated={() => setSearchParams(current => { const next = new URLSearchParams(current); next.delete("instrument"); return next; }, {replace:true})}/></Suspense>;
  if (searchParams.get("instrument") === "m02-field-intake") return <Suspense fallback={<p role="status">{t("Loading M02 intake…", "Cargando entrada M02…")}</p>}><M02FieldIntakeWorkbench es={es} onCurated={() => setSearchParams(current => { const next = new URLSearchParams(current); next.delete("instrument"); return next; }, {replace:true})}/></Suspense>;
  if (searchParams.get("instrument") === "truxton-gravity-qc") return <Suspense fallback={<p role="status">{t("Loading Truxton QC…", "Cargando control de Truxton…")}</p>}><TruxtonGravityQcWorkbench es={es} onCurated={() => setSearchParams(current => { const next = new URLSearchParams(current); next.delete("instrument"); return next; }, {replace:true})}/></Suspense>;
  if (searchParams.get("instrument") === "madoi-magnetic") return <Suspense fallback={<p role="status">{t("Loading Madoi survey…", "Cargando levantamiento de Madoi…")}</p>}><MadoiMagneticWorkbench es={es} onCurated={() => setSearchParams(current => { const next = new URLSearchParams(current); next.delete("instrument"); return next; }, {replace:true})}/></Suspense>;
  if (searchParams.get("instrument") === "boulder-uas") return <Suspense fallback={<p role="status">{t("Loading Boulder survey…", "Cargando levantamiento de Boulder…")}</p>}><BoulderUasWorkbench es={es} onCurated={() => setSearchParams(current => { const next = new URLSearchParams(current); next.delete("instrument"); return next; }, {replace:true})}/></Suspense>;
  if (searchParams.get("instrument") === "frenchman-flat") return <Suspense fallback={<div className="page-body wide workbench"><p role="status">{t("Loading measured Frenchman Flat profiles…", "Cargando perfiles medidos de Frenchman Flat…")}</p></div>}><FrenchmanFlatWorkbench es={es} onCurated={() => setSearchParams(current => { const next = new URLSearchParams(current); next.delete("instrument"); return next; }, {replace:true})}/></Suspense>;
  const shellCases: CaseDef[] = (catalog?.cases ?? []).map((c) => ({
    id: c.id,
    name: es ? c.name_es : c.name,
    category: familyLabels[c.family][lang],
    kind: "synthetic",
    anchor: `${c.geometry} · seed ${c.seed}`,
  }));

  const renderInstrument = (id: string, content: ReactNode) => (
    <section className="instrument-main" aria-label={es ? entry?.name_es : entry?.name}>
      {error ? (
        <div role="alert" className="load-state">
          {error}
          <button className="btn" onClick={() => location.reload()}>
            {t("Retry", "Reintentar")}
          </button>
        </div>
      ) : loading || !run || !method ? (
        <div className="load-state" data-state="loading" role="status" aria-live="polite">
          <span className="loading-orbit" />
          {t("Loading numerical result…", "Cargando resultado numérico…")}
        </div>
      ) : (
        <div data-instrument={id} data-state="available">{content}</div>
      )}
    </section>
  );

  return (
    <>
    <CaseWorkbench
      caseId={selected}
      cases={shellCases.length ? {
        cases: shellCases,
        selectedId: selected,
        onSelect: select,
        layout: "select",
        deepLink: true,
        lang: es ? "es" : "en",
        ariaLabel: t("Geological case", "Caso geológico"),
      } : undefined}
      source={run?.provenance.synthetic ? "synthetic" : "real"}
      controls={{ variant, methodId, mode, section, cut, representation, threshold, opacity, survey, angle, angleStep, speed, orbit, frame, modelState, playing, blend, shot, gain, playbackKind }}
      railLabel={t("Geophysical experiment controls", "Controles del experimento geofísico")}
      railWidth={150}
      rail={railOpen ? <aside id="geophysics-control-rail" className={`instrument-sidebar ${controlsOpen ? "expanded" : ""}`}>
        <div className="instrument-brand">
          <span className="small-caps">{entry && familyLabels[entry.family][lang]} / {String((catalog?.cases.findIndex((c) => c.id === selected) ?? 0) + 1).padStart(2, "0")}</span>
          <h1>{es ? entry?.name_es : entry?.name}</h1>
          <button className="btn" type="button" aria-controls="geophysics-control-rail" aria-expanded="true" onClick={() => setRailOpen(false)}>{t("Hide controls", "Ocultar controles")}</button>
        </div>
        {deploymentMode === "single-origin" && <button ref={projectLauncher} className="btn" onClick={() => setProjectsOpen(true)}>{t("Projects & raw data", "Proyectos y datos originales")}</button>}
        <button className="btn" onClick={() => setSearchParams(current => { const next = new URLSearchParams(current); next.set("instrument", "gravity-local"); return next; }, {replace:true})}>{t("Calculate local gravity corrections", "Calcular correcciones gravimétricas locales")}</button>
        <button className="btn" onClick={() => setSearchParams(current => { const next = new URLSearchParams(current); next.set("instrument", "gravity-equivalent"); return next; }, {replace:true})}>{t("Calculate equivalent sources", "Calcular fuentes equivalentes")}</button>
        <button className="btn" onClick={() => setSearchParams(current => { const next = new URLSearchParams(current); next.set("instrument", "gravity-transform"); return next; }, {replace:true})}>{t("Inspect a local M01 transform", "Inspeccionar una transformación M01 local")}</button>
        <button className="btn" onClick={() => setSearchParams(current => { const next = new URLSearchParams(current); next.set("instrument", "ivrea-gravity"); return next; }, {replace:true})}>{t("Explore Ivrea gravity stations", "Explorar estaciones gravimétricas de Ivrea")}</button>
        <button className="btn" onClick={() => setSearchParams(current => { const next = new URLSearchParams(current); next.set("instrument", "truxton-gravity-qc"); return next; }, {replace:true})}>{t("Inspect USGS Truxton gravity QC", "Inspeccionar control gravimétrico USGS de Truxton")}</button>
        <button className="btn" onClick={() => setSearchParams(current => { const next = new URLSearchParams(current); next.set("instrument", "m02-field-intake"); return next; }, {replace:true})}>{t("Inspect supplied M02 field intake", "Inspeccionar entrada de campo M02 aportada")}</button>
        <button className="btn" onClick={() => setSearchParams(current => { const next = new URLSearchParams(current); next.set("instrument", "usgs-gravity"); return next; }, {replace:true})}>{t("Explore USGS gravity repeats", "Explorar repeticiones gravimétricas USGS")}</button>
        <button className="btn" onClick={() => setSearchParams(current => { const next = new URLSearchParams(current); next.set("instrument", "velocity-local"); return next; }, {replace:true})}>{t("Open local velocity result", "Abrir resultado local de velocidad")}</button>
        <button className="btn" onClick={() => setSearchParams(current => { const next = new URLSearchParams(current); next.set("instrument", "segy-qc"); return next; }, {replace:true})}>{t("Inspect local SEG-Y traces", "Inspeccionar trazas SEG-Y locales")}</button>
        <button className="btn" onClick={() => setSearchParams(current => { const next = new URLSearchParams(current); next.set("instrument", "profile-qc"); return next; }, {replace:true})}>{t("Screen local ERT / traveltime profiles", "Controlar perfiles locales ERT / tiempo de viaje")}</button>
        <button className="btn" onClick={() => setSearchParams(current => { const next = new URLSearchParams(current); next.set("instrument", "profile-local"); return next; }, {replace:true})}>{t("Open local ERT / traveltime result", "Abrir resultado local ERT / tiempo de viaje")}</button>
        <button className="btn" onClick={() => setSearchParams(current => { const next = new URLSearchParams(current); next.set("instrument", "fwi-local"); return next; }, {replace:true})}>{t("Open local acoustic FWI result", "Abrir resultado local FWI acústico")}</button>
        <button className="btn" onClick={() => setSearchParams(current => { const next = new URLSearchParams(current); next.set("instrument", "magnetic-local"); return next; }, {replace:true})}>{t("Open local magnetic flight-line processing", "Abrir procesamiento magnético local de líneas de vuelo")}</button>
        <button className="btn" onClick={() => setSearchParams(current => { const next = new URLSearchParams(current); next.set("instrument", "mt-local"); return next; }, {replace:true})}>{t("Screen a local M05 EDI sounding", "Controlar un sondeo EDI local M05")}</button>
        <button className="btn" onClick={() => setSearchParams(current => { const next = new URLSearchParams(current); next.set("instrument", "magnetic-survey-result"); return next; }, {replace:true})}>{t("Inspect a local M04 inversion result", "Inspeccionar un resultado de inversión local M04")}</button>
        <button className="btn" onClick={() => setSearchParams(current => { const next = new URLSearchParams(current); next.set("instrument", "frenchman-flat"); return next; }, {replace:true})}>{t("Explore the USGS Frenchman Flat survey", "Explorar el levantamiento USGS de Frenchman Flat")}</button>
        <button className="btn" onClick={() => setSearchParams(current => { const next = new URLSearchParams(current); next.set("instrument", "boulder-uas"); return next; }, {replace:true})}>{t("Explore USGS Boulder UAS flights", "Explorar vuelos UAS de USGS en Boulder")}</button>
        <button className="btn" onClick={() => setSearchParams(current => { const next = new URLSearchParams(current); next.set("instrument", "madoi-magnetic"); return next; }, {replace:true})}>{t("Explore Madoi magnetic observations", "Explorar observaciones magnéticas de Madoi")}</button>
        <button
          className="btn mobile-controls-toggle"
          aria-expanded={controlsOpen}
          onClick={() => setControlsOpen((v) => !v)}
        >
          {controlsOpen
            ? t("Close experiment controls", "Cerrar controles")
            : t(
                "Experiment & method controls",
                "Controles de experimento y método",
              )}{" "}
          {controlsOpen ? "−" : "+"}
        </button>
        <div className="sidebar-panel-switch" role="group" aria-label={t("Control sections", "Secciones de control")}>
          {([
            ["experiment", t("Experiment", "Experimento")],
            ["replay", t("Replay", "Reproducción")],
            ["evidence", t("Evidence", "Evidencia")],
          ] as const).map(([id, label]) => <button key={id} className={`chip ${sidebarPanel === id ? "on" : ""}`} aria-pressed={sidebarPanel === id} onClick={() => setSidebarPanel(id)}>{label}</button>)}
        </div>
        {sidebarPanel === "experiment" && <>
        <label className="select-control">
          <span>02 / {t("Experiment", "Experimento")}</span>
          <select
            className="select"
            data-control="experiment"
            aria-label={t("Experiment", "Experimento")}
            value={variant}
            onChange={(e) => setVariant(e.target.value)}
          >
            {entry?.variants.map((v) => (
              <option key={v.id} value={v.id}>
                {es ? v.name_es : v.name}
              </option>
            ))}
          </select>
        </label>
        <label className={`select-control ${styles.methodControl}`}>
          <span>03 / {t("Inverse method", "Método inverso")}</span>
          <select
            className="select"
            data-control="inverse-method"
            aria-label={t("Inverse method", "Método inverso")}
            value={methodId}
            onChange={(e) => {
              setMethodId(e.target.value);
              setFrame(0);
              setPlaying(false);
              setModelState("final");
              setPlaybackKind("inverse");
            }}
          >
            {Object.entries(run?.methods ?? {}).map(([id, m]) => (
              <option
                key={id}
                value={id}
                title={methodName(id, es, es ? m.name_es : m.name)}
              >
                {id === "mt-lm"
                  ? t("TRF · bounded LS", "Mínimos cuadrados TRF")
                  : id === "fwi-multiscale"
                    ? t("Acoustic FWI · FC", "FWI acústica · FC")
                    : id === "joint"
                      ? t("Cross-gradient inversion", "Gradiente cruzado")
                  : methodOptionName(id, es, es ? m.name_es : m.name)}
              </option>
            ))}
          </select>
        </label>
        {method && <EvaluationStatus method={method} methodId={methodId} variant={run?.variant} compact />}
        </>}
        {sidebarPanel === "replay" && <>
        <div className="playback">
          <button className="btn" aria-pressed={modelState === "final" && playbackKind === "inverse"} onClick={returnToFinal}>{t("Show final model", "Mostrar modelo final")}</button>
          {run?.family === "seismic" && (
            <>
              <label className="select-control">
                <span>{t("Recorded process", "Proceso registrado")}</span>
                <select
                  className="select"
                  data-control="recorded-process"
                  aria-label={t("Animation process", "Proceso animado")}
                  value={playbackKind}
                  onChange={(e) => {
                    setPlaybackKind(e.target.value);
                    if (e.target.value === "wave") setShot(1); // Stored wavefield is the central shot.
                    setFrame(0);
                    setPlaying(false);
                    setModelState(e.target.value === "wave" ? "final" : "replay");
                  }}
                >
                  <option value="wave">
                    {t("Wave propagation", "Propagación de ondas")}
                  </option>
                  <option value="inverse">
                    {t("Inversion updates", "Actualizaciones inversas")}
                  </option>
                </select>
              </label>
              <Range
                label={t(
                  "Amplitude display gain",
                  "Ganancia visual de amplitud",
                )}
                value={gain}
                min={1}
                max={30}
                unit="×"
                onChange={setGain}
              />
              <small>
                {t(
                  "Fixed gain; colours clip at legend limits.",
                  "Ganancia fija; colores saturan en límites de leyenda.",
                )}
              </small>
            </>
          )}
          <span className="small-caps">
            {run?.family === "seismic" && playbackKind === "wave"
              ? t("WAVE PROPAGATION", "PROPAGACIÓN DE ONDAS")
              : t("INVERSION REPLAY", "REPRODUCCIÓN INVERSA")}
          </span>
          <div className="playback-row">
            <button
              className="btn play-button"
              disabled={count < 2 || loading || reducedMotion || pageHidden}
              aria-label={
                playing ? t("Pause", "Pausar") : t("Play", "Reproducir")
              }
              onClick={() => {
                if (!playing && frame >= count - 1) setFrame(0);
                setPlaying((v) => !v);
                if (playbackKind !== "wave") setModelState("replay");
                setMode("recovered");
              }}
            >
              {playing ? <Pause size={19} /> : <Play size={19} />}
            </button>
            <input
              aria-label={t("Replay frame", "Cuadro de reproducción")}
              type="range"
              className="range"
              data-control="replay-frame"
              min={0}
              max={Math.max(0, count - 1)}
              value={Math.min(frame, Math.max(0, count - 1))}
              disabled={count < 2}
              onChange={(e) => {
                setFrame(+e.target.value);
                setPlaying(false);
                if (playbackKind !== "wave") setModelState("replay");
                setMode("recovered");
              }}
            />
            <output>
              {modelState === "final" && playbackKind !== "wave" ? t("final", "final") : count ? `${frame + 1}/${count}` : t("final", "final")}
            </output>
          </div>
          {reducedMotion && <small>{t("Reduced motion: use the frame slider to inspect stored states.", "Movimiento reducido: use el control de cuadros para inspeccionar estados guardados.")}</small>}
          <small>
            {count === 0
              ? t(
                  "Final prediction; validation history is in Inversion.",
                  "Predicción final; historial de validación en Inversión.",
                )
              : count < 2
                ? t(
                    "This method has a single saved solution.",
                    "Este método tiene una solución guardada.",
                  )
                : t(
                    "Computed states · pause and scrub to inspect",
                    "Estados calculados · pause e inspeccione",
                  )}
          </small>
        </div>
        <div className="sidebar-actions">
          <button
            className="btn"
            onClick={() => {
              setReset((n) => n + 1);
              setAngle(0);
              setFrame(0);
              setPlaying(false);
              setOrbit(false);
              returnToFinal();
              setCut(960);
              setOpacity(1);
            }}
          >
            <RotateCcw size={14} />
            {t("Reset view", "Restablecer vista")}
          </button>
          <button className="btn" onClick={exportRun} disabled={!run}>
            <Download size={14} />
            {t("Export run", "Exportar ejecución")}
          </button>
        </div>
        {method && <EvaluationStatus method={method} methodId={methodId} variant={run?.variant} compact />}
        </>}
        {sidebarPanel === "evidence" && <>
        <div className="case-question">
          <span>{t("Case hypothesis", "Hipótesis del caso")}</span>
          <p>{lesson.question[lang]}</p>
        </div>
        <div className="source-caption">
          <span className="source-dot" />
          {run?.provenance.synthetic ? t("Constructed synthetic target", "Objetivo sintético construido") : t("External observations", "Observaciones externas")}
          <small>
            {run?.engine} · {run?.provenance?.version}
            <br />
            {t(
              "Offline solve / interactive inspection",
              "Cálculo offline / inspección interactiva",
            )}
          </small>
          {run && <p>{provenanceDescription(run, es)}</p>}
          {method && <EvaluationStatus method={method} methodId={methodId} variant={run?.variant} />}
        </div>
        </>}
      </aside> : <button className="btn" type="button" aria-controls="geophysics-control-rail" aria-expanded="false" onClick={() => setRailOpen(true)}>{t("Experiment controls", "Controles del experimento")}</button>}
      onGroupChange={(group) => {
        setScientificView(group);
        setRailOpen(false);
      }}
      groups={run && method ? [
        {
          id: "model",
          label: { en: "Model", es: "Modelo" },
          content: renderInstrument("model-view", <>
            {run?.family !== "learned" && !physical && <p className="plot-note" role="status">{playbackKind === "wave" && run?.family === "seismic" ? t("Synthetic-target wavefield; not propagation in the recovered model.", "Campo de ondas del objetivo sintético; no propagación en el modelo recuperado.") : displayedState}. {t("Data predictions and evaluation remain at the selected final model.", "Las predicciones y la evaluación corresponden al modelo final seleccionado.")}</p>}
            {earth}
          </>),
        },
        ...(run?.family === "joint" ? [{
          id: "supplied-joint-method",
          label: { en: "Joint theory", es: "Teoría conjunta" },
          content: renderInstrument("joint-theory", <>
            {run.survey?.observed && Array.isArray(method?.predicted) && typeof method.predicted[0] === "number" && <Plot
              title={t("Supplied gravity observations and selected-model response", "Observaciones gravimétricas suministradas y respuesta del modelo seleccionado")}
              x={indices(run.survey.observed.length)}
              series={[{ name: t("Observed", "Observado"), values: run.survey.observed, points: true }, { name: t("Selected-model prediction", "Predicción del modelo seleccionado"), values: method.predicted as number[] }]}
              xLabel={t("Original gravity station index [1]", "Índice original de estación gravimétrica [1]")}
              yLabel={run.data_units}
            />}
            <M11ScientificCourse />
          </>),
        }] : []),
        {
          id: "observations",
          label: { en: "Data", es: "Datos" },
          content: renderInstrument("data-view", <div className="evidence-layout">
            <div className="data-view-tools">
              <p className="plot-note">{t("Predictions and residuals use the final model, not the replay frame.", "Las predicciones y los residuos usan el modelo final, no el fotograma reproducido.")}</p>
              {run?.family === "seismic" && <label className="inline-control">{t("Source position", "Posición de fuente")}<select className="select" data-control="source-position" value={shot} onChange={(e) => { if (playbackKind === "wave") returnToFinal(); setShot(+e.target.value); }}>{run.sources!.map((p, i) => <option key={i} value={i}>S{i + 1} · {p[0]} m</option>)}</select></label>}
            </div>
            {measurements}
          </div>),
        },
        {
          id: "recovery",
          label: { en: "Inversion", es: "Inversión" },
          content: renderInstrument("inversion-view", <div className="evidence-layout">{recovery}<TargetEvidence run={run!} methodId={methodId} /><UncertaintyView run={run!} method={method!} section={section} /></div>),
        },
        {
          id: "question",
          label: { en: "Analysis", es: "Análisis" },
          content: renderInstrument("analysis-view", <div className="context-view">
            <section className="case-evidence" aria-label={t("Observed and modelled evidence", "Evidencia observada y modelada")}>
              <h3 className="case-evidence-title">{t("Observed data and selected-model response", "Datos observados y respuesta del modelo seleccionado")}</h3>
              {measurements}
            </section>
            <span className="small-caps">{t("Experimental conditions", "Condiciones experimentales")}</span>
            <h2>{lesson.question[lang]}</h2>
            <p>{lesson.read[lang]}</p>
            <h3>{t("Selected result", "Resultado seleccionado")}</h3>
            <p>{methodName(methodId, es)} · {es ? artifact?.name_es : artifact?.name}</p>
            <TargetEvidence run={run!} methodId={methodId} />
            <EvidenceMetrics run={run!} methodId={methodId} />
            <h3>{t("Recorded trajectory", "Trayectoria registrada")}</h3>
            <p>{historyInfo(methodId, es).description}</p>
            <div className="investigation">
              <span>01</span>
              <div><h3>{t("Comparison protocol", "Protocolo de comparación")}</h3><p>{lesson.try[lang]}</p></div>
            </div>
            <div className="investigation">
              <span>02</span>
              <div><h3>{t("Limits of interpretation", "Límites de interpretación")}</h3><p>{lesson.limit[lang]}</p></div>
            </div>
            <dl className="parameter-ledger">
              {Object.entries(run!.parameters).map(([k, v]) => (
                <div key={k}>
                  <dt>{({
                    contrast: t("Property contrast factor", "Factor de contraste"),
                    noise: t("Noise condition", "Condición de ruido"),
                    height: t("Receiver height · m", "Altura de receptores · m"),
                    inclination: t("Inclination · °", "Inclinación · °"),
                    beta: t("Regularization β", "Regularización β"),
                    frequency: t("Source frequency · Hz", "Frecuencia de fuente · Hz"),
                    receivers: t("Receiver count", "Cantidad de receptores"),
                    coverage: t("Coverage fraction", "Fracción de cobertura"),
                    coupling: t("Structural coupling λ", "Acoplamiento estructural λ"),
                  } as Record<string, string>)[k] ?? k}</dt>
                  <dd>{typeof v === "number" ? format(v) : typeof v === "boolean" ? v ? t("Yes", "Sí") : t("No", "No") : Array.isArray(v) ? v.map(format).join(", ") : parameterText(k, v, es)}</dd>
                </div>
              ))}
            </dl>
            <p className="plot-note">{t("Deterministic seed", "Semilla determinista")}: {run!.seed} · SHA-256 <code>{artifact?.sha256}</code></p>
          </div>),
        },
      ] : [{
        id: "model",
        label: { en: "Model", es: "Modelo" },
        content: renderInstrument("model-view", null),
      }]}
      context={{
        label: { en: "Interpretation", es: "Interpretación" },
        content: <div className="context-view">
          {measurements && <section className="case-evidence" aria-label={t("Observed and modelled evidence", "Evidencia observada y modelada")}>
            <h3 className="case-evidence-title">{t("Observed data and selected-model response", "Datos observados y respuesta del modelo seleccionado")}</h3>
            {measurements}
          </section>}
          <h2>{lesson.question[lang]}</h2>
          <p>{lesson.read[lang]}</p>
          <p>{lesson.limit[lang]}</p>
        </div>,
      }}
      focus={{
        // CaseWorkbench owns the selected group's content in Focus as well as in the App.
        railLayout: "disclosure",
        title: { en: entry?.name ?? "Geophysical case", es: entry?.name_es ?? "Caso geofísico" },
        onChange: (open) => {
          setRailOpen(open);
          setControlsOpen(open);
        },
      }}
    />
    {projectsOpen && <ProjectDrawer es={es} onClose={closeProjects} onOpenWorkbench={id => { selectProcessingProject(id); setProjectsOpen(false); }} />}
    </>
  );
}
