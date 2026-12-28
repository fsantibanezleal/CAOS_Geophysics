# Operator-matched residual training

The learned-prior control failed its joint criterion. This experiment trains a
bounded residual network against the same quadrature operator Q used by the
classical baseline. Its input includes the classical Q solution and the original
geometry-normalized A features. Training minimizes normalized velocity error plus
Q-predicted clean-time error and a small correction penalty. The clean times are
available only in authored synthetic training data.

Use 800 training, 160 validation, 160 ID, 80 family-only, 80 acquisition-only and
160 joint cases. Seed bases are 917001, 927001, 937001, 947001, 957001, 967001.
Use the existing family and layout separation. Choose lambda on validation only.
Train 40 epochs with Adam 0.0005, batch 64, seed 97123. The loss weights for
normalized clean Q-time and residual magnitude are 0.1 and 0.025. Select the
epoch with the lowest mean of validation velocity and noisy Q-time ratios among
epochs below one on both, including the unmodified baseline at epoch zero.
Freeze the checkpoint before creating the four test cohorts. Both joint ratios
must be below one. Preserve failures. This is a synthetic study with known Q.
