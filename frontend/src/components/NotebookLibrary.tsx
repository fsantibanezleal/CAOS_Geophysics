import { useEffect, useState } from "react";
import { useSearchParams } from "react-router";
import { useShellLang } from "@fasl-work/caos-app-shell";
import coverage from "../../../docs/validation/source-content-coverage.json";
import { WikiBody } from "./MethodsWiki";

type Cell = { cell_type: string; source: string[] | string; outputs?: {
  output_type: string; text?: string[] | string; data?: Record<string, string[] | string>;
}[] };
type Notebook = { cells: Cell[] };
const notebooks = import.meta.glob("../../../notebooks/{en,es}/**/*.ipynb", {
  query: "?raw", import: "default",
}) as Record<string, () => Promise<string>>;
const text = (value?: string[] | string) => Array.isArray(value) ? value.join("") : value ?? "";

/** Read the committed lesson and its recorded outputs without executing notebook code. */
export function NotebookLibrary() {
  const es = useShellLang() === "es";
  const t = (en: string, sp: string) => es ? sp : en;
  const [params, setParams] = useSearchParams();
  const selected = params.get("lesson") ?? coverage.notebooks[0].en;
  const [query, setQuery] = useState("");
  const [loaded, setLoaded] = useState<{ path: string; notebook: Notebook } | null>(null);
  const [errorPath, setErrorPath] = useState("");
  const entry = coverage.notebooks.find(item => item.en === selected) ?? coverage.notebooks[0];
  const select = (lesson: string) => {
    const next = new URLSearchParams(params);
    next.set("lesson", lesson);
    setParams(next, { replace: true });
  };
  const path = es ? entry.es : entry.en;
  const notebook = loaded?.path === path ? loaded.notebook : null;
  const failed = errorPath === path;
  useEffect(() => {
    let active = true;
    setLoaded(null); setErrorPath("");
    const load = Object.entries(notebooks).find(([key]) => key.endsWith("/" + path))?.[1];
    if (!load) { setErrorPath(path); return; }
    load().then(raw => {
      const parsed = JSON.parse(raw) as Notebook;
      if (!Array.isArray(parsed.cells)) throw new Error("Invalid notebook");
      if (active) setLoaded({ path, notebook: parsed });
    }).catch(() => { if (active) setErrorPath(path); });
    return () => { active = false; };
  }, [path]);
  const normalized = (s: string) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const matches = coverage.notebooks.filter(item => normalized([item.title, ...item.methods, item.en].join(" ")).includes(normalized(query.trim())));
  return <section className="method-article" aria-labelledby="notebook-library-title">
    <h2 id="notebook-library-title">{t("Notebook library", "Biblioteca de cuadernos")}</h2>
    <p>{t("Read the committed lessons and recorded outputs. Run the code locally with the documented environment.",
      "Consulte las lecciones y salidas registradas. Ejecute el código localmente con el entorno documentado.")}</p>
    <label className="select-control"><span>{t("Search lessons or method IDs", "Buscar lecciones o métodos")}</span>
      <input type="search" className="select" value={query} onChange={e => setQuery(e.target.value)} />
    </label>
    <label className="select-control"><span>{t("Notebook", "Cuaderno")}</span>
      <select className="select" value={entry.en} onChange={e => select(e.target.value)}>
        {!matches.some(item => item.en === entry.en) && <option value={entry.en}>{entry.title}</option>}
        {matches.map(item => <option key={item.en} value={item.en}>{item.title}</option>)}
      </select>
    </label>
    <p role="status">{matches.length} / {coverage.notebooks.length} {t("lessons", "lecciones")}</p>
    <p><a className="btn" href={`https://github.com/fsantibanezleal/CAOS_Geophysics/blob/main/${path}`}>{t("Open notebook source", "Abrir código del cuaderno")}</a></p>
    {failed && <p role="alert">{t("The notebook could not be loaded.", "No se pudo cargar el cuaderno.")}</p>}
    {!notebook && !failed && <p>{t("Loading notebook…", "Cargando cuaderno…")}</p>}
    {notebook && <article aria-label={entry.title} data-notebook-path={path}>{notebook.cells.map((cell, index) => cell.cell_type === "markdown"
      ? <div key={index}><WikiBody body={text(cell.source)} chapter={`https://github.com/fsantibanezleal/CAOS_Geophysics/blob/main/${path}`} es={es} /></div>
      : cell.cell_type === "code" ? <div key={index}>
        <pre className="codeblock"><code>{text(cell.source)}</code></pre>
        {cell.outputs?.map((output, i) => {
          const png = text(output.data?.["image/png"]);
          const plain = text(output.text ?? output.data?.["text/plain"]);
          return png ? <img key={i} alt={t("Recorded notebook figure", "Figura registrada del cuaderno")} src={"data:image/png;base64," + png.replace(/\s/g, "")} style={{ maxWidth: "100%" }} />
            : plain ? <pre className="codeblock" key={i}>{plain}</pre> : null;
        })}
    </div> : null)}</article>}
  </section>;
}
