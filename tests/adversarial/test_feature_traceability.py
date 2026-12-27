"""Focused controls for feature traceability. Full acceptance remains separately gated."""
from tests.adversarial._existing_pytest_gate import run_existing
from pathlib import Path
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]

def run_command(script):
    subprocess.run([sys.executable, script], cwd=ROOT, check=True)

def run_frontend_case(file, title):
    npm = "npm.cmd" if os.name == "nt" else "npm"
    subprocess.run([npm, "run", "test", "--", "--run", file, "-t", title], cwd=ROOT/"frontend", check=True)


def test_adversarial_m02_result_inspection_01():
    run_existing('tests/numerics/test_gravity_survey_view.py::test_full_replay_rejects_rehashed_failed_score_before_projection')

def test_adversarial_m02_result_inspection_02():
    run_existing('tests/numerics/test_gravity_survey_view.py::test_archive_bytes_gate_and_exact_actual_frame')

def test_adversarial_m02_result_inspection_03():
    run_existing('tests/numerics/test_gravity_survey_view.py::test_legacy_irls_fit_references_project_without_upgrading_policy')

def test_adversarial_m02_result_inspection_04():
    run_existing('tests/numerics/test_gravity_survey_view.py::test_projection_replays_then_returns_actual_frame_and_development_only')

def test_adversarial_m02_result_inspection_05():
    run_existing('tests/numerics/test_gravity_survey_view.py::test_archive_bytes_gate_and_exact_actual_frame')

def test_adversarial_m02_result_inspection_06():
    run_existing('tests/numerics/test_gravity_survey_view.py::test_full_replay_rejects_rehashed_failed_score_before_projection')

def test_adversarial_m02_result_inspection_07():
    run_existing('tests/numerics/test_gravity_survey_view.py::test_projection_replays_then_returns_actual_frame_and_development_only')

def test_adversarial_m02_result_inspection_08():
    run_existing('tests/numerics/test_gravity_survey_view.py::test_projection_replays_then_returns_actual_frame_and_development_only')

def test_adversarial_m02_result_inspection_09():
    run_existing('tests/numerics/test_gravity_survey_view.py::test_archive_bytes_gate_and_exact_actual_frame')

def test_adversarial_m02_result_inspection_10():
    run_existing('tests/numerics/test_gravity_survey_view.py::test_corrected_cpu2_pool_projection_keeps_phase_and_stage_semantics')

def test_adversarial_m02_result_inspection_11():
    run_existing('tests/numerics/test_gravity_survey_view.py::test_projection_replays_then_returns_actual_frame_and_development_only')

def test_adversarial_m02_result_inspection_12():
    run_existing('tests/numerics/test_gravity_survey_view.py::test_legacy_irls_fit_references_project_without_upgrading_policy')

def test_adversarial_m02_result_inspection_13():
    run_existing('tests/numerics/test_gravity_survey_view.py::test_full_replay_rejects_rehashed_failed_score_before_projection')

def test_adversarial_ops_host_fixture_01():
    run_existing('tests/ops/test_host_fixture.py::test_prepare_and_delete_cli')

def test_adversarial_ops_host_fixture_02():
    run_existing('tests/ops/test_host_fixture.py::test_fixture_boundary_rejection')

def test_adversarial_ops_host_fixture_03():
    run_existing('tests/ops/test_host_fixture.py::test_host_orchestration')

def test_adversarial_ops_host_fixture_04():
    run_existing('tests/ops/test_host_fixture.py::test_host_platform_and_binary_guards')

def test_adversarial_ops_host_fixture_05():
    run_existing('tests/ops/test_host_fixture.py::test_host_fixture_guide')

def test_adversarial_ops_host_fixture_06():
    run_existing('tests/ops/test_host_fixture.py::test_selected_archive_actual_api_cli')

def test_adversarial_profile_incomplete_custody_01():
    run_existing('tests/ops/test_profile_incomplete_custody_controls.py::test_prelaunch_authority_matches_terminal_without_mutating_or_relabelling')

def test_adversarial_profile_incomplete_custody_02():
    run_existing('tests/ops/test_profile_incomplete_custody_controls.py::test_closed_prelaunch_authority_rejects_forgery')

def test_adversarial_profile_incomplete_custody_03():
    run_existing('tests/ops/test_profile_incomplete_custody_controls.py::test_foreign_installation_or_relation_refuses_before_mutation')

def test_adversarial_profile_incomplete_custody_04():
    run_existing('tests/ops/test_profile_incomplete_custody_controls.py::test_either_kernel_group_must_be_closed_and_empty')

