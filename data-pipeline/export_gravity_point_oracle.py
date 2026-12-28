"""Extract point-prediction parity controls from a native M01 result export."""
import argparse
import json
from pathlib import Path

import numpy as np
import harmonica as hm
from scipy.spatial import ConvexHull


def export(result):
    model = result["model"]
    points = tuple(np.asarray(v) for v in model["points_m"])
    engine = hm.EquivalentSources(parallel=False)
    engine.points_, engine.coefs_ = points, np.asarray(model["coefficients_mgal_m"])
    xy = np.column_stack(points[:2])
    center = np.mean(xy[ConvexHull(xy).vertices], axis=0)
    height = max(result["geometry"]["upward_m"])
    query = [(float(center[0]), float(center[1]), float(height+delta)) for delta in (0, 100, 500)]
    values = [float(engine.predict(tuple(np.array([v]) for v in point))[0]) for point in query]
    return dict(sources=xy_to_xyz(points), coefficients=model["coefficients_mgal_m"],
                training=xy.tolist(), radius=result["config"]["coverage_radius_m"],
                minimumHeight=height, query=query, values=values)


def xy_to_xyz(points):
    return np.column_stack(points).tolist()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(export(json.loads(args.result.read_text(encoding="utf-8"))), stream, separators=(",", ":"))
        stream.write("\n")
