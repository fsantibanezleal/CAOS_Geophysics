# Physical transaction validation

| requirement | adversarial check | gate |
| --- | --- | --- |
| PT-001 | Observe commit and rollback from independent readers. | `tests/api/test_physical_debt_transactions.py::test_adversarial_terminal_visibility_and_copy_charge_belong_to_caller` |
| PT-002 | Inject failures after SQL changes and preserve caller work. | `tests/api/test_physical_debt_transactions.py::test_adversarial_failure_cut_preserves_caller_and_original_liability` |
| PT-003 | Supply foreign or invalid custody records. | `tests/api/test_physical_debt_transactions.py::test_adversarial_invalid_native_boundary_refuses_before_changes` |
| PT-004 | Attempt WAL admission through the isolated entry. | `tests/api/test_physical_debt_transactions.py::test_adversarial_original_entry_does_not_gain_wal_admission` |
| PT-005 | Exercise the original asynchronous session transaction. | `tests/api/test_physical_debt_transactions.py::test_adversarial_async_terminal_uses_original_session_transaction` |
