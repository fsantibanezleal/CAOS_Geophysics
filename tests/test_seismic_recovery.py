"""Recovery gates, deliberately separate from a waveform-decrease smoke test.

FWI_RECOVERY_PROBES can reuse local ignored probe files only when their source
digest matches the current solver. Otherwise the reference cases run afresh.
Never writes canonical data. CUDA tests must be serialized with other GPU jobs.
"""
import hashlib
import inspect
import json
import os
from pathlib import Path

import numpy as np
import pytest
import torch

import seismic
from geology import registry

ROOT = Path(__file__).resolve().parents[1]


def test_case_solver_enforces_and_restores_deterministic_policy(monkeypatch):
    prior = (
        torch.are_deterministic_algorithms_enabled(),
        torch.is_deterministic_algorithms_warn_only_enabled(),
        torch.backends.cudnn.deterministic,
        torch.backends.cudnn.benchmark,
    )

    def inspect_policy(_case, _variant, _iterations, *, progress=None):
        assert progress is None
        return (
            torch.are_deterministic_algorithms_enabled(),
            torch.is_deterministic_algorithms_warn_only_enabled(),
            torch.backends.cudnn.deterministic,
            torch.backends.cudnn.benchmark,
        )

    monkeypatch.setattr(seismic, "_solve_case_deterministic", inspect_policy)
    assert seismic.solve_case({}, "reference") == (True, False, True, False)
    assert (
        torch.are_deterministic_algorithms_enabled(),
        torch.is_deterministic_algorithms_warn_only_enabled(),
        torch.backends.cudnn.deterministic,
        torch.backends.cudnn.benchmark,
    ) == prior

    def fail(*_args, **_kwargs):
        raise RuntimeError("probe failure")

    monkeypatch.setattr(seismic, "_solve_case_deterministic", fail)
    with pytest.raises(RuntimeError, match="probe failure"):
        seismic.solve_case({}, "reference")
    assert (
        torch.are_deterministic_algorithms_enabled(),
        torch.is_deterministic_algorithms_warn_only_enabled(),
        torch.backends.cudnn.deterministic,
        torch.backends.cudnn.benchmark,
    ) == prior


def test_frequency_filter_has_physical_cutoff_and_gradient():
    dt = .001
    t = torch.arange(16000, dtype=torch.float64)*dt
    for frequency in (2., 5., 15.):
        x = torch.sin(2*torch.pi*frequency*t)
        y = seismic.lowpass(x, 5., dt)
        gain = float((y[4000:-4000]*x[4000:-4000]).sum()/x[4000:-4000].square().sum())
        assert gain == pytest.approx((1+(frequency/5)**12)**-.5, rel=.015, abs=2e-5)
    torch.manual_seed(43)
    x = torch.randn(1, 2, 512, dtype=torch.float64, requires_grad=True)
    direction = torch.randn_like(x)
    loss = seismic.lowpass(x, 8., dt).square().sum()
    loss.backward()
    eps = 1e-5
    finite = (seismic.lowpass(x.detach()+eps*direction, 8., dt).square().sum()
              - seismic.lowpass(x.detach()-eps*direction, 8., dt).square().sum())/(2*eps)
    assert float(finite) == pytest.approx(float((x.grad*direction).sum()), rel=1e-7)
    with pytest.raises(ValueError):
        seismic.lowpass(x, 0)


def test_observation_interval_runs_stable_forward_then_samples(monkeypatch):
    assert seismic.observation_sample_stride(.004) == 8
    with pytest.raises(ValueError, match="integer multiple"):
        seismic.observation_sample_stride(.0031)
    calls = []

    def sampled_forward(model, frequency, receivers, nt):
        calls.append(nt)
        return torch.arange(nt, dtype=model.dtype, device=model.device)[None, None, :]

    monkeypatch.setattr(seismic, "simulate", sampled_forward)
    model = torch.zeros(1)
    result = seismic.simulate_at_sample_interval(model, 8., 1, 6, sample_stride=8)
    assert calls == [48]
    torch.testing.assert_close(result, torch.tensor([[[0., 8., 16., 24., 32., 40.]]]))


def test_spatial_regularization_and_initial_are_physical():
    a = torch.tensor(seismic.independent_start())
    b = torch.tensor(seismic.independent_start((255, 191), 6.25))
    assert float(seismic.physical_roughness(a)) == pytest.approx(float(seismic.physical_roughness(b, 6.25)), rel=1e-5)
    np.testing.assert_array_equal(a.numpy(), np.broadcast_to(1800+11*np.arange(96), (128, 96)))
    assert "truth" not in inspect.signature(seismic.invert_observations).parameters


