# Box-feasible nullspace correction

The v1.1 projection removes straight-ray observable components before clipping
slowness to the physical bounds. Clipping can reintroduce observable components.
The proposed extension projects the learned proposal onto the intersection of the
physical slowness box and the affine set A(s-s_base)=0 by Dykstra's algorithm.
The baseline makes this convex intersection nonempty. The projection is in
Euclidean slowness coordinates, with absolute subspace and iterate tolerance
1e-12 s/m and a 2000-iteration cap. Failure is reported explicitly.

The comparison retains the same learned checkpoint and classical inverse as v1.1.
Select the correction scale on a new calibration cohort only, with the existing
joint velocity and independent bilinear-oracle error criterion. Test on fresh
seeds disjoint from previous studies, using the same families, layouts, noise,
and counts as v1.1. Compare against the matched classical solution and the old
clip-after-projection method. Report velocity and oracle-time ratios separately,
maximum ray change and feasibility. The proposal is supported only if both joint
test ratios versus classical are below one. Known synthetic families and a
straight-ray operator do not establish field generalization. No novelty or
superiority claim is made before the measured result.

The frozen execution and independent replay are documented in
[the measured study](../../../validation/m12-box-projection-1.md). Both joint
ratios pass the declared bounded synthetic criterion. The old projection has
identical joint scores, so this does not establish an improvement over v1.1.
