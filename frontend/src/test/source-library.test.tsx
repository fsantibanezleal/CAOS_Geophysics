import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useLangStore } from "@fasl-work/caos-app-shell";
import { SourceLibrary } from "../components/SourceLibrary";
import ledger from "../../../data/source-ledger.json";
import { sourceRightsEs } from "../source-rights-es";
import { sourceContentEs, sourceQuantityEs, acquisitionEs } from "../source-content-es";

vi.mock("@fasl-work/caos-app-shell", async importOriginal => {
  const shell = await importOriginal<typeof import("@fasl-work/caos-app-shell")>();
  return { ...shell, useShellLang: () => shell.useLangStore.getState().lang };
});

afterEach(() => { useLangStore.setState({ lang: "en" }); });

describe("rights-aware source library", () => {
  it("provides a Spanish rights explanation for every source", () => {
    for (const source of ledger.sources) {
      expect(sourceRightsEs[source.source_id]?.length).toBeGreaterThan(30);
      expect(sourceContentEs[source.source_id]?.name.length).toBeGreaterThan(10);
      expect(sourceContentEs[source.source_id]?.use.length).toBeGreaterThan(25);
      const quantity = "quantity" in source ? source.quantity : undefined;
      if (quantity) expect(sourceQuantityEs[quantity]).toBeTruthy();
      expect(acquisitionEs[source.acquisition]).toBeTruthy();
    }
  });

  it.each(["en", "es"] as const)("renders the ledger records, permissions and provenance in %s", lang => {
    useLangStore.setState({ lang });
    const html = renderToStaticMarkup(createElement(SourceLibrary));
    const sources = (ledger as { sources: Array<{ source_id: string }> }).sources;
    expect(html).toContain(lang === "es" ? `Mostrando ${sources.length} / ${sources.length} registros de fuentes` : `Showing ${sources.length} / ${sources.length} source records`);
    expect(html).toContain("data-source-id=\"usgs-amargosa-aeromagnetic\"");
    expect(html).toContain("data-source-id=\"clear-lake-cl061\"");
    expect(html).toContain("data-source-id=\"scedc-fdsn-waveforms\"");
    expect(html).toContain("data-source-id=\"openfwi-benchmark-suite\"");
    expect(html).toContain("https://pubs.usgs.gov/of/2000/of00-188/data/amargosa.xyz.gz");
    expect(html).toContain("2698b48a79822f28122f7f8bcd49d0d28c3c103340ddc0012fee0228866ec22c");
    expect(html).toContain("--source-id usgs-amargosa-full-1999-local --file &lt;downloaded-file&gt;");
    expect(html).toContain(lang === "es" ? "la adquisición genérica no está habilitada" : "generic acquisition is not enabled");
    expect(html).toContain(lang === "es" ? "Fuentes de datos de investigación" : "Research data sources");
    expect(html).toContain(lang === "es" ? "Solo derivado revisado" : "Reviewed derivative only");
    expect(html).toContain("not another raw EDI copy");
    expect(html).toContain("1.4 TB");
    expect(html).toContain(lang === "es" ? "12 conjuntos" : "12 datasets");
    expect(html).toContain(lang === "es" ? "Depende de la consulta; sin tamaño fijo" : "Query-dependent; no fixed file size");
    expect(html).toContain("CC BY-NC-SA 4.0");
    if (lang === "es") {
      expect(html).toContain('translate="no"');
      expect(html).toContain("Declaración original");
      expect(html).toContain("Los registros de AusMT");
      expect(html).toContain("Estaciones de gravedad ajustada de Truxton");
    }
    expect(html).toContain(lang === "es" ? "Bytes y hash sin fijar localmente" : "No locally pinned bytes or digest");
    expect(html).toContain(lang === "es" ? "12.196 B · 12,2 kB" : "12,196 B · 12.2 kB");
    expect(html).not.toContain("<script");
  });
});
