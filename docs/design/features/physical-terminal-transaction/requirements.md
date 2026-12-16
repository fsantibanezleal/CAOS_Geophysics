# Caller-owned physical failure retirement

Status: implemented with local SQLite controls. Host admission remains separate.

| ID | statement | gate |
| --- | --- | --- |
| PT-001 | WHEN a caller-owned WAL transaction retires a failed physical job, THE operation SHALL keep stage and installed-copy custody, retire the intent and reservation atomically, and leave commit or rollback to the caller. | `tests/api/test_physical_debt_transactions.py::test_adversarial_terminal_visibility_and_copy_charge_belong_to_caller` |
| PT-002 | IF failure occurs after debt or terminal SQL, THEN the operation SHALL roll back only its own savepoint and preserve unrelated pending caller changes and all original reservations. | `tests/api/test_physical_debt_transactions.py::test_adversarial_failure_cut_preserves_caller_and_original_liability` |
| PT-003 | IF transaction, schema, ownership, inventory or SQLite representation is invalid, THEN the operation SHALL refuse without releasing custody. | `tests/api/test_physical_debt_transactions.py::test_adversarial_invalid_native_boundary_refuses_before_changes` and `tests/api/test_physical_debt_transactions.py::test_adversarial_foreign_or_unknown_copy_keeps_custody` |
| PT-004 | THE original isolated entry SHALL retain its WAL and nested-transaction refusals. | `tests/api/test_physical_debt_transactions.py::test_adversarial_original_entry_does_not_gain_wal_admission` |
| PT-005 | WHEN the asynchronous worker requests retirement, THE existing closed dispatcher SHALL use the same original connection and transaction. | `tests/api/test_physical_debt_transactions.py::test_adversarial_async_terminal_uses_original_session_transaction` |
