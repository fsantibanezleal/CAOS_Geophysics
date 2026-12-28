$ErrorActionPreference = 'Stop'

Push-Location $PSScriptRoot
try {
    # Publication tooling patches main.tex directly. Never overwrite its DOI macros.
    latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex
    if ($LASTEXITCODE -ne 0) { throw "LaTeX compilation failed with exit code $LASTEXITCODE" }
}
finally {
    Pop-Location
}
