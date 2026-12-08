import importlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import call, patch


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.pipelines' / 'build' / 'scripts'))
build = importlib.import_module('build')
BuildAgent = build.BuildAgent
main = build.main


class ParameterRenderingTests(unittest.TestCase):
    def setUp(self):
        self.settings = {
            'infrastructure': {
                'mainRgName': 'example-rg',
                'agentMsiName': 'example-msi',
                'foundryAccountName': 'example-account',
                'foundryProjectName': 'example-project',
                'modelDeploymentName': 'example-deployment',
                'modelName': 'example-model',
            }
        }
        self.template = ROOT / 'infra' / 'main.parameters.template.json'

    def test_renders_settings_and_pipeline_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'parameters' / 'main.parameters.json'
            BuildAgent().render_parameters(self.settings, self.template, output, 'test', 'eastus')
            values = json.loads(output.read_text(encoding='utf-8'))['parameters']
            self.assertEqual(values['FoundryProjectName']['value'], 'example-project')
            self.assertEqual(values['ModleName']['value'], 'example-model')
            self.assertEqual(values['environment']['value'], 'test')
            self.assertEqual(values['region']['value'], 'eastus')
            self.assertTrue(all(not parameter['value'].startswith('__') for parameter in values.values()))

    def test_rejects_unknown_tokens(self):
        with tempfile.TemporaryDirectory() as directory:
            template = Path(directory) / 'template.json'
            template.write_text(json.dumps({'parameters': {'example': {'value': '__UNKNOWN__'}}}), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'Unknown parameter token'):
                BuildAgent().render_parameters(self.settings, template, Path(directory) / 'output.json', 'test', 'eastus')

    def test_rejects_missing_values(self):
        self.settings['infrastructure']['foundryProjectName'] = ''
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, 'Missing value'):
                BuildAgent().render_parameters(self.settings, self.template, Path(directory) / 'output.json', 'test', 'eastus')

    def test_command_line_generates_parameters(self):
        with tempfile.TemporaryDirectory() as directory:
            settings_path = Path(directory) / 'settings.json'
            settings_path.write_text(json.dumps(self.settings), encoding='utf-8')
            output = Path(directory) / 'output.json'
            arm_output = Path(directory) / 'main.json'
            bicep_path = ROOT / 'infra' / 'main.bicep'
            arguments = ['build.py', '-s', str(settings_path), '--template', str(self.template),
                         '--output', str(output), '--environment', 'stage', '--region', 'westus',
                         '--bicep', str(bicep_path), '--arm-output', str(arm_output)]
            with patch.object(sys, 'argv', arguments), patch('build.run_command') as run_command:
                main()
            self.assertEqual(run_command.call_args_list, [
                call(['az', '--help']),
                call(['az', 'bicep', 'build', '--file', str(bicep_path), '--outfile', str(arm_output)]),
            ])
            parameters = json.loads(output.read_text(encoding='utf-8'))['parameters']
            self.assertEqual(parameters['environment']['value'], 'stage')
            self.assertEqual(parameters['region']['value'], 'westus')

    def test_bicep_compilation_failure_propagates(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'main.json'
            error = subprocess.CalledProcessError(1, ['az', 'bicep', 'build'])
            with patch('build.run_command', side_effect=error):
                with self.assertRaises(subprocess.CalledProcessError):
                    BuildAgent().compile_bicep(ROOT / 'infra' / 'main.bicep', output)


if __name__ == '__main__':
    unittest.main()