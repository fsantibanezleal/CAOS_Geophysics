"""Run the predeclared M04 independent synthetic study in separate stages."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'data-pipeline'))
import magnetic_independent_study as study
import magnetic_newton_matrix as matrix
import magnetic_newton_freeze as freeze


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', required=True, type=Path)
    parser.add_argument('stage', choices=('generate', 'calibrate', 'freeze', 'evaluate'))
    args = parser.parse_args()
    directory = study.study_dir(args.directory)
    if args.stage == 'generate':
        receipt = study.generate(directory)
    elif args.stage == 'evaluate':
        receipt = study.evaluate(directory)
    else:
        directory, raw, _, _ = study.load_study(directory)
        target = directory/'matrix'
        if args.stage == 'calibrate':
            result = matrix.run_newton_matrix(raw, target)
            print('selected', result['selected'])
            return
        _, selected, _ = freeze.verify_matrix(raw, target)
        receipt = freeze.freeze_exact(raw, target, target/f"final-refit-{selected['id']}.json")
    print('receipt', receipt.get('schema'), receipt.get('status'), receipt.get('predictive_screen_pass'))


if __name__ == '__main__':
    main()
