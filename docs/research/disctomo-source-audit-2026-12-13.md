# DISCtomo source and reproducibility audit — 2026-12-13

## Decision

DISCtomo is a current, runnable implementation comparator for first-arrival
tomography and uncertainty workflows. It is not evidence of state-of-the-art
performance and not a drop-in replacement for the product's independently
validated methods. Its upstream README cites a 2026 Seismica manuscript but
leaves volume, pages and DOI as `TBD`; the available repository and PyPI
metadata therefore do not yet provide a peer-reviewed, independently
reproducible claim to rank. Use it to inspect and reproduce public code, and
keep every result labeled as an implementation comparison unless a citable
paper and protocol are verified.

## Pinned identity, reuse and runtime

| Item | Verified state |
|---|---|
| Source | [`ChaoDeepGeo/DISCtomo`](https://github.com/ChaoDeepGeo/DISCtomo), commit [`135e673abcea8d31e7d56dd231d44925e70b56ac`](https://github.com/ChaoDeepGeo/DISCtomo/tree/135e673abcea8d31e7d56dd231d44925e70b56ac) |
| Distribution | `disctomo==0.1.1`; package name and release are declared in the pinned `pyproject.toml` and project is listed on [PyPI](https://pypi.org/project/disctomo/) |
| License | MIT in the pinned `LICENSE`; retain its notice if redistributing substantial source |
| Declared dependencies | NumPy, SciPy, Matplotlib, `pyseistr`, `pyekfmm`, GSTools |
| Auxiliary source licenses | Pyseistr and Pyekfmm repositories identify MIT licenses; pin both independently before reproducing |
| Included data | `marmousi_portion.npy`, `travel_time.dat`, `vel1.npy`, `vel_fault.npy`, `velsalt.npy`, `vsmooth5063.bin`; the repository does not provide a machine-readable data manifest or per-file provenance/license ledger in the reviewed tree |
| Tests and paper artifact | No test directory or tagged release was present in the pinned tree. The README citation for the Seismica paper has DOI/volume/pages marked TBD. A distinct software snapshot is archived below; that archive DOI is not a peer-reviewed-paper DOI |
| Local acquisition | Source pinned outside the product checkout at `D:\_Datos\CAOS_Geophysics\research_sources\DISCtomo`; the product repository contains no third-party source copy |

### Archived software snapshot is a different revision

The separate [Zenodo software record 21763359](https://doi.org/10.5281/zenodo.21763359)
is dated 2026-08-02 and declares CC BY 4.0. Its one `DISCtomo-main.zip` file
is 16,313,706 bytes with MD5
`86cdc039e77a3f799647b37c09783390`; the acquired archive was checked against
both values before extraction. It contains source, notebooks, figures and six
data files. The record is a computational-notebook/software archive, not the
peer-reviewed article.

The archived package and the later GitHub `main` commit are not interchangeable.
The velocity model arrays `vel_fault.npy`, `velsalt.npy`, `vel1.npy`,
`marmousi_portion.npy` and `vsmooth5063.bin` match byte-for-byte. `travel_time.dat`
does not (2,020,122 bytes in the archive versus 2,046,021 bytes in the pinned
GitHub tree); `disc/raytrace.py`, `disc/svgd.py`, metadata, README and license
also differ. Keep the Zenodo record and Git commit as separate immutable source
inputs, and specify which snapshot a reproduction uses. The archive license
must be attributed under CC BY 4.0; the GitHub source tree separately states
MIT. Neither source's license supplies the missing provenance and reuse
description for the bundled geological arrays.

The PyPI 0.1.1 wheel and sdist are each 17.2 kB, uploaded without provenance.
They are package distributions, not the complete data/notebook benchmark
bundle. Do not treat the current installable package as an equivalent of either
source archive without inspecting the release files.

The root README describes two workflows that should not be conflated: (1) a
fixed initial-model eikonal calculation followed by ray-path matrix
construction and a shaping-regularized CG update, and (2) the separate
Stein variational gradient descent (SVGD) particle workflow. The package
advertises 2D and 3D examples, but those claims require per-dimension tests;
the README itself is not validation evidence.

## Algorithm and implementation observations

In the pinned `disc/raytrace.py`, `compute_travel_times` calls Pyekfmm's
second-order eikonal solver for each source, extracts receiver times, and
back-traces ray points with `ray2d2`. `build_ray_matrix` rounds each sampled
point to a grid index and adds `dx` per sample, then optionally caps repeated
cell contributions. This is a point-sampled approximation to path length,
not exact segment-cell intersection. It uses `dx` as the contribution for
each sample even when `dy` differs, so anisotropic spacing needs explicit
parity checks. Bounds, duplicate samples, axis order and flattening order are
material numerical contracts.

The 2D inversion helper `tomoloop` converts the sparse path matrix to a dense
array before forming its update. Its storage therefore scales as
`8 * n_rays * n_cells` bytes for float64 values alone, before temporaries;
this can dominate memory for field-sized grids. Its speed or scale claims
must include that conversion and all ray rebuilds. The source's correction
that clips per-cell ray contributions and the ray-step parameter also affect
the operator; both must be reported when comparing it to exact cell-crossing
lengths or the product's solver.

The SVGD code is a separate method profile. Its particle count multiplies
forward solves and its RBF kernel stores pairwise particle distances, giving
quadratic particle-pair work/storage in addition to each model solve. A
meaningful resource report must vary both model grid and particle count; a
single small notebook is not scale evidence.

## Reproducibility boundary and next experiment

The pinned source is acquired at the exact commit and its authored arrays are
present in the external research checkout. The current GPU reproduction work
is focused first on the closer MIMIR-TGV² comparator; no DISCtomo results have
yet been generated or accepted. Before promoting DISCtomo to the method
ladder:

1. Pin and record Pyekfmm, Pyseistr and GSTools versions, hashes and licenses;
   record the exact notebook/script and included data hashes.
2. Reproduce one 2D authored example and the claimed 3D examples from the
   pinned source without editing its algorithm. Verify travel-time interpolation,
   ray reciprocity, dimensions/axis order, matrix shape, adjoint consistency,
   and the dense-allocation peak-memory calculation independently.
3. Add held-out source/receiver groups and truth-free observation selection;
   keep the authors' original tuning and truth-scored plots separately
   labeled. Recompute final predictions with an independent eikonal oracle.
4. Compare against the product classical engine on identical geometry,
   observations, noise, masks and model bounds. Report time, peak host/GPU
   memory, ray rebuilds, active rays/cells, residual error, model error and
   failures. Do not use the repository's own examples as independent evidence.
5. Verify the manuscript's eventual DOI, full method description and data
   rights before describing it as a published SOTA method.

This decision retains a useful public implementation for source-backed
learning while preventing its code availability or release number from being
misrepresented as scientific validation.

## Primary sources

- [DISCtomo repository and README](https://github.com/ChaoDeepGeo/DISCtomo/tree/135e673abcea8d31e7d56dd231d44925e70b56ac).
- [Pinned ray tracing and tomography implementation](https://github.com/ChaoDeepGeo/DISCtomo/blob/135e673abcea8d31e7d56dd231d44925e70b56ac/disc/raytrace.py).
- [Pinned SVGD implementation](https://github.com/ChaoDeepGeo/DISCtomo/blob/135e673abcea8d31e7d56dd231d44925e70b56ac/disc/svgd.py).
- [Pinned project metadata and dependencies](https://github.com/ChaoDeepGeo/DISCtomo/blob/135e673abcea8d31e7d56dd231d44925e70b56ac/pyproject.toml).
- [Archived software bundle and its CC BY 4.0 record](https://doi.org/10.5281/zenodo.21763359).
- [Pyekfmm](https://github.com/aaspip/pyekfmm) and [Pyseistr](https://github.com/aaspip/pyseistr), each identifying MIT in its repository license.
- [Published distribution listing](https://pypi.org/project/disctomo/).
