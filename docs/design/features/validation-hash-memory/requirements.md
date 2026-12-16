# Bounded validation hashing

| ID | statement | gate |
| --- | --- | --- |
| VM-001 | THE file inventory SHALL hash every original byte through one reusable 64KiB buffer while preserving original path and held identity checks and exact digests. | `tests/ops/test_validation_hash_memory.py::test_adversarial_exact_streamed_record_uses_one_bounded_buffer` |
| VM-002 | WHEN hashing allocation fails, THE driver SHALL refuse without retry, partial inventory or leaked stream and emit a fixed diagnostic for top-level allocation refusal. | `tests/ops/test_validation_hash_memory.py::test_adversarial_hash_allocation_failure_closes_stream_without_retry` and `tests/ops/test_validation_hash_memory.py::test_adversarial_top_level_allocation_refuses_without_traceback` |

This reduces allocation churn. It does not establish a new memory admission or scientific acceptance.
