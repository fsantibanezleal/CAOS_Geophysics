import { useEffect, useMemo, useRef, useState } from "react";
import { useShellLang } from "@fasl-work/caos-app-shell";
import ledger from "../../../data/source-ledger.json";
import linkAudit from "../../../docs/validation/source-link-reachability.json";
import { sourceRightsEs } from "../source-rights-es";
import { acquisitionEs, sourceContentEs, sourceQuantityEs } from "../source-content-es";
import { BROWSER_SOURCE_LIMIT, verifyLocalSource, type SourceVerification } from "../lib/source-verification";
import { VerifiedSourceDownload } from "./VerifiedSourceDownload";

type Source = {
  source_id: string;
  name: string;
  provider: string;
  provider_url: string;
  object_url?: string | null;
  object_label?: string;
  object_label_es?: string;
  acquisition: string;
  format: string;
  quantity?: string;
  value_unit?: string;
  coordinate_convention?: string;
  expected_bytes?: number | null;
  sha256?: string | null;
  raw_path?: string | null;
  data_size_note?: string;
  size_summary?: string;
  size_summary_es?: string;
  datasets?: Array<{ name: string; size: string; training: number; validation: number; input_shape: string; output_shape: string }>;
  rights_decision: "mirror" | "provider-link-only" | "derivative-only" | "forbidden";
  rights_statement: string;
  citation: string;
  use: string;
};

const sources = (ledger as { sources: Source[] }).sources;
const quantities = [...new Set(sources.map(item => item.quantity).filter((value): value is string => !!value))].sort();
const formats = [...new Set(sources.map(item => item.format))].sort();
const acquisitionModes = [...new Set(sources.map(item => item.acquisition))].sort();
const searchTermsEs: [RegExp, string][] = [
  [/gravity|gravimetr/gi, "gravedad gravimetria"], [/magnetic/gi, "magnetico magnetismo"],
  [/traveltime|travel.time/gi, "tiempo viaje"], [/waveform|seismic/gi, "forma onda sismica"],
  [/resistivity/gi, "resistividad"], [/synthetic/gi, "sintetico"], [/field/gi, "campo"],
];
export function filterSources(query: string, right: string, quantity: string, format: string, acquisition: string, spanish: boolean) {
  const locale = spanish ? "es-CL" : "en-US";
  const normalize = (s: string) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLocaleLowerCase(locale);
  const terms = normalize(query).trim().split(/\s+/).filter(Boolean);
  return sources.filter(item => {
    if (right !== "all" && item.rights_decision !== right || quantity !== "all" && item.quantity !== quantity ||
        format !== "all" && item.format !== format || acquisition !== "all" && item.acquisition !== acquisition) return false;
    const original = [item.name, item.provider, item.source_id, item.format, item.quantity, item.value_unit,
      item.coordinate_convention, item.use, item.rights_statement, item.citation, item.data_size_note,
      sourceRightsEs[item.source_id], sourceContentEs[item.source_id]?.name, sourceContentEs[item.source_id]?.use,
      JSON.stringify(item.datasets ?? [])].join(" ");
    const translated = spanish ? searchTermsEs.filter(([pattern]) => { pattern.lastIndex = 0; return pattern.test(original); })
      .map(([, words]) => words).join(" ") : "";
    const facetLabels = spanish ? `${sourceQuantityEs[item.quantity ?? ""] ?? ""} ${acquisitionEs[item.acquisition] ?? ""}` : "";
    const haystack = normalize(`${original} ${translated} ${facetLabels}`);
    return terms.every(term => haystack.includes(term));
  });
}
type LinkObservation = { source_id: string; field: string; state: string; http_status?: number; url: string };
const linkObservations = [...linkAudit.links, ...linkAudit.follow_up.flatMap(run => run.links)] as LinkObservation[];
function linkObservation(id: string, field: string, url: string) {
  return linkObservations.filter(row => row.source_id === id && row.field === field && row.url === url).at(-1);
}
const text = (en: string, es: string, spanish: boolean) => spanish ? es : en;
const rightsLabels = {
  mirror: ["Redistribution permitted", "Redistribución permitida"],
  "provider-link-only": ["Provider link only", "Solo enlace al proveedor"],
  "derivative-only": ["Reviewed derivative only", "Solo derivado revisado"],
  forbidden: ["No reuse", "Sin reutilización"],
} as const;

