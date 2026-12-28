import { Fragment, useState } from "react";
import { useSearchParams } from "react-router";
import { Equation, InlineMath, useShellLang } from "@fasl-work/caos-app-shell";
import { referenceRoute } from "../lib/reference-links";
import a from "../../../docs/wiki/methods/m01-m06.md?raw";
import b from "../../../docs/wiki/methods/m07-m13.md?raw";
import aEs from "../../../docs/wiki/methods/m01-m06.es.md?raw";
import bEs from "../../../docs/wiki/methods/m07-m13.es.md?raw";

const origin = "https://github.com/fsantibanezleal/CAOS_Geophysics/blob/main/docs/wiki/methods/";
const localFigures = import.meta.glob("../../../docs/**/*.svg", { query: "?url", import: "default", eager: true }) as Record<string, string>;
export function wikiSections(first: string, second: string) {
  return [first, second].flatMap(text => text.split(/(?=^## M\d{2}\.)/m)
    .filter(part => /^## M\d{2}\./.test(part)).map(part => {
      const end = part.search(/^## (?!M\d{2}\.)/m);
      const body = (end < 0 ? part : part.slice(0, end)).trim();
      const [title, ...lines] = body.split("\n");
      return { id: title.slice(3, 6), title: title.slice(3).trim(), body: lines.join("\n").trim() };
    }));
}

function inline(text: string, chapter: string) {
  const pattern = /(!\[[^\]]*\]\([^)]+\)|\\\([^\n]*?\\\)|\$[^$\n]+\$|\x60[^\x60]+\x60|\*\*[^*]+\*\*|\[[^\]]+\]\([^)]+\))/g;
  const nodes = []; let last = 0, match: RegExpExecArray | null;
  while ((match = pattern.exec(text))) {
    nodes.push(text.slice(last, match.index));
    const token = match[0], key = match.index;
    if (token.startsWith("![")) {
      const image = /^!\[([^\]]*)\]\(([^)]+)\)$/.exec(token)!;
      const base = chapter.startsWith("https://") ? chapter : origin + chapter;
      try {
        const url = new URL(image[2], base);
        if (url.hostname === "github.com" && url.pathname.startsWith("/fsantibanezleal/CAOS_Geophysics/blob/main/")) {
          url.hostname = "raw.githubusercontent.com";
          url.pathname = url.pathname.replace("/blob/main/", "/main/");
        }
        const local = Object.entries(localFigures).find(([path]) => path.endsWith("/" + url.pathname.split("/main/").at(-1)))?.[1];
        nodes.push(url.protocol === "https:" ? <img key={key} src={local ?? url.href} alt={image[1]} loading="lazy" style={{ maxWidth: "100%" }} /> : image[1]);
      } catch { nodes.push(image[1]); }
    }
    else if (token.startsWith("\\(")) nodes.push(<InlineMath key={key} tex={token.slice(2, -2)} />);
    else if (token.startsWith("$")) nodes.push(<InlineMath key={key} tex={token.slice(1, -1)} />);
    else if (token.startsWith("\x60")) nodes.push(<code key={key}>{token.slice(1, -1)}</code>);
    else if (token.startsWith("**")) nodes.push(<strong key={key}>{token.slice(2, -2)}</strong>);
    else {
      const link = /^\[([^\]]+)\]\(([^)]+)\)$/.exec(token)!;
      try {
        const url = new URL(link[2], chapter.startsWith("https://") ? chapter : origin + chapter);
        nodes.push(url.protocol === "https:" ? <a key={key} href={referenceRoute(url) ?? url.href}>{link[1]}</a> : link[1]);
      } catch { nodes.push(link[1]); }
    }
    last = pattern.lastIndex;
  }
  nodes.push(text.slice(last));
  return nodes;
}

