# M03 Amargosa browser-local validation, 2026-12-06

## Scope

This receipt records one measured-data run through the public browser-local M03 workbench and a native Python comparison on the same derived CSV bytes. It does not establish full M03 or product acceptance.

The source was the USGS Amargosa Desert aeromagnetic fixed-width archive described by Blakely et al. (2000), [USGS Open-File Report 00-188](https://doi.org/10.3133/ofr2000188). Its archived gzip SHA-256 was `2698b48a79822f28122f7f8bcd49d0d28c3c103340ddc0012fee0228866ec22c`. The reviewed parser verified the source pin and fixed-width record contract, selected the default projected ROI, and represented each physical track using the declared longest segment. The browser input CSV contains 1,194 selected measured rows. It retains the USGS provider-levelled anomaly channel in nT and projected NAD27 / UTM zone 11N coordinates in metres. The provider's prior corrections were not repeated.

## Browser and native execution

The CSV SHA-256 was `aa436b51859b48d345b835eca6e2ea7c6967453cac926488d9c7c9ff2fc9c99a`. Chromium ran the canonical `data-pipeline/magnetic_processing.py` in the Pyodide Web Worker. The exported result bundle SHA-256 was `60cf8435fd79bb23a40a1ad568ea6cde67e7be2103f04d9568b03abf8dbd4acd`. The worker and native processor carried the same source SHA-256, `80d8874be3ce8bbb9e67ba01bcb49764bea154fc63f78c1cafee6253315bb2e3`.

Pyodide 0.29.5 used Python 3.13.2, NumPy 2.2.5 and SciPy 1.14.1. The cold worker initialization took 4,294.5 ms; processing took 3,068.1 ms; total worker time was 7,364 ms. The reported WASM heap capacity was 113,770,496 bytes. These measurements describe this headless Chromium run, not a population of user devices.

The native and browser result contracts, categorical fields, grid axes, support mask and all 10,011 compared numeric values matched. Maximum absolute difference was zero. The held-out split used complete lines F006, F007 and F008: 225 of 226 held-out samples were supported (99.56%); MAE was 23.569 nT and RMSE was 33.072 nT. The grid was 45 by 49 cells, with 2,101 supported cells. These are conditional spatial interpolation diagnostics for this ROI and seed `m03-local-v1`; they are not subsurface-model error or geological truth.

## Rendered interaction check

The workbench was calculated from the measured CSV at 1440 by 1200 and 390 by 844 CSS-pixel viewports. Both layouts had no horizontal document overflow. The browser reported no page or console errors and no POST, PUT or PATCH requests during the local calculation. The browser downloaded its pinned numerical runtime and packages over GET requests; the survey CSV was processed in the local worker. The result export contained its source and engine hashes, parameters, split, grid support, limitations and execution measurements.

The responsive map preserves equal metric scale. At phone width, it derives the map viewport height from the measured coordinate aspect ratio, scales SVG text to remain legible, and labels only the selected line to avoid collisions. The selected sample, track selector and measured profile remain interactive. The screenshots show the actual USGS-derived rows used in the run:

![Desktop M03 Amargosa measured survey view](assets/m03-amargosa-desktop-2026-12-06.png)

![Mobile M03 Amargosa measured survey map](assets/m03-amargosa-mobile-map-2026-12-06.png)

The production build was also exercised in Spanish at 390 by 844 CSS pixels with reduced motion enabled. Selecting tie line T001 and advancing one sample updated the readout to acquisition order 1 and cumulative distance 64.1 m. Automatic path playback was disabled under the reduced-motion preference; local result export completed. The page had no horizontal overflow, browser errors or mutating network requests.

![Spanish mobile M03 selected tie line and measured profile](assets/m03-amargosa-mobile-es-2026-12-06.png)

Machine-readable comparison and viewport evidence: [m03-amargosa-browser-local-2026-12-06.json](m03-amargosa-browser-local-2026-12-06.json).

Focused checks passed: the M03 processing, Amargosa parser, continuation and source-ledger test suites; Ruff for those pipeline/test files; six browser geometry/workbench tests; and the production frontend build. The build retains an existing Vite size warning for the 568.83 kB Workbench chunk.

## Limits and outstanding acceptance

This run is not a comparison with the provider's distributed grid. It does not repeat or independently validate the provider's diurnal, IGRF, navigation or crossover corrections, apply tie-line leveling, continue observations to a common sensor height, or invert for a magnetic source. The held-out lines come from one ROI and do not provide independent-site validation. The screenshots use emulated viewport sizes on a local headless browser; they do not establish physical-device memory, latency, accessibility acceptance or the user's visual acceptance. Authenticated server admission and VPS resource acceptance are separate.

Full M03 remains unaccepted. Provider-grid comparison and the remaining SDD case gates are still open. These screenshots and measurements satisfy a local measured-data browser/native inspection only; they are not a release or deployment decision.
