import argparse
import shutil
import sys
from pathlib import Path

SCRIPTS_PARENT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS_PARENT))
from scripts.run_cmd import run_command


class BuildAgent:
    """Builds the environment-neutral ARM bundle from the Bicep sources."""

    def __init__(self):
        self.root_path = Path(__file__).resolve().parents[3]

    def fetch_bicep_files(self):
        return [path for path in (self.root_path / 'infra').rglob('*.bicep') if path.is_file()]

    def create_arm_bundle(self, parameter_template, bicep_entrypoint, output_directory):
        parameter_template = Path(parameter_template)
        bicep_entrypoint = Path(bicep_entrypoint)
        output_directory = Path(output_directory)
        if not parameter_template.is_file():
            raise FileNotFoundError(f'Parameter template not found: {parameter_template}')
        if not bicep_entrypoint.is_file():
            raise FileNotFoundError(f'Bicep entrypoint not found: {bicep_entrypoint}')

        output_directory.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(parameter_template, output_directory / 'main.parameters.template.json')
        run_command([
            'az', 'bicep', 'build',
            '--file', str(bicep_entrypoint),
            '--outfile', str(output_directory / 'main.json'),
        ])
        print(f'Created ARM build bundle in {output_directory}')


def main():
    parser = argparse.ArgumentParser(description='Create the ARM bundle published by the build.')
    parser.add_argument('--template', required=True, help='Tokenized parameter template.')
    parser.add_argument('--bicep', required=True, help='Bicep entrypoint.')
    parser.add_argument('--output-directory', required=True, help='Folder that receives main.json and the parameter template.')
    args = parser.parse_args()
    BuildAgent().create_arm_bundle(args.template, args.bicep, args.output_directory)


if __name__ == '__main__':
    main()
