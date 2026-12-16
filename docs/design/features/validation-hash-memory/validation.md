# Bounded hashing validation

| requirement | adversarial check | gate |
| --- | --- | --- |
| VM-001 | Exercise empty, boundary and multi-buffer files and reject per-read allocations. | `tests/ops/test_validation_hash_memory.py::test_adversarial_exact_streamed_record_uses_one_bounded_buffer` |
| VM-002 | Inject allocation failures and require stream closure without retry or private diagnostic disclosure. | `tests/ops/test_validation_hash_memory.py::test_adversarial_hash_allocation_failure_closes_stream_without_retry` and `tests/ops/test_validation_hash_memory.py::test_adversarial_top_level_allocation_refuses_without_traceback` |