def test_adversarial_profile_incomplete_custody_05():
    run_existing('tests/ops/test_profile_incomplete_custody_controls.py::test_replaced_linked_writable_changed_copy_refuses_before_unlink')

def test_adversarial_profile_incomplete_custody_06():
    run_existing('tests/ops/test_profile_incomplete_custody_controls.py::test_each_cleanup_cut_is_resumable_from_immutable_authority')

def test_adversarial_profile_incomplete_custody_07():
    run_existing('tests/ops/test_profile_incomplete_custody_controls.py::test_prelaunch_partial_and_legacy_debt_refuses_unchanged')

def test_adversarial_profile_incomplete_custody_08():
    run_existing('tests/ops/test_profile_incomplete_custody_controls.py::test_complete_receipt_uses_existing_recovery_only')

def test_adversarial_profile_incomplete_custody_09():
    run_existing('tests/ops/test_profile_incomplete_custody_controls.py::test_fresh_native_counter_path_refuses_either_unproved_group')

def test_adversarial_profile_linux_runtime_01():
    run_existing('tests/ops/test_profile_linux_launch.py::test_constructor_rejects_identity_privilege_path_source_and_limit_forgery')

def test_adversarial_profile_linux_runtime_02():
    run_existing('tests/ops/test_profile_linux_launch.py::test_complete_tree_policy_refuses_unlisted_or_altered_import_entries')

def test_adversarial_profile_linux_runtime_03():
    run_existing('tests/ops/test_profile_linux_launch.py::test_collected_unit_stop_requires_manager_and_kernel_absence')

def test_adversarial_profile_linux_runtime_04():
    run_existing('tests/ops/test_profile_linux_launch.py::test_rss_sample_includes_exact_unit_members_but_not_departed_member')

def test_adversarial_profile_linux_runtime_05():
    run_existing('tests/ops/test_profile_linux_launch.py::test_fixed_constructor_uses_immutable_relation_and_operator_configuration')

def test_adversarial_protected_profile_jobs_01():
    run_existing('tests/api/test_profile_jobs.py::test_actual_owned_profile_execution')

def test_adversarial_protected_profile_jobs_02():
    run_existing('tests/api/test_profile_jobs.py::test_owned_admission_and_cancellation')

def test_adversarial_protected_profile_jobs_03():
    run_existing('tests/api/test_profile_jobs.py::test_actual_owned_profile_execution')

def test_adversarial_protected_profile_jobs_04():
    run_existing('tests/api/test_profile_jobs.py::test_owned_admission_and_cancellation')

def test_adversarial_protected_profile_jobs_05():
    run_existing('tests/api/test_profile_jobs.py::test_failed_science_retains_diagnostics')

def test_adversarial_protected_profile_jobs_06():
    run_existing('tests/api/test_profile_jobs.py::test_real_passed_report_rejects_forged_numerical_verdict')

def test_adversarial_protected_profile_jobs_07():
    run_existing('tests/api/test_profile_jobs.py::test_host_flag_closed_preserves_local_route')

def test_adversarial_rebuild_01():
    run_frontend_case('src/test/recovery.test.ts', 'uses the same physical domain')

def test_adversarial_rebuild_02():
    run_frontend_case('src/test/recovery.test.ts', 'uses a fixed case scale')

def test_adversarial_rebuild_03():
    run_frontend_case('src/test/recovery.test.ts', 'does not turn missing metrics')

def test_adversarial_rebuild_04():
    run_frontend_case('src/test/recovery.test.ts', 'separates secondary property scales')

def test_adversarial_scientific_copy_01():
    run_frontend_case('src/test/foundation-routes.test.ts', 'refuses route additions')

def test_adversarial_scientific_copy_02():
    run_frontend_case('src/test/recovery.test.ts', 'renders actual metrics')

def test_adversarial_scientific_copy_03():
    run_frontend_case('src/test/recovery.test.ts', 'does not turn missing metrics')

def test_adversarial_scientific_copy_04():
    run_frontend_case('src/test/foundation-architecture.test.ts', 'rejects product-owned font')

def test_adversarial_scientific_copy_05():
    run_frontend_case('src/test/recovery.test.ts', 'renders actual metrics')

def test_adversarial_scientific_copy_06():
    run_frontend_case('src/test/foundation-routes.test.ts', 'refuses routes that imply')

def test_adversarial_scientific_copy_07():
    run_frontend_case('src/test/recovery.test.ts', 'uses the same physical domain')

