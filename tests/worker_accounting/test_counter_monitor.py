import pytest

from scripts.physical_counter_monitor import monitor
from scripts.physical_sample_journal import SampleJournal
from tests.worker_accounting.test_protocol import Trace, LINUX, ATTEMPT, TOKEN, sample, encoded, control


class Fixture:
    def __init__(self, cpu=1000, invalid=False, cancel=False):
        self.now, self.reads, self.stops = 0, 0, []
        self.cpu, self.invalid, self.stopped = cpu, invalid, None
        self.cancel = cancel

    def poll(self):
        if self.cancel:
            self.cancel = False
            return encoded(control(action='cancel'))
        return None

    def wait(self, ns):
        self.now += ns

    def observe(self):
        done = self.reads >= 2
        return dict(populated=int(not done), root_reaped=done, adopted_reaped=done)

    def stop(self, reason, at):
        self.stops.append(reason)
        self.stopped = at

    def drain(self):
        self.now += 1
        return self.stopped if self.stopped is not None else self.now, self.now, 0

    def sample(self, *, populated, root_reaped, adopted_reaped):
        if self.invalid:
            raise ValueError('bad native counter')
        self.reads += 1
        self.now += 1
        r = sample(LINUX, self.reads, self.now, self.cpu, bool(not populated))
        return encoded(r)


def run(f, tmp_path):
    trace = Trace(LINUX)
    journal = SampleJournal(tmp_path / 'samples.ndjson', attempt_id=ATTEMPT, object_token=TOKEN, platform=LINUX)
    try:
        decision = monitor(trace.session, f, f, attempt_id=ATTEMPT, object_token=TOKEN,
                           clock=lambda: f.now, wait=f.wait, journal=journal, control=f, wall_ns=120_000_000_000)
        assert journal.seal()['record_count'] == f.reads
    finally:
        journal.close()
    return trace.session, decision


def test_monitor_reaches_three_stable_final_samples(tmp_path):
    session, decision = run(Fixture(), tmp_path)
    assert decision.phase == 'FINAL_CHECKED'
    assert session.phase == 'FINAL_CHECKED'
    assert not decision.computation_failed


def test_monitor_stops_on_budget_and_native_error(tmp_path):
    f = Fixture(cpu=57_000_000_000)
    _, decision = run(f, tmp_path)
    assert decision.computation_failed and f.stops == ['cpu_limit']
    f = Fixture(invalid=True)
    other = tmp_path / 'failure'
    other.mkdir()
    with pytest.raises(ValueError, match='native'):
        run(f, other)
    assert f.stops == ['counter_invalid']


def test_cancel_requests_full_object_stop(tmp_path):
    f = Fixture(cancel=True)
    _, decision = run(f, tmp_path)
    assert decision.computation_failed and f.stops == ['user_cancelled']


def test_root_exit_with_live_descendants_is_not_success(tmp_path):
    f = Fixture()
    f.observe = lambda: dict(populated=1, root_reaped=True, adopted_reaped=False)
    _, decision = run(f, tmp_path)
    assert decision.computation_failed and f.stops == ['unexpected_descendants']
