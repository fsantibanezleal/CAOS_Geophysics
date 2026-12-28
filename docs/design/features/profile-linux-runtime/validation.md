# Focused validation controls

Portable controls do not establish full native, browser, field or host acceptance.

| requirement | adversarial check | gate |
| --- | --- | --- |
| PLR-001 | Execute test_constructor_rejects_identity_privilege_path_source_and_limit_forgery focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_profile_linux_runtime_01` |
| PLR-002 | Execute test_complete_tree_policy_refuses_unlisted_or_altered_import_entries focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_profile_linux_runtime_02` |
| PLR-003 | Execute test_collected_unit_stop_requires_manager_and_kernel_absence focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_profile_linux_runtime_03` |
| PLR-004 | Execute test_rss_sample_includes_exact_unit_members_but_not_departed_member focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_profile_linux_runtime_04` |
| PLR-005 | Execute test_fixed_constructor_uses_immutable_relation_and_operator_configuration focused control; broader acceptance remains separate | `tests/adversarial/test_feature_traceability.py::test_adversarial_profile_linux_runtime_05` |

## Isolated host evidence

The [candidate qualification](../../../evidence/profile-diagnostic-850635c1.md)
records one authenticated queued ERT job and one traveltime job on the protected
diagnostic lane, with verified originals, exports, owner isolation and exact-unit
extinction. A separate live ERT cancellation proved no result was published and
the receipt was retained. These observations support PLR-001/002/003/004/005
for the exercised cases only. They do not close the complete PLR-003/005 or
HA-02/04/05 gates.

Before admission, bind the final release source and runtime to a separately
installed candidate authority, exercise actual launcher/guardian/worker loss
and resource-limit interventions, and measure at least 20 nominal jobs per
admitted method with p95 wall/RSS/scratch and host capacity budgets. Verify the
documented restricted runner and release inventory. The diagnostic lane has a
fixed isolated account and does not establish the HA-05 DynamicUser runner,
complete CPU accounting, production enablement or public HTTPS acceptance.

The [HA-05 runner procedure](host-runner.md) describes the separately bound
DynamicUser controller and fixed-account guardian worker. Portable tests cover
the command and binding boundaries. Actual systemd execution remains required.
