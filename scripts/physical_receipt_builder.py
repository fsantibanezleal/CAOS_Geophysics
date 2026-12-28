"""Project observed private protocol transitions into a sealable receipt.

The caller owns OS evidence, parent measurements and visibility evidence. This
projection cannot establish those facts or grant platform admission.
"""
import json

from scripts.physical_accounting_protocol import ProtocolSession, RecordKind, decode_record


class ObservedSession:
    def __init__(self, start_frame, platform, controller_sha256):
        decode_record(RecordKind.START, start_frame)
        self.start = json.loads(start_frame)
        self.platform = platform.value
        self.controller_sha256 = controller_sha256
        self.session = ProtocolSession.from_start(start_frame, platform, controller_sha256)
        self.started = self.stopped = self.drained = self.exit_code = None
        self.last = None
        self.max_gap = self.max_query = 0
        self.reason = None
        self.failed = False

    def contained(self, at):
        return self.session.assert_contained(self.start['attempt_id'], self.start['object_token'], at)

    def started_at(self, at):
        decision = self.session.assert_started(self.start['attempt_id'], self.start['object_token'], at)
        self.started = at
        return decision

    def consume_control(self, frame):
        decision = self.session.consume_control(frame)
        self.failed |= decision.computation_failed
        return decision

    def request_stop(self, reason, at):
        decision = self.session.request_stop(reason, at)
        self.reason, self.stopped, self.failed = reason, at, True
        return decision

    def _observe(self, frame, final):
        decode_record(RecordKind.SAMPLE, frame)
        sample = json.loads(frame)
        decision = (self.session.consume_final_sample(frame) if final
                    else self.session.consume_sample(frame))
        if not final:
            previous = self.started if self.last is None else self.last['monotonic_ns']
            self.max_gap = max(self.max_gap, sample['monotonic_ns'] - previous)
        self.max_query = max(self.max_query, sample['query_duration_ns'])
        self.last = sample
        self.failed |= decision.computation_failed
        return decision

    def consume_sample(self, frame):
        return self._observe(frame, False)

    def consume_final_sample(self, frame):
        return self._observe(frame, True)

    def assert_drained(self, attempt, token, stopped, drained, empty, exit_code):
        decision = self.session.assert_drained(attempt, token, stopped, drained, empty, exit_code)
        self.stopped, self.drained, self.exit_code = stopped, drained, exit_code
        self.failed |= decision.computation_failed
        return decision

    def receipt(self, *, samples, controller_cpu_ns, controller_wall_ns, peak_private_bytes,
                visibility_evidence_sha256):
        if self.session.phase != 'FINAL_CHECKED' or self.last is None:
            raise ValueError('accounting_transition_invalid')
        last = self.last
        limits = self.start['limits']
        parent_limit = self.start['parent_limits']['cpu_ceiling_ns']
        parent_failed = (controller_cpu_ns > parent_limit or peak_private_bytes > 67108864
                         or controller_wall_ns > limits['wall_ns'])
        verdict = ('failed_final_overbudget' if last['cpu_ns'] > limits['cpu_ceiling_ns'] else
                   'failed_control' if self.failed or parent_failed else 'complete_within_budget')
        binding = {key: self.start[key] for key in ('input_sha256', 'request_sha256', 'source_commit',
                   'runtime_sha256', 'module_set_sha256', 'profile_sha256')}
        binding['controller_sha256'] = self.controller_sha256
        result = dict(schema='physical-accounting-receipt-1', attempt_id=self.start['attempt_id'],
                      job_id=self.start['job_id'], object_token=self.start['object_token'],
                      platform=self.platform, binding=binding, verdict=verdict,
                      stop_reason=self.reason or 'clean_exit', limits=limits.copy(),
                      final=dict(status='complete', native=last['native'].copy(), cpu_ns=last['cpu_ns'],
                                 empty_verified=True, root_exit_code=self.exit_code, final_reads=3,
                                 monotonic_ns=last['monotonic_ns']),
                      timing=dict(started_ns=self.started, stopped_ns=self.stopped, drained_ns=self.drained,
                                  finalized_ns=last['monotonic_ns'], max_observe_gap_ns=self.max_gap,
                                  max_query_duration_ns=self.max_query,
                                  kill_interval_ns=self.drained - self.stopped if self.reason else 0,
                                  visibility_evidence_sha256=visibility_evidence_sha256),
                      samples=samples, controller=dict(cpu_ns=controller_cpu_ns, wall_ns=controller_wall_ns,
                                                       peak_private_bytes=peak_private_bytes),
                      cleanup=dict(object_drained=True, object_released=False, receipt_acknowledged=False,
                                   filesystem_debt_resolved=False),
                      nonclaims=dict(production_approved=False, physics_certified=False,
                                     recovery_adapter_approved=False, hard_zero_overshoot_guaranteed=False))
        # Check structural validity before the caller attempts durable storage.
        decode_record(RecordKind.RECEIPT, json.dumps(result, sort_keys=True, separators=(',', ':'),
                                                    allow_nan=False).encode('ascii'))
        return result