function spanishRights(statement: string) {
  return statement.split(/(CC BY-NC-SA 4\.0|CC BY 4\.0|CC0 1\.0)/g).map((part, index) =>
    index % 2 ? <span key={index} translate="no">{part}</span> : part);
}

function byteLabel(value: number, spanish: boolean) {
  const locale = spanish ? "es-CL" : "en-US";
  const exact = new Intl.NumberFormat(locale).format(value);
  const scale = value >= 1_000_000_000 ? 1_000_000_000 : value >= 1_000_000 ? 1_000_000 : value >= 1_000 ? 1_000 : 1;
  const unit = scale === 1_000_000_000 ? "GB" : scale === 1_000_000 ? "MB" : scale === 1_000 ? "kB" : "B";
  const human = new Intl.NumberFormat(locale, { maximumFractionDigits: 1 }).format(value / scale);
  return `${exact} B · ${human} ${unit}`;
}

function LocalSourceCheck({ item, spanish }: { item: Source; spanish: boolean }) {
  const [result, setResult] = useState<SourceVerification | "checking" | "error" | null>(null);
  const generation = useRef(0);
  useEffect(() => () => { generation.current++; }, []);
  const labels: Record<SourceVerification | "checking" | "error", [string, string]> = {
    verified: ["Size and SHA-256 match the pinned source.", "Tamaño y SHA-256 coinciden con la fuente fijada."],
    size_mismatch: ["File size differs from the pinned source.", "El tamaño difiere de la fuente fijada."],
    hash_mismatch: ["SHA-256 differs from the pinned source.", "El SHA-256 difiere de la fuente fijada."],
    unsupported: ["This source cannot be checked in the browser.", "Esta fuente no se puede verificar en el navegador."],
    checking: ["Checking local bytes…", "Verificando bytes locales…"],
    error: ["Local verification failed. Select the file again.", "Falló la verificación local. Seleccione el archivo nuevamente."],
  };
  if (!item.sha256 || !item.expected_bytes || item.expected_bytes > BROWSER_SOURCE_LIMIT) return null;
  return <details>
    <summary>{text("Verify a local original", "Verificar un original local", spanish)}</summary>
    <p>{text("The file stays in this browser. This checks byte identity only.", "El archivo permanece en este navegador. Solo se verifica la identidad de los bytes.", spanish)}</p>
    <label className="select-control"><span>{text("Select original file", "Seleccionar archivo original", spanish)}</span>
      <input type="file" className="select" onChange={async event => {
        const current = ++generation.current;
        const file = event.currentTarget.files?.[0];
        setResult(file ? "checking" : null);
        if (!file) return;
        try {
          const outcome = await verifyLocalSource(file, item);
          if (generation.current === current) setResult(outcome);
        } catch { if (generation.current === current) setResult("error"); }
      }} />
    </label>
    {result && <p role="status">{labels[result][spanish ? 1 : 0]}</p>}
  </details>;
}

