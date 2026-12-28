"""Local publication inputs must agree with the manuscript and publisher contract."""
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
DOCUMENTS = (
    'geometry-normalized-traveltime-refinement-v001',
    'inverse-earth-studio-report-0.04.003',
)


def test_publication_metadata_and_doi_headers():
    for slug in DOCUMENTS:
        folder = ROOT / 'manuscripts' / slug
        source = (folder / 'main.tex').read_text(encoding='utf-8')
        meta = json.loads((folder / 'publication-meta.json').read_text(encoding='utf-8'))
        assert re.search(r'\\title\{([^{}]+)\}', source)[1] == meta['title']
        assert meta['description_html'].startswith('<p>')
        assert meta['version_notes'] and meta['keywords']
        for name in ('versiondoi', 'conceptdoi'):
            assert re.search(r'\\newcommand\{\\' + name + r'\}\{[^{}]+\}', source)
            assert '\\doilink{\\' + name + '}' in source


def test_report_build_preserves_publisher_patches():
    folder = ROOT / 'manuscripts' / DOCUMENTS[1]
    build = (folder / 'build.ps1').read_text(encoding='utf-8')
    assert 'latexmk' in build
    assert 'WriteAllText' not in build
