/** Source entry points for the numerical procedures shown in Implementation. */
export const algorithmSources: Record<string, { files: string[]; method?: string }> = {
  l2: { files: ["spatial_inverse.py", "gravity_l2.py", "magnetic_calibration.py"], method: "M02" },
  irls: { files: ["gravity_irls_corrected_workflow.py", "gravity_irls_corrected.py", "magnetic_original_optimizer.py"], method: "M02" },
  vector: { files: ["potential.py", "magnetic_forward.py"], method: "M04" },
  "mt-lm": { files: ["electromagnetics.py", "mt_local_inverse.py"], method: "M06" },
  "mt-adam": { files: ["electromagnetics.py"], method: "M06" },
  "mt-neural": { files: ["electromagnetics.py"], method: "M06" },
  "fwi-l2": { files: ["seismic.py", "fwi_user_data.py"], method: "M10" },
  "fwi-multiscale": { files: ["seismic.py", "fwi_diagnostics.py"], method: "M10" },
  "joint-uncoupled": { files: ["joint.py", "joint_survey_workflow.py"], method: "M11" },
  joint: { files: ["joint.py", "joint_survey_objective.py"], method: "M11" },
  pgi: { files: ["joint.py", "petrophysics.py"], method: "M11" },
  cnn: { files: ["learning.py"] },
  autoencoder: { files: ["learning.py"] },
};
