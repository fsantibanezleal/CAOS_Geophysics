"""Bounded private monitor for an already contained attempt.

The caller supplies the actual OS lifecycle and trusted elapsed clock. This
module cannot launch, prove containment, release an object or publish results.
"""
from __future__ import annotations

GAP_NS = 20_000_000


def monitor(session, counter, lifecycle, *, attempt_id, object_token, clock, wait, journal, control, wall_ns):
    """Observe an asserted running session through verified drain and final reads.

    lifecycle.observe() returns populated/root_reaped/adopted_reaped and
    root_exit_code. stop(reason, at_ns) requests termination of the entire object.
    lifecycle.drain() must independently prove extinction and return its
    stopped_ns, drained_ns, root_exit_code. Any exception requests a stop and
    propagates to the owning controller, which retains the object and debt.
    control.poll() supplies at most one bounded frame or None. The owning
    controller must separately enforce heartbeat/EOF and parent resource limits.
    """
    try:
        while True:
            from scripts.physical_control_channel import ControlLost
            try:
                command = control.poll()
            except ControlLost:
                at = clock()
                session.request_stop('worker_lost', at)
                lifecycle.stop('worker_lost', at)
                break
            if command is not None:
                decision = session.consume_control(command)
                if decision.computation_failed:
                    at = clock()
                    session.request_stop('user_cancelled', at)
                    lifecycle.stop('user_cancelled', at)
                    break
            state = lifecycle.observe()
            frame = counter.sample(populated=state['populated'], root_reaped=state['root_reaped'],
                                   adopted_reaped=state['adopted_reaped'])
            decision = session.consume_sample(frame)
            journal.append(frame)
            if decision.computation_failed:
                reason = {'accounting_cpu_limit': 'cpu_limit',
                          'accounting_observation_gap': 'observe_gap'}.get(decision.reason_code, 'counter_invalid')
                at = clock()
                if reason == 'counter_invalid' and at > wall_ns:
                    reason = 'wall_limit'
                session.request_stop(reason, at)
                lifecycle.stop(reason, at)
                break
            if state['root_reaped'] and state['populated']:
                at = clock()
                session.request_stop('unexpected_descendants', at)
                lifecycle.stop('unexpected_descendants', at)
                break
            if state['populated'] == 0 and state['root_reaped'] and state['adopted_reaped']:
                break
            wait(GAP_NS // 4)
        stopped, drained, exit_code = lifecycle.drain()
        decision = session.assert_drained(attempt_id, object_token, stopped, drained, True, exit_code)
        if decision.phase != 'DRAIN_ASSERTED':
            raise ValueError('accounting_termination_uncertain')
        for index in range(3):
            if index:
                wait(GAP_NS)
            frame = counter.sample(populated=0, root_reaped=True, adopted_reaped=True)
            decision = session.consume_final_sample(frame)
            journal.append(frame)
            if decision.phase == 'FAILED_HELD':
                raise ValueError(decision.reason_code)
        return decision
    except (Exception, KeyboardInterrupt) as failure:
        # Even when the protocol rejects a frame, the actual OS object must
        # remain under its owner's control until independently drained.
        try:
            lifecycle.stop('counter_invalid', clock())
        except Exception as stop_failure:
            failure.add_note(f'Termination request failed: {type(stop_failure).__name__}')
        raise
