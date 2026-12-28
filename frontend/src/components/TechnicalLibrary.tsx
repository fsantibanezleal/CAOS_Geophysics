import { useEffect, useState } from "react";
import { useSearchParams } from "react-router";
import { useShellLang } from "@fasl-work/caos-app-shell";
import { WikiBody } from "./MethodsWiki";

const files = import.meta.glob("../../../docs/{guides,data-contract,architecture,es/guides}/**/*.md", {
  query: "?raw", import: "default",
}) as Record<string, () => Promise<string>>;
const contracts = import.meta.glob("../../../docs/design/features/joint-survey-inversion/contracts.md", {
  query: "?raw", import: "default",
}) as Record<string, () => Promise<string>>;
const documents = Object.entries({ ...files, ...contracts }).map(([key, load]) => {
  const path = key.slice(key.indexOf("docs/"));
  return { path, load, title: path.split("/").at(-1)!.replace(/\.md$/, "").replace(/[_-]+/g, " ") };
}).sort((a, b) => a.path.localeCompare(b.path));
const source = "https://github.com/fsantibanezleal/CAOS_Geophysics/blob/main/";

/** Browse the versioned operating and contract documentation from the application. */
export function TechnicalLibrary() {
  const es = useShellLang() === "es";
  const t = (en: string, sp: string) => es ? sp : en;
  const [params, setParams] = useSearchParams();
  const [query, setQuery] = useState("");
  const [loaded, setLoaded] = useState<{ path: string; body: string } | null>(null);
  const [errorPath, setErrorPath] = useState("");
  const current = documents.find(doc => doc.path === params.get("doc"))
    ?? documents.find(doc => doc.path === "docs/data-contract/01_source-to-result.md")!;
  const matches = documents.filter(doc => (doc.path + " " + doc.title).toLowerCase().includes(query.trim().toLowerCase()));
  useEffect(() => {
    let active = true;
    setLoaded(null); setErrorPath("");
    current.load().then(body => { if (active) setLoaded({ path: current.path, body }); })
      .catch(() => { if (active) setErrorPath(current.path); });
    return () => { active = false; };
  }, [current]);
  function select(path: string) {
    const next = new URLSearchParams(params);
    next.set("doc", path);
    setParams(next, { replace: true });
  }
  return <section className="method-article" aria-labelledby="technical-library-title">
    <h2 id="technical-library-title">{t("Technical reference", "Referencia técnica")}</h2>
    <p>{t("Read the versioned data contracts, architecture and operating guides. Most operational guides are in English.",
      "Consulte los contratos de datos, la arquitectura y las guías operativas versionadas. La mayoría de las guías operativas están en inglés.")}</p>
    <label className="select-control"><span>{t("Search reference files", "Buscar archivos de referencia")}</span>
      <input type="search" className="select" value={query} onChange={e => setQuery(e.target.value)} />
    </label>
    <label className="select-control"><span>{t("Document", "Documento")}</span>
      <select className="select" value={current.path} onChange={e => select(e.target.value)}>
        {!matches.includes(current) && <option value={current.path}>{current.title}</option>}
        {matches.map(doc => <option key={doc.path} value={doc.path}>{doc.path}</option>)}
      </select>
    </label>
    <p><a className="btn" href={source + current.path}>{t("Open document source", "Abrir documento fuente")}</a></p>
    {errorPath === current.path ? <p role="alert">{t("Document could not be loaded.", "No se pudo cargar el documento.")}</p>
      : loaded?.path !== current.path ? <p role="status">{t("Loading document…", "Cargando documento…")}</p>
      : <article data-document-path={current.path}><WikiBody body={loaded.body} chapter={source + current.path} es={es} /></article>}
  </section>;
}
