import pytest

from scripts.physical_counter_monitor import monitor
from tests.worker_accounting.test_protocol import Trace, LINUX, ATTEMPT, TOKEN, sample, encoded


class Fixture:
    def __init__(self, cpu=1000, invalid=False):
        self.now, self.reads, self.stops = 0, 0, []
        self.cpu, self.invalid, self.stopped = cpu, invalid, None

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


def run(f):
    trace = Trace(LINUX)
    decision = monitor(trace.session, f, f, attempt_id=ATTEMPT, object_token=TOKEN,
                       clock=lambda: f.now, wait=f.wait)
    return trace.session, decision


def test_monitor_reaches_three_stable_final_samples():
    session, decision = run(Fixture())
    assert decision.phase == 'FINAL_CHECKED'
    assert session.phase == 'FINAL_CHECKED'
    assert not decision.computation_failed


def test_monitor_stops_on_budget_and_native_error():
    f = Fixture(cpu=57_000_000_000)
    _, decision = run(f)
    assert decision.computation_failed and f.stops == ['cpu_limit']
    f = Fixture(invalid=True)
    with pytest.raises(ValueError, match='native'):
        run(f)
    assert f.stops == ['counter_invalid']