def test_adversarial_scientific_recovery_01():
    run_existing('tests/test_recovery.py::test_sigma_changes_inverse_and_final_state_is_exact')

def test_adversarial_scientific_recovery_02():
    run_existing('tests/test_recovery.py::test_evaluation_rejects_perfect_data_but_failed_model')

def test_adversarial_scientific_recovery_03():
    run_existing('tests/test_seismic_recovery.py::test_frequency_filter_has_physical_cutoff_and_gradient')

def test_adversarial_scientific_recovery_04():
    run_existing('tests/test_mt_recovery.py::test_mt_objective_parity_with_mask_and_heteroscedastic_noise')

def test_adversarial_scientific_recovery_05():
    run_command('tests/test_edi.py')

def test_adversarial_scientific_recovery_06():
    run_existing('tests/test_recovery.py::test_gmm_fit_independent_repeatable_and_gradient')

def test_adversarial_scientific_recovery_07():
    run_existing('tests/test_recovery.py::test_conditional_ensemble_repeats_and_does_not_claim_posterior')

def test_adversarial_scientific_recovery_08():
    run_existing('tests/test_rebuild.py::test_learning_split_hashes_and_checkpoint_inference')

def test_adversarial_scientific_recovery_09():
    run_existing('tests/test_recovery.py::test_evaluation_rejects_perfect_data_but_failed_model')

def test_adversarial_scientific_recovery_10():
    run_command('scripts/validate_recovery.py')

def test_adversarial_scientific_result_views_01():
    run_frontend_case("src/test/scientific-result-views.test.ts", 'checks ZIP size and success')

def test_adversarial_scientific_result_views_02():
    run_frontend_case("src/test/scientific-result-views.test.ts", 'opens only original verified members')

def test_adversarial_scientific_result_views_03():
    run_frontend_case("src/test/scientific-result-views.test.ts", 'exports exact gravity observations')

def test_adversarial_scientific_result_views_04():
    run_frontend_case("src/test/scientific-result-views.test.ts", 'links exact XY')

def test_adversarial_scientific_result_views_05():
    run_frontend_case("src/test/scientific-result-views.test.ts", 'restoring visibility changes eligibility')

def test_adversarial_scientific_result_views_06():
    run_frontend_case("src/test/scientific-result-views.test.ts", 'exports literal recorded evaluations')

def test_adversarial_scientific_result_views_07():
    run_frontend_case("src/test/scientific-result-views.test.ts", 'keeps M05 inverse fields null')

def test_adversarial_stead_source_reconciliation_01():
    run_existing('tests/data/test_sources.py::test_stead_is_unverified_provider_metadata_only')

def test_adversarial_stead_source_reconciliation_02():
    run_existing('tests/data/test_sources.py::test_verified_metadata_evidence_rejects_drift')

def test_adversarial_stead_source_reconciliation_03():
    run_existing('tests/data/test_sources.py::test_source_allowlist_and_link_only')

def test_adversarial_stead_source_reconciliation_04():
    run_existing('tests/data/test_sources.py::test_stead_verified_metadata_profile')


"""Focused operations recovery controls."""
from tests.adversarial._existing_pytest_gate import run_existing
from pathlib import Path
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]

def run_command(script):
    subprocess.run([sys.executable, script], cwd=ROOT, check=True)

def run_frontend_case(file, title):
    npm = "npm.cmd" if os.name == "nt" else "npm"
    subprocess.run([npm, "run", "test", "--", "--run", file, "-t", title], cwd=ROOT/"frontend", check=True)


def test_adversarial_ops_recovery_01():
    run_existing("tests/ops/test_backup.py::test_maintenance_rejection")

def test_adversarial_ops_recovery_02():
    run_existing("tests/ops/test_backup.py::test_source_rejection")

def test_adversarial_ops_recovery_03():
    run_existing("tests/ops/test_backup.py::test_path_rejection")

def test_adversarial_ops_recovery_04():
    run_existing("tests/ops/test_backup.py::test_deleted_project_cannot_return")

def test_adversarial_ops_recovery_05():
    run_existing("tests/ops/test_backup.py::test_archive_rejection")

def test_adversarial_ops_recovery_06():
    run_existing("tests/ops/test_backup.py::test_authority_rejection")

def test_adversarial_ops_recovery_07():
    run_existing("tests/ops/test_backup.py::test_operational_contract")

def test_adversarial_ops_recovery_08():
    run_existing("tests/ops/test_backup.py::test_age_failure")

def test_adversarial_ops_recovery_09():
    run_existing("tests/ops/test_backup.py::test_encrypted_roundtrip")

