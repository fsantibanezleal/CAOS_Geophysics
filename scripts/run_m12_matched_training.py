"""Train and evaluate the frozen operator-matched M12 residual experiment."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import run_m12_operator_matched as generator  # noqa: E402
from velocity_operator_matched import matched_operators, previous, physics, learned  # noqa: E402

SEEDS = {"train": 917001, "calibration": 927001, "id_test": 937001,
         "family_only": 947001, "acquisition_only": 957001, "joint_ood": 967001}
COUNTS = {"train": 800, "calibration": 160, "id_test": 160, "family_only": 80,
          "acquisition_only": 80, "joint_ood": 160}


def sources():
    paths = [Path(__file__), Path(generator.__file__), Path(generator.study.__file__),
             Path(generator.study.bounded.__file__), Path(previous.__file__), Path(physics.__file__),
             Path(learned.__file__), Path(generator.study.features.__file__), Path(generator.matched.__file__)]
    import velocity_learned_prior
    paths.append(Path(velocity_learned_prior.__file__))
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def cohort(name, ops, fixture=False):
    families = physics.TRAIN_FAMILIES if name in ("train", "calibration", "id_test", "acquisition_only") else physics.TEST_FAMILIES
    layouts = ("C",) if name in ("acquisition_only", "joint_ood") else ("A", "B")
    records, velocities, observations, acquisitions = [], [], [], []
    for i in range(min(12, COUNTS[name]) if fixture else COUNTS[name]):
        seed, family = SEEDS[name] + i, families[i % len(families)]
        layout = layouts[(i // len(families)) % len(layouts)]
        rng = np.random.default_rng(seed)
        velocity = physics.velocity_family(family, rng)
        observed = ops[layout]["oracle"] @ (1 / velocity.ravel()) + rng.normal(0., physics.NOISE_S, len(ops[layout]["oracle"]))
        records.append({"id": f"m12-matched-training-1:{name}:{seed}:{family}:{layout}", "seed": seed,
                        "family": family, "acquisition": layout,
                        "velocity_sha256": physics.sha256_bytes(velocity.astype("<f4").tobytes()),
                        "noisy_picks_sha256": physics.sha256_bytes(observed.astype("<f8").tobytes())})
        velocities.append(velocity); observations.append(observed); acquisitions.append(layout)
    return {"records": records, "velocity": np.stack(velocities), "observed": np.stack(observations),
            "acquisition": np.asarray(acquisitions), "manifest_sha256": physics.canonical_hash(records)}


def prepare(data, ops, lam):
    from velocity_learned_prior import predict
    base = predict(data, ops, lam, 0.)
    data["features"] = np.stack([generator.study.features.input_features(t, ops[l]["cell"])
                                 for t, l in zip(data["observed"], data["acquisition"], strict=True)])
    previous._attach_model_features(data, base)
    return base


def train(data, validation, base, valbase, ops, device, epochs):
    import torch
    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable")
    torch.manual_seed(97123); torch.set_num_threads(4)
    if device == "cuda":
        torch.cuda.manual_seed_all(97123)
        torch.backends.cudnn.deterministic = True; torch.backends.cudnn.benchmark = False
    model = learned.network().to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=0.0005)
    x = torch.from_numpy(data["features"]).to(device)
    target = torch.from_numpy(data["velocity"]).to(device)
    matrices = {l: torch.from_numpy(o["oracle"].astype(np.float32)).to(device) for l, o in ops.items()}
    best, best_epoch, state = 1., 0, {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
    history = []
    for epoch in range(1, epochs+1):
        model.train(); losses = []
        for layout in ("A", "B"):
            ids = np.flatnonzero(data["acquisition"] == layout)
            ids = ids[torch.randperm(len(ids)).numpy()]
            for batch in np.array_split(ids, max(1, int(np.ceil(len(ids)/64)))):
                if not len(batch):
                    continue
                optimizer.zero_grad(set_to_none=True)
                estimate, delta = model(x[batch])
                truth = target[batch]
                clean_delta = (estimate.flatten(1).reciprocal() - truth.flatten(1).reciprocal()) @ matrices[layout].T
                loss = ((estimate-truth)/400).square().mean() + .1*(clean_delta/.01).square().mean() + .025*(delta/250).square().mean()
                if not torch.isfinite(loss):
                    raise FloatingPointError("nonfinite training objective")
                loss.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(), 5.); optimizer.step()
                losses.append(float(loss.detach().cpu()))
        estimate, _ = learned.predict(model, validation, device)
        score = physics.score(validation, estimate, valbase, ops, float("inf"))
        v, t = score["learned_to_classical_velocity_ratio"], score["learned_to_classical_oracle_ratio"]
        history.append({"epoch": epoch, "velocity_ratio": v, "oracle_ratio": t, "loss": float(np.mean(losses))})
        if v < 1 and t < 1 and (v+t)/2 < best:
            best, best_epoch = (v+t)/2, epoch
            state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
        print(f"epoch {epoch}: velocity {v:.6f}, oracle {t:.6f}, selected {best_epoch}", flush=True)
    model.load_state_dict(state)
    return model.eval(), history, best_epoch


def run(out, device="cuda", fixture=False):
    import torch
    start = time.perf_counter()
    out.mkdir(parents=True, exist_ok=False)
    generator.study.write_once(out / "intent.json", {"protocol": "m12-matched-training-1", "seeds": SEEDS,
        "counts": COUNTS, "epochs": 1 if fixture else 40, "fixture": fixture,
        "sources": sources()})
    ops = physics.operators()
    training, validation = cohort("train", ops, fixture), cohort("calibration", ops, fixture)
    lam, scores = physics.select_classical(validation, matched_operators(ops))
    prepare(training, ops, lam); valbase = prepare(validation, ops, lam)
    model, history, epoch = train(training, validation, valbase, valbase, ops, device, 1 if fixture else 40)
    checkpoint = out / "model.npz"
    sha = physics.save_checkpoint(model, checkpoint)
    generator.study.write_once(out / "freeze.json", {"lambda": lam, "lambda_scores": scores,
        "epoch": epoch, "history": history, "checkpoint_sha256": sha,
        "train_sha256": training["manifest_sha256"], "validation_sha256": validation["manifest_sha256"]})
    model = learned.load_checkpoint(checkpoint, sha, "cpu")
    results = {}
    for name in (() if fixture else generator.study.previous.TEST_NAMES):
        data = cohort(name, ops)
        base = prepare(data, ops, lam)
        estimate, _ = learned.predict(model, data, "cpu")
        results[name] = {"score": physics.score(data, estimate, base, ops, float("inf")), "manifest": data["records"]}
    joint = results.get("joint_ood", {}).get("score")
    supported = bool(joint and joint["learned_to_classical_velocity_ratio"] < 1 and joint["learned_to_classical_oracle_ratio"] < 1)
    result = {"protocol": "m12-matched-training-1", "fixture": fixture, "supported": supported,
              "device": device, "torch": torch.__version__, "results": results, "wall_seconds": time.perf_counter()-start}
    generator.study.write_once(out / "result.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cuda")
    parser.add_argument("--fixture", action="store_true")
    args = parser.parse_args(); out = args.output.resolve()
    if any((p / ".git").exists() for p in (out, *out.parents)):
        parser.error("output must be outside Git checkouts")
    print(json.dumps({"supported": run(out, args.device, args.fixture)["supported"]}))
