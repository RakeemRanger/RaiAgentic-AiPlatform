import json
import sys
import argparse
import subprocess
import os
from pathlib import Path
from run_cmd import run_command


class BuildAgent:
    """
    RAI Agentic Build
    """
    def __init__(self):
        self.app = ''

    def get_settings(self, settings_path):
        run_command(['az','--help'])
        with open(settings_path, 'r') as file:
            settings = json.load(file)
        print('Settings loaded successfully')
        return settings

    def render_parameters(self, settings, template_path, output_path, environment, region):
        infrastructure = settings['infrastructure']
        tokens = {
            '__GROUP_NAME__': infrastructure['mainRgName'],
            '__REGION__': region,
            '__MSI_NAME__': infrastructure['agentMsiName'],
            '__ENVIRONMENT__': environment,
            '__FOUNDRY_ACCOUNT_NAME__': infrastructure['foundryAccountName'],
            '__FOUNDRY_PROJECT_NAME__': infrastructure['foundryProjectName'],
            '__MODEL_DEPLOYMENT_NAME__': infrastructure['modelDeploymentName'],
            '__MODEL_NAME__': infrastructure['modelName'],
        }
        with open(template_path, 'r', encoding='utf-8') as file:
            parameters = json.load(file)

        for parameter in parameters['parameters'].values():
            token = parameter['value']
            if not isinstance(token, str) or token not in tokens:
                raise ValueError(f'Unknown parameter token: {token!r}')
            value = tokens[token]
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f'Missing value for parameter token: {token}')
            parameter['value'] = value

        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open('w', encoding='utf-8') as file:
            json.dump(parameters, file, indent=2)
            file.write('\n')
        print(f'Generated ARM parameters: {output}')

    def compile_bicep(self, bicep_path, output_path):
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        run_command(['az', 'bicep', 'build', '--file', str(bicep_path), '--outfile', str(output)])
        print(f'Generated ARM template: {output}')

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--settings', '-s', required=True)
    parser.add_argument('--template', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--environment', required=True)
    parser.add_argument('--region', required=True)
    parser.add_argument('--bicep', required=True)
    parser.add_argument('--arm-output', required=True)
    args = parser.parse_args()
    build = BuildAgent()
    settings = build.get_settings(args.settings)
    build.render_parameters(settings, args.template, args.output, args.environment, args.region)
    build.compile_bicep(args.bicep, args.arm_output)

if __name__ == '__main__':
    main()
