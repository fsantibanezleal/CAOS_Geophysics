const repository = "https://github.com/fsantibanezleal/CAOS_Geophysics/blob/main/";

/** Return an app route only for references actually served by the in-app libraries. */
export function referenceRoute(url: URL): string | undefined {
  if (!url.href.startsWith(repository)) return;
  let path: string;
  try { path = decodeURIComponent(url.href.slice(repository.length).split(/[?#]/)[0]); }
  catch { return; }
  if (/^docs\/(guides|data-contract|architecture|es\/guides)\/.+\.md$/.test(path))
    return "/methodology?" + new URLSearchParams({ doc: path });
  if (/^notebooks\/(en|es)\/.+\.ipynb$/.test(path))
    return "/methodology?" + new URLSearchParams({ lesson: path.replace(/^notebooks\/es\//, "notebooks/en/") });
  if (/^docs\/wiki\/methods\/m0[17]-m(06|13)(\.es)?\.md$/.test(path)) {
    const id = /^#(m\d{2})(?:-|\b)/i.exec(url.hash)?.[1].toUpperCase();
    if (id) return "/methodology?" + new URLSearchParams({ method: id });
  }
}
