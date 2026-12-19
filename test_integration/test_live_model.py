"""Live post-deploy validation against a real Foundry deployment.

Skipped unless RAI_LIVE_VALIDATION=1. It calls the real model, so it needs:
  - the packages in .pipelines/scripts/release/requirements.txt
  - an Azure login (`az login`) whose identity holds a role with the model data
    actions on the Foundry account, e.g. Cognitive Services OpenAI User.
"""
import os
import subprocess
import sys

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(REPO, '.pipelines', 'scripts', 'release', 'deployment_validations.py')

pytestmark = pytest.mark.skipif(
    os.environ.get('RAI_LIVE_VALIDATION') != '1',
    reason='set RAI_LIVE_VALIDATION=1 (and az login) to call the deployed model',
)


def run(settings_path):
    return subprocess.run(
        [sys.executable, SCRIPT, '--settings', str(settings_path)],
        capture_output=True, text=True, timeout=180,
    )


def test_deployed_test_environment_answers_correctly(settings_root):
    result = run(settings_root / 'src' / 'Agentic' / 'test' / 'eastus-test.json')
    assert result.returncode == 0, result.stdout + result.stderr


def test_a_wrong_deployment_name_fails_the_validation(settings_root, tmp_path):
    import json
    settings = json.loads((settings_root / 'src' / 'Agentic' / 'test' / 'eastus-test.json').read_text())
    settings['foundryAgents']['infrastructure']['foundryModelDeploymentName'] = 'does-not-exist'
    broken = tmp_path / 'broken.json'
    broken.write_text(json.dumps(settings), encoding='utf-8')
    assert run(broken).returncode != 0, 'a bad deployment name must not pass validation'
