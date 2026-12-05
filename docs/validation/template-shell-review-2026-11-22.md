# Shell and template review — 2026-11-22

## Reviewed releases

- `CAOS_APP_SHELL` develop: tag `v0.26.003`, package `@fasl-work/caos-app-shell@0.26.3`.
- `CAOS_PRODUCT_TEMPLATE` develop: template version `0.15.015`.
- Product adoption: exact shell package pin `0.26.3`; `.template-version` records `0.15.015`.

Shell 0.26.3 adds a separate Focus stage and disclosure layout for the controls rail, and fixes browser-history restoration and stage geometry. Template 0.15.015 recommends adopting those APIs where Focus benefits from a full-width scientific view. The Workbench now selects the Focus stage from the active scientific view and keeps the case/view and localized controls in shell state.

## Product changes

- Focus uses the shell's selected group content directly, so model, observations, inversion, joint theory, analysis, and interpretation cannot drift from a parallel product-owned stage map.
- The rail is disclosed in Focus. The product's control panel is opened on Focus entry and closed on exit.
- The exact dependency, lockfile, shell gate expectation, consumer test, SDD, and template marker are aligned to the reviewed releases.
- Annotated scientific plots expose their complete figure bounds to the shell coverage gate, so axes, labels, and scale bars are counted with the plotted data.

## Acceptance status

The earlier focused coverage sweep on shell 0.26.2 passed 172 measured states after correcting plot bounds. That evidence is not acceptance for 0.26.3. A new 0.26.3 run must pass the shell's complete installed-package gate and Focus browser-history checks. Scientific acceptance, hosted API/security checks, and the VPS release gate are separate and remain required before deployment. Do not use GitHub Pages as a deployment target.
