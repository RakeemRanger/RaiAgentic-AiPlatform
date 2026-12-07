import json
import sys
import argparse
import subprocess
import os
from run_cmd import run_command


class BuildAgent:
    """
    RAI Agentic Build
    """
    def __init__(self):
        self.app = ''

    def get_settings(self, settings_path):
        print(run_command(['az','--help']))
        with open(settings_path, 'r') as file:
            settings = json.load(file)

        print('Settings loaded successfully')
        return settings

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--settings', '-s')
    args = parser.parse_args()
    if args.settings is not None:
        build = BuildAgent()
        build.get_settings(args.settings)

if __name__ == '__main__':
    main()