export function SourceLibrary() {
  const spanish = useShellLang() === "es";
  const [query, setQuery] = useState("");
  const [right, setRight] = useState("all");
  const [quantity, setQuantity] = useState("all"), [format, setFormat] = useState("all"), [acquisition, setAcquisition] = useState("all");
  const filtered = useMemo(() => filterSources(query, right, quantity, format, acquisition, spanish),
    [query, right, quantity, format, acquisition, spanish]);

  return <section className="source-library" data-testid="source-library">
    <header className="page-head">
      <h2>{text("Research data sources", "Fuentes de datos de investigación", spanish)}</h2>
      <p className="lede">{text(
        "Browse the pinned sources used by the methods and lessons. Rights describe what this project may redistribute; they do not replace a provider's terms or grant access to restricted material.",
        "Explore las fuentes fijadas que usan los métodos y las lecciones. Los derechos describen qué puede redistribuir este proyecto; no reemplazan los términos del proveedor ni otorgan acceso a material restringido.",
        spanish,
      )}</p>
    </header>
    <div className="processing-run-form">
      <label className="select-control">
        <span>{text("Search sources", "Buscar fuentes", spanish)}</span>
        <input className="select" type="search" value={query} onChange={(event) => setQuery(event.target.value)}
          placeholder={text("Name, provider, method or citation", "Nombre, proveedor, método o cita", spanish)} />
      </label>
      {([
        [text("Physical quantity", "Magnitud física", spanish), quantity, setQuantity, quantities],
        [text("File format", "Formato de archivo", spanish), format, setFormat, formats],
        [text("Acquisition", "Adquisición", spanish), acquisition, setAcquisition, acquisitionModes],
      ] as const).map(([label, value, setValue, options]) => <label className="select-control" key={label}>
        <span>{label}</span><select className="select" value={value} onChange={event => setValue(event.target.value)}>
          <option value="all">{text("All", "Todas", spanish)}</option>
          {options.map(option => <option key={option} value={option}>{spanish ? sourceQuantityEs[option] ?? acquisitionEs[option] ?? option : option}</option>)}
        </select>
      </label>)}
      <button className="btn" type="button" onClick={() => { setQuery(""); setRight("all"); setQuantity("all"); setFormat("all"); setAcquisition("all"); }}>
        {text("Clear filters", "Limpiar filtros", spanish)}
      </button>
      <label className="select-control">
        <span>{text("Reuse decision", "Decisión de reutilización", spanish)}</span>
        <select className="select" value={right} onChange={(event) => setRight(event.target.value)}>
          <option value="all">{text("All decisions", "Todas las decisiones", spanish)}</option>
          {Object.entries(rightsLabels).map(([id, label]) => <option key={id} value={id}>{label[spanish ? 1 : 0]}</option>)}
        </select>
      </label>
    </div>
    <p role="status" aria-live="polite">{text("Showing", "Mostrando", spanish)} {filtered.length} / {sources.length} {text("source records", "registros de fuentes", spanish)}</p>
    <div className="table-scroll">
      <table className="cmp-table">
        <thead><tr>
          <th scope="col">{text("Source and question", "Fuente y pregunta", spanish)}</th>
          <th scope="col">{text("Format and size", "Formato y tamaño", spanish)}</th>
          <th scope="col">{text("Reuse", "Reutilización", spanish)}</th>
          <th scope="col">{text("Provenance", "Procedencia", spanish)}</th>
        </tr></thead>
        <tbody>{filtered.map((item) => <tr key={item.source_id} data-source-id={item.source_id}>
          <th scope="row">
            <strong>{spanish ? sourceContentEs[item.source_id]?.name ?? item.name : item.name}</strong><br />
            <span>{item.provider} · <code>{item.source_id}</code></span>
            {item.quantity && <p>{spanish ? sourceQuantityEs[item.quantity] ?? item.quantity : item.quantity}{item.value_unit ? ` · ${item.value_unit}` : ""}</p>}
            <p>{spanish ? sourceContentEs[item.source_id]?.use ?? item.use : item.use}</p>
            <p lang="en" translate="no">{item.citation}</p>
            {item.datasets?.length ? <details><summary>{text("Published subsets, sizes and array shapes", "Subconjuntos, tamaños y formas publicadas", spanish)}</summary><ul>{item.datasets.map(dataset =>
              <li key={dataset.name}><strong>{dataset.name}</strong> · {dataset.size} · {text("train", "entrenamiento", spanish)} {dataset.training.toLocaleString(spanish ? "es-CL" : "en-US")} / {text("validation", "validación", spanish)} {dataset.validation.toLocaleString(spanish ? "es-CL" : "en-US")}<br />{text("data", "datos", spanish)} <code>{dataset.input_shape}</code> → {text("velocity model", "modelo de velocidad", spanish)} <code>{dataset.output_shape}</code></li>
            )}</ul></details> : null}
            <p><a href={item.provider_url} target="_blank" rel="noreferrer">{text("Provider record", "Registro del proveedor", spanish)}</a>
              {item.object_url && <> · <a href={item.object_url} target="_blank" rel="noreferrer">{spanish ? item.object_label_es ?? "Archivo fuente" : item.object_label ?? "Source file"}</a></>}</p>
            <details><summary>{text("Link reachability evidence", "Evidencia de acceso a enlaces", spanish)}</summary>
              {[ ["provider_url", item.provider_url], ["object_url", item.object_url] ].map(([field, url]) => {
                if (!url) return null;
                const observation = linkObservation(item.source_id, field!, url);
                return <p key={field}>{field === "provider_url" ? text("Provider", "Proveedor", spanish) : text("Object", "Objeto", spanish)} · {observation?.state === "reachable"
                  ? text("HTTP reachable", "HTTP accesible", spanish) : text("Unconfirmed", "Sin confirmar", spanish)}{observation?.http_status ? ` · HTTP ${observation.http_status}` : ""}</p>;
              })}
              <p>{text("Recorded link check only. Download and verify the pinned hash to establish byte identity.", "Solo se registró el acceso al enlace. Descargue y verifique el hash fijado para establecer la identidad de bytes.", spanish)} · {linkAudit.checked_at_utc}</p>
            </details>
          </th>
          <td>{item.format}<br />{item.expected_bytes ? byteLabel(item.expected_bytes, spanish) : item.acquisition === "generated" ? text("Generated locally", "Generado localmente", spanish) : spanish ? item.size_summary_es ?? item.size_summary ?? text("No fixed object size", "Sin tamaño fijo de objeto", spanish) : item.size_summary ?? text("No fixed object size", "Sin tamaño fijo de objeto", spanish)}
            {item.data_size_note && <details><summary>{text("Size and retrieval notes", "Notas de tamaño y recuperación", spanish)}</summary><p>{item.data_size_note}</p></details>}</td>
          <td><strong>{rightsLabels[item.rights_decision][spanish ? 1 : 0]}</strong><br />
            {spanish ? spanishRights(sourceRightsEs[item.source_id] ?? "Consulte la declaración original de derechos.") : item.rights_statement}
            {spanish && <details><summary>Declaración original</summary><p lang="en" translate="no">{item.rights_statement}</p></details>}
          </td>
          <td>{item.sha256 ? <><span>{text("Pinned source SHA-256", "SHA-256 fijado de la fuente", spanish)}</span><br /><code>{item.sha256}</code></> : item.acquisition === "generated" ? text("No external source bytes", "Sin bytes de fuente externa", spanish) : text("No locally pinned bytes or digest", "Bytes y hash sin fijar localmente", spanish)}<br />
            <LocalSourceCheck item={item} spanish={spanish} />
            <VerifiedSourceDownload source={item} spanish={spanish} />
            {item.acquisition === "fetch"
              ? <span>{text("Local acquisition: ", "Adquisición local: ", spanish)}<code>data-pipeline/acquire.py --source-id {item.source_id}</code></span>
              : item.acquisition === "manual"
                ? <span>{text("After downloading from the provider: ", "Después de descargar del proveedor: ", spanish)}<code>data-pipeline/acquire.py --source-id {item.source_id} --file &lt;downloaded-file&gt;</code></span>
                : item.acquisition === "provider-link"
                  ? <span>{text("Provider link only; generic acquisition is not enabled.", "Solo enlace al proveedor; la adquisición genérica no está habilitada.", spanish)}</span>
                  : <span>{item.acquisition}</span>}
            {item.raw_path && <><br /><span>{text("External storage key: ", "Clave de almacenamiento externo: ", spanish)}<code>{item.raw_path}</code></span></>}
          </td>
        </tr>)}</tbody>
      </table>
    </div>
    {filtered.length === 0 && <p className="project-note">{text("No sources match those filters.", "Ninguna fuente coincide con esos filtros.", spanish)}</p>}
    <p className="project-note">{text(
      "The source ledger is versioned with the repository. Acquisition verifies the declared bytes and hash, preserves the original outside the application checkout and refuses unreviewed hosts or redirects. A provider link is not a statement that a file is mirrored here.",
      "El registro de fuentes se versiona con el repositorio. La adquisición verifica bytes y hash declarados, conserva el original fuera del checkout y rechaza hosts o redirecciones no revisados. Un enlace al proveedor no significa que el archivo esté alojado aquí.",
      spanish,
    )} <a href="https://github.com/fsantibanezleal/CAOS_Geophysics/blob/main/docs/guides/05_sources.md">{text("Acquisition and processing guide", "Guía de adquisición y procesamiento", spanish)}</a></p>
  </section>;
}
