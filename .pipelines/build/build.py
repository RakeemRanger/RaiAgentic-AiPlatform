import json
import sys
import argparse
import subprocess
import os

def run_command(cmd: list[str]):
    try:
        results = subprocess.run(cmd, capture_output=True)
        if results.returncode != 0:
            return 1, results.stderr
        return results.returncode, results.stdout
    except Exception as e:
        return 1, e

class BuildAgent:
    """
    RAI Agentic Build
    """
    def __init__(self):
        self.app = ''

    def get_settings(self, ):
        try:
            settings_path = os.gentenv('settingsPath')
        except Exception as e:
            print(e)
        with open(settings_path, 'r') as file:
            settings = json.loads(file)

        print (settings)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--settings', '-s')
    args = parser.parse_args()
    if args.settings is not None:
        build = BuildAgent()
        build.get_settings()

if __name__ == '__main__':
    main()