export function WikiBody({ body, chapter, es }: { body: string; chapter: string; es: boolean }) {
  const blocks = body.split(/(\x60\x60\x60[\s\S]*?\x60\x60\x60|\\\[[\s\S]*?\\\]|\$\$[\s\S]*?\$\$)/);
  return <>{blocks.map((block, index) => {
    if (block.startsWith("\x60\x60\x60")) return <pre className="codeblock" key={index}><code>{block.replace(/^\x60\x60\x60[^\n]*\n/, "").replace(/\x60\x60\x60$/, "").trimEnd()}</code></pre>;
    if (block.startsWith("\\[")) return <Equation key={index} tex={block.slice(2, -2).trim()} caption={es ? "Formulación del método" : "Method formulation"} />;
    if (block.startsWith("$$")) return <Equation key={index} tex={block.slice(2, -2).trim()} caption={es ? "Formulación del método" : "Method formulation"} />;
    return <Fragment key={index}>{block.trim().split(/\n\s*\n/).filter(Boolean).map((part, j) => {
      if (/^#{1,2} /.test(part)) return <h3 key={j}>{inline(part.replace(/^#{1,2} /, ""), chapter)}</h3>;
      if (part.startsWith("### ")) return <h3 key={j}>{inline(part.slice(4), chapter)}</h3>;
      const lines = part.split("\n");
      if (lines.length > 2 && lines[0].startsWith("|") && /^\|[\s:|-]+\|$/.test(lines[1])) {
        const cells = (line: string) => line.trim().replace(/^\||\|$/g, "").split("|").map(cell => cell.trim());
        return <div className="table-scroll" key={j}><table className="cmp-table">
          <thead><tr>{cells(lines[0]).map((cell, k) => <th key={k}>{inline(cell, chapter)}</th>)}</tr></thead>
          <tbody>{lines.slice(2).map((line, k) => <tr key={k}>{cells(line).map((cell, n) => <td key={n}>{inline(cell, chapter)}</td>)}</tr>)}</tbody>
        </table></div>;
      }
      if (/^[-*] /.test(part)) return <ul key={j}>{part.split("\n").map((line, k) => <li key={k}>{inline(line.replace(/^[-*] /, ""), chapter)}</li>)}</ul>;
      if (/^\d+\. /.test(part)) return <ol key={j}>{lines.map((line, k) => <li key={k}>{inline(line.replace(/^\d+\. /, ""), chapter)}</li>)}</ol>;
      return <p key={j}>{inline(part.replace(/\n/g, " "), chapter)}</p>;
    })}</Fragment>;
  })}</>;
}

export function MethodsWiki() {
  const es = useShellLang() === "es";
  const sections = wikiSections(es ? aEs : a, es ? bEs : b);
  const [params, setParams] = useSearchParams();
  const [query, setQuery] = useState("");
  const selected = params.get("method") ?? "M01";
  const current = sections.find(section => section.id === selected) ?? sections[0];
  const normalize = (value: string) => value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const matches = sections.filter(section => normalize(section.title + " " + section.body).includes(normalize(query.trim())));
  const select = (id: string) => {
    const next = new URLSearchParams(params);
    next.set("method", id);
    setParams(next, { replace: true });
  };
  return <section aria-labelledby="method-wiki-heading" className="method-article">
    <h2 id="method-wiki-heading">{es ? "Wiki de métodos M01–M13" : "M01–M13 methods wiki"}</h2>
    <label className="select-control"><span>{es ? "Buscar en la wiki" : "Search the wiki"}</span>
      <input className="select" type="search" value={query} onChange={event => setQuery(event.target.value)} />
    </label>
    {query.trim() && <div aria-live="polite">
      {matches.length ? <ul>{matches.map(section => <li key={section.id}>
        <button className="btn" type="button" onClick={() => { select(section.id); setQuery(""); }}>{section.title}</button>
      </li>)}</ul> : <p>{es ? "No hay métodos coincidentes." : "No matching methods."}</p>}
    </div>}
    <label className="select-control"><span>{es ? "Método" : "Method"}</span>
      <select className="select" value={current.id} onChange={event => select(event.target.value)}>
        {sections.map(section => <option key={section.id} value={section.id}>{section.title}</option>)}
      </select>
    </label>
    <article key={current.id}><h2>{current.title}</h2>
      <WikiBody body={current.body} chapter={current.id <= "M06" ? "m01-m06" + (es ? ".es" : "") + ".md" : "m07-m13" + (es ? ".es" : "") + ".md"} es={es} />
    </article>
  </section>;
}
