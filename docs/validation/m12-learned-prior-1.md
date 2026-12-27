# M12 learned-prior synthetic control

The operator-matched quadratic inverse adds a learned slowness prior. Calibration
selected lambda 100 and gamma 100. On the fresh joint cohort, velocity RMSE
was 88.67897 versus 90.05159 m/s, ratio 0.98475738. Oracle-time RMSE was
2.12690 versus 2.03697 ms, ratio 1.04415034. The predeclared joint criterion
failed. The improvement in velocity does not establish a predictive gain.

The external `research-runs/m12-learned-prior-1` receipt hashes are
`84334bb042293c1a7e20ec1024695fb5a36b72b7b524f1b158d872c3c34e7858` (intent),
`30d37452079f1112bcbb094c7336b3a38554cae608244b85e4b28258353f49c3` (freeze),
and `577cb677dbeeec1ef9ad5c43e0eee105a9af3cccfa8f916110a59d980d026c22b` (result).
Use `scripts/verify_m12_learned_prior.py <study-directory> <v3.1-source-run>`
to replay every test record and metric. The study makes no field claim.
