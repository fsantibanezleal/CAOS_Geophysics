# Template and shell adoption

The product adopts CAOS_PRODUCT_TEMPLATE 0.15.019 and the published
`@fasl-work/caos-app-shell` 0.26.7. The shared SDD, notebook, notebook-depth and
content guards and the declared-file copier are taken from the tagged template.
The notebook guard retains the product's bounded PNG replay metadata validation.
The product-specific copy hook still verifies the physical artifact inventories.

The Vite 8 build uses a function for manual chunks. The dependency lock pins
Vitest 5, Playwright 1.66 and the React plugin for Vite 8. The shell retains the
requested observation during keyboard navigation at duplicate coordinates.

Focused checks passed for the copier, fixture ownership, shell contract, SDD,
notebook structure and notebook depth. The focused frontend run passed 97 tests
with one skip. TypeScript and the production build passed. The full installed
shell visual gate and deployment acceptance remain separate requirements.