def test_inverse_rejects_incomplete_acquisition_before_propagation(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('Invalid acquisition reached the wave propagator')
    monkeypatch.setattr(seismic, 'simulate', forbidden)
    start=torch.tensor(seismic.independent_start())
    observations=torch.ones(3,10,64)
    with pytest.raises(ValueError,match='every configured shot'):
        seismic.invert_observations(observations[:1],start,iterations=1)
    with pytest.raises(ValueError,match='every configured shot'):
        seismic.invert_observations(observations[:2],start,iterations=1)
    with pytest.raises(ValueError,match='receivers'):
        seismic.invert_observations(observations[:,:2],start,iterations=1)
    with pytest.raises(ValueError,match='matching device and dtype'):
        seismic.invert_observations(observations.double(),start,iterations=1)
    with pytest.raises(ValueError,match='fitted and withheld'):
        seismic.invert_observations(observations,start,active=torch.ones(9,dtype=torch.bool),iterations=1)
    active=torch.arange(10)%5 != 2
    monkeypatch.setattr(seismic,'simulate',lambda *args,**kwargs: torch.ones(3,9,64))
    with pytest.raises(ValueError,match='Forward acquisition'):
        seismic.invert_observations(observations,start,active=active,iterations=1)


def test_withheld_samples_do_not_influence_inverse_and_terminal_is_saved(monkeypatch):
    # Algebraic surrogate tests bookkeeping/leakage, NOT acoustic correctness.
    def algebraic(v, frequency=8., receivers=10, nt=256, *args, **kwargs):
        trace = torch.linspace(.1, 1., nt, device=v.device)
        return (v.mean()/2000)*trace[None, None].expand(3, receivers, nt)
    monkeypatch.setattr(seismic, "simulate", algebraic)
    optimizer_settings = []
    original_lbfgs = torch.optim.LBFGS

    def configured_lbfgs(*args, **kwargs):
        optimizer_settings.append(kwargs)
        return original_lbfgs(*args, **kwargs)

    monkeypatch.setattr(torch.optim, 'LBFGS', configured_lbfgs)
    start = torch.tensor(seismic.independent_start())
    obs = algebraic(start)*1.02
    active = torch.arange(10)%5 != 2
    changed = obs.clone()
    changed[:, ~active] *= 100
    with torch.no_grad():
        assert not torch.equal(obs, changed)
    first, _ = seismic.invert_observations(obs, start, active=active, iterations=1)
    second, _ = seismic.invert_observations(changed, start, active=active, iterations=1)
    assert len(optimizer_settings) == 14  # One shared background plus six spatial stages per solve.
    assert all(settings['max_iter'] == 1 and settings['max_eval'] == 25
               and settings['line_search_fn'] == 'strong_wolfe' for settings in optimizer_settings)
    for key, result in first.items():
        np.testing.assert_array_equal(result['model_tensor'].numpy(), second[key]['model_tensor'].numpy())
        identity = result['state_identity']
        np.testing.assert_array_equal(result['model_tensor'].numpy().T, result['frames'][identity['final_frame_index']])
        assert result['frame_history_indices'][-1] == identity['selected_iteration']
        assert result['history_records'][-1]['update'] == 1
        assert result['solver']['terminal_update_evaluated']
        assert result['history'][-1] == pytest.approx(float(seismic._relative_mse(result['predicted_tensor'], obs)))


def test_failed_and_negative_control_outcomes_are_not_relabelled_success():
    metrics = dict(model_rmse_ratio=1.1, active_relative_mse=.01, initial_active_relative_mse=.2,
                   withheld_relative_mse=.02, initial_withheld_relative_mse=.3,
                   active_wrms=1.2, withheld_wrms=1.3)
    assert seismic.recovery_evaluation(metrics)['status'] == 'failed'
    result = seismic.recovery_evaluation(metrics, challenge=True)
    assert result['status'] == 'negative-control'
    assert 'whole_model_not_improved' in result['reason_codes']
    assert 'salt_cycle_skipping_challenge' in result['reason_codes']


def test_waveform_improvement_with_noise_incompatible_fit_is_unresolved():
    metrics=dict(model_rmse_ratio=.7,active_relative_mse=.02,initial_active_relative_mse=.3,
                 withheld_relative_mse=.03,initial_withheld_relative_mse=.4,
                 active_wrms=3.2,withheld_wrms=3.4)
    result=seismic.recovery_evaluation(metrics)
    assert result['status']=='unresolved'
    assert result['reason_codes']==[
        'active_data_misfit_above_declared_noise',
        'withheld_data_misfit_above_declared_noise']
    metrics['active_wrms']=1.9;metrics['withheld_wrms']=2.
    assert seismic.recovery_evaluation(metrics)['status']=='recovered'
    assert seismic.recovery_evaluation(metrics,challenge=True)['status']=='negative-control'


def test_model_region_and_withheld_metrics_against_direct_arrays():
    truth = np.full((128, 96), 2400.)
    initial = np.full_like(truth, 2100.)
    model = truth.copy()
    model[:, :24] -= 40
    model[:, 24:48] += 80
    model[:, 48:] -= 120
    observed = torch.ones(3, 10, 128, dtype=torch.float64)
    initial_predicted = observed*.8
    predicted = observed*.98
    active = torch.arange(10)%5 != 2
    predicted[:, ~active] = .96
    metrics = seismic.recovery_metrics(model, truth, initial, predicted, observed, initial_predicted, active, .01)
    assert metrics['initial_velocity_rmse'] == 300
    assert metrics['velocity_rmse'] == pytest.approx(np.sqrt(np.mean((model-truth)**2)))
    assert metrics['model_rmse_ratio'] == pytest.approx(metrics['velocity_rmse']/300)
    assert metrics['velocity_bias'] == pytest.approx(np.mean(model-truth))
    assert metrics['shallow_rmse'] == 40
    assert metrics['middle_rmse'] == 80
    assert metrics['deep_rmse'] == 120
    assert metrics['active_wrms'] == pytest.approx(2)
    assert metrics['withheld_wrms'] == pytest.approx(4)
    assert metrics['active_relative_mse'] == pytest.approx(.0004)
    assert metrics['withheld_relative_mse'] == pytest.approx(.0016)
    assert metrics['initial_withheld_relative_mse'] == pytest.approx(.04)


def test_batch_fresh_prepare_needs_no_ignored_reference_files(tmp_path, monkeypatch):
    import seismic_batch as batch
    monkeypatch.setattr(batch, 'EXPERIMENTS', tmp_path)
    monkeypatch.setattr(batch, 'CANDIDATE', tmp_path/'candidate')
    monkeypatch.setattr(batch, 'PLAN', tmp_path/'receipts/plan.json')
    batch.prepare()
    plan = json.loads(batch.PLAN.read_text())
    assert len(plan['jobs']) == 24
    assert len({(j['case']['id'], j['variant']) for j in plan['jobs']}) == 24
    assert plan['reference_reuse'] == []
    assert plan['controls']['iterations_per_stage'] == 28
    assert plan['controls']['export_precision_significant_digits'] == 10
    assert plan['batch_writer_sha256'] == batch.FROZEN_BATCH
    assert not batch.CANDIDATE.exists(), 'Preparation must not fabricate result files'
    assert not (tmp_path/'catalog.json').exists()


def test_batch_rejects_canonical_target_and_missing_gpu_handoff(tmp_path, monkeypatch):
    import seismic_batch as batch
    import sys
    for name in ('CANDIDATE', 'RECEIPTS', 'PLAN', 'LEDGER', 'MEMORY_LOG'):
        monkeypatch.setattr(batch, name, getattr(batch, name))
    monkeypatch.setattr(batch, 'EXPERIMENTS', tmp_path)
    monkeypatch.setattr(sys, 'argv', ['seismic_batch.py', 'prepare', '--output', str(tmp_path.parent/'canonical')])
    with pytest.raises(SystemExit) as exc:
        batch.main()
    assert exc.value.code == 2
    monkeypatch.setattr(sys, 'argv', ['seismic_batch.py', 'run', '--output', str(tmp_path/'candidate'),
                                    '--receipts', str(tmp_path/'receipts')])
    with pytest.raises(SystemExit) as exc:
        batch.main()
    assert exc.value.code == 2
    assert not (tmp_path/'candidate').exists()


def test_batch_writer_round_trips_float32_velocity(tmp_path):
    import seismic_batch as batch
    from rebuild import save
    velocity = np.float32(2100.1234)
    path = tmp_path/'FWI_LAYERED'/'reference.json'
    batch.save_result(path, dict(export_precision_significant_digits=10,
                                 model=[[float(velocity)]]), save)
    assert np.float32(json.loads(path.read_text())['model'][0][0]) == velocity


def test_batch_resume_rejects_changed_fingerprint_or_reduced_budget(tmp_path, monkeypatch):
    import seismic_batch as batch
    path = tmp_path/'FWI_LAYERED'/'noise.json'
    path.parent.mkdir()
    method = dict(model=[[1800.]], frames=[[[1800.]]],
                  state_identity=dict(final_frame_index=0),
                  solver=dict(optimizer_calls=112, terminal_update_evaluated=True),
                  evaluation=dict(status='recovered'))
    result = dict(id='FWI_LAYERED', variant='noise',
                  provenance=dict(generator_fingerprint='frozen',
                                  candidate_execution=dict(batch_writer_sha256=batch.FROZEN_BATCH)),
                  export_precision_significant_digits=10, parameters=dict(iterations=28),
                  methods={'fwi-l2':method, 'fwi-multiscale':method})
    path.write_text(json.dumps(result))
    assert batch.complete(path, 'frozen')
    assert not batch.complete(path, 'different')
    with monkeypatch.context() as patch:
        patch.setattr(batch, 'FROZEN_BATCH', 'different-writer')
        assert not batch.complete(path, 'frozen')
    result['export_precision_significant_digits'] = 7
    path.write_text(json.dumps(result))
    assert not batch.complete(path, 'frozen')
    result['export_precision_significant_digits'] = 10
    result['parameters']['iterations'] = 7
    path.write_text(json.dumps(result))
    assert not batch.complete(path, 'frozen')


@pytest.mark.parametrize('case_id', ['FWI_LAYERED', 'FWI_FAULT', 'FWI_NOISY', 'FWI_CYCLE_SKIP'])
def test_reference_recovery_state_and_forward_replay(case_id):
    assert torch.cuda.is_available(), 'Scientific release gate requires actual CUDA execution'
    torch.set_num_threads(4)
    case = next(c for c in registry() if c['id'] == case_id)
    artifact_directory = os.environ.get('FWI_RECOVERY_ARTIFACTS')
    probe_directory = os.environ.get('FWI_RECOVERY_PROBES')
    if artifact_directory:
        from provenance import generator_fingerprint
        run = json.loads((Path(artifact_directory)/case_id/'reference.json').read_text())
        provenance = run['provenance']
        assert provenance['generator_fingerprint'] == generator_fingerprint(
            'seismic', version=provenance['version']), 'Stale scientific solver'
    elif probe_directory:
        run = json.loads((Path(probe_directory)/f'fwi-{case_id}-reference.json').read_text())
        source = (ROOT/'data-pipeline/seismic.py').read_bytes()
        digest = hashlib.sha256(source).hexdigest()
        if run['probe_solver_sha256'] != digest:
            # Explicitly authorized label-only migration. Byte equivalence proves
            # that no solver constants, operations or model selection changed.
            assert source.count(b'"negative-control"') == 1
            legacy = source.replace(b'"negative-control"', b'"expected-negative-control"')
            assert run['probe_solver_sha256'] == hashlib.sha256(legacy).hexdigest(), 'Stale scientific solver'
            for method in run['methods'].values():
                if method['evaluation']['status'] == 'expected-negative-control':
                    method['evaluation']['status'] = 'negative-control'
    else:
        run = seismic.solve_case(case, 'reference')
    truth = np.asarray(run['truth'])
    initial = np.asarray(run['initial'])
    initial_rmse = np.sqrt(np.mean((truth-initial)**2))
    with torch.no_grad():
        # Rebuild the full-rate observations to validate history as well as the 4 ms export.
        torch.manual_seed(case['seed'])
        clean = seismic.simulate(torch.tensor(truth.T, device='cuda', dtype=torch.float32),
                                 run['frequency'], nt=run['parameters']['record_samples'])
        obs = clean+torch.randn_like(clean)*run['parameters']['noise_sigma']
    expected_statuses = {
        'FWI_LAYERED': {'fwi-l2': 'recovered', 'fwi-multiscale': 'recovered'},
        'FWI_FAULT': {'fwi-l2': 'recovered', 'fwi-multiscale': 'recovered'},
        'FWI_NOISY': {'fwi-l2': 'unresolved', 'fwi-multiscale': 'unresolved'},
        'FWI_CYCLE_SKIP': {'fwi-l2': 'negative-control', 'fwi-multiscale': 'negative-control'},
    }
    for method_id, result in run['methods'].items():
        model = np.asarray(result['model'])
        rmse = np.sqrt(np.mean((model-truth)**2))
        assert result['metrics']['velocity_rmse'] == pytest.approx(rmse, rel=1e-6)
        assert result['metrics']['initial_velocity_rmse'] == pytest.approx(initial_rmse, rel=1e-6)
        if case_id != 'FWI_CYCLE_SKIP':
            assert rmse < initial_rmse, 'Nominal whole-model recovery must improve the independent start'
        assert result['evaluation'] == seismic.recovery_evaluation(
            result['metrics'], challenge=case_id == 'FWI_CYCLE_SKIP')
        assert result['evaluation']['status'] == expected_statuses[case_id][method_id]
        assert result['solver']['lbfgs_max_eval_per_call'] == 25
        if case_id == 'FWI_LAYERED':
            # With max_iter=1 and PyTorch's default max_eval=1, every call has
            # only its entry and one trial closure, so no Wolfe search occurs.
            assert result['solver']['closure_evaluations'] > 2*result['solver']['optimizer_calls']
        if result['evaluation']['status'] == 'recovered':
            assert result['metrics']['active_wrms'] <= 2
            assert result['metrics']['withheld_wrms'] <= 2
        if result['evaluation']['status'] == 'unresolved':
            assert max(result['metrics']['active_wrms'], result['metrics']['withheld_wrms']) > 2
        identity = result['state_identity']
        np.testing.assert_array_equal(model, result['frames'][identity['final_frame_index']])
        assert identity['predictions'] == 'final-model'
        assert result['frame_history_indices'][-1] == identity['selected_iteration']
        assert result['history_records'][-1]['update'] == run['parameters']['iterations']
        with torch.no_grad():
            pred = seismic.simulate(torch.tensor(model.T, dtype=torch.float32, device='cuda'),
                                    run['frequency'], nt=run['parameters']['record_samples'])
        np.testing.assert_allclose(pred.cpu().numpy()[:, :, ::8], result['predicted'], rtol=2e-5, atol=2e-5)
        np.testing.assert_allclose((obs-pred).cpu().numpy()[:, :, ::8], result['residual'], rtol=2e-4, atol=2e-5)
        assert result['history'][-1] == pytest.approx(float(seismic._relative_mse(pred, obs)), rel=2e-5)
        active = torch.tensor(run['active_receivers'], device='cuda')
        last = result['history_records'][-1]
        cutoff = result['solver']['cutoffs_hz'][-1]
        data_loss = (seismic.lowpass(pred, cutoff)[:, active]-seismic.lowpass(obs, cutoff)[:, active]).square().mean()
        data_loss /= seismic.lowpass(obs, cutoff)[:, active].square().mean()
        regularization = run['parameters']['regularization']*seismic.physical_roughness(torch.tensor(model.T))
        assert last['objective'] == pytest.approx(float(data_loss)+float(regularization), rel=2e-5)
        for lo, hi, region in [(0, 24, 'shallow'), (24, 48, 'middle'), (48, 96, 'deep')]:
            region_rmse = np.sqrt(np.mean((model[lo:hi]-truth[lo:hi])**2))
            assert result['metrics'][f'{region}_rmse'] == pytest.approx(region_rmse, rel=1e-6)


def test_deepwave_refined_discretization_and_adjoint():
    assert torch.cuda.is_available()
    torch.manual_seed(987)
    v = torch.tensor(seismic.independent_start(), device='cuda', dtype=torch.float64, requires_grad=True)
    target = seismic.simulate(v.detach()+80, nt=1600, receivers=12)
    def objective(model):
        pred = seismic.lowpass(seismic.simulate(model, nt=1600, receivers=12), 5.)
        return (pred-seismic.lowpass(target, 5.)).square().mean()
    loss = objective(v)
    loss.backward()
    direction = v.grad.detach()/v.grad.detach().norm()
    with torch.no_grad():
        finite = (objective(v+direction)-objective(v-direction))/2
    assert float(finite) == pytest.approx(float((v.grad*direction).sum()), rel=3e-3)
    # Accuracy-order comparison is an independent stencil, not independent software.
    with torch.no_grad():
        fourth = seismic.simulate(v.detach(), nt=1600, receivers=12, accuracy=4)
        eighth = seismic.simulate(v.detach(), nt=1600, receivers=12, accuracy=8)
    relative = float((fourth-eighth).norm()/eighth.norm())
    assert relative < .02
