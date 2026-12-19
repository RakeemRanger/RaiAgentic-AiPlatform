"""Pipeline wiring checks for the post-deploy validation.

These need no Azure access. They catch the mistakes that otherwise only show up
after a release has already deployed: a wrong settings path, a script or
requirements file that does not exist, or a caller that never passes the hook.

Kept outside ``test/`` on purpose: the build runs ``pytest test`` and this suite
reads release pipeline files, which are not part of a build's contract.
"""
import json
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
RELEASE_DIR = REPO / '.pipelines' / 'release'
TEMPLATE = RELEASE_DIR / 'templates' / 'PostDeployValidations.yml'
SCRIPT = REPO / '.pipelines' / 'scripts' / 'release' / 'deployment_validations.py'
REQUIREMENTS = SCRIPT.with_name('requirements.txt')
TEMPLATE_REF = '/.pipelines/release/templates/PostDeployValidations.yml@self'

CALLERS = {
    'unofficial': RELEASE_DIR / 'RaiAgentic-AiPlatform.Release.Unofficial.yml',
    'official': RELEASE_DIR / 'RaiAgentic-AiPlatform.Release.Official.yml',
}


def load(path):
    return yaml.safe_load(path.read_text(encoding='utf-8'))


def environment_values(caller):
    """The environment values a caller offers, from its `environment` parameter."""
    for parameter in load(caller)['parameters']:
        if parameter['name'] == 'environment':
            return parameter['values']
    raise AssertionError(f'{caller.name} has no environment parameter')


@pytest.mark.parametrize('kind', CALLERS)
def test_caller_passes_the_validation_template(kind):
    extends = load(CALLERS[kind])['extends']['parameters']
    steps = extends['validationSteps']
    assert [step['template'] for step in steps] == [TEMPLATE_REF]
    assert set(steps[0]['parameters']) == {'environment', 'geography'}


@pytest.mark.parametrize('kind', CALLERS)
def test_caller_runs_validation_after_reconcile_not_instead_of_it(kind):
    extends = load(CALLERS[kind])['extends']['parameters']
    assert extends['reconcileSteps'], 'reconcileSteps must stay wired'
    assert 'validationSteps' in extends


def test_template_declares_the_parameters_callers_pass():
    declared = {parameter['name'] for parameter in load(TEMPLATE)['parameters']}
    assert {'environment', 'geography'} <= declared


def test_template_is_a_steps_template_without_resources():
    document = load(TEMPLATE)
    assert 'steps' in document
    assert 'resources' not in document, 'repository resources are only allowed in the root pipeline'


def test_template_logs_in_to_azure_and_runs_the_script():
    steps = load(TEMPLATE)['steps']
    azure_cli = [step for step in steps if step.get('task', '').startswith('AzureCLI@')]
    assert azure_cli, 'the script needs a logged-in az context'
    assert azure_cli[0]['inputs']['azureSubscription'] == 'rai-ccf-arm-dev'
    script_text = azure_cli[0]['inputs']['inlineScript']
    assert 'deployment_validations.py' in script_text
    assert 'requirements.txt' in script_text
    assert 'exit $LASTEXITCODE' in script_text, 'a failing script must fail the stage'


def test_script_and_requirements_the_template_runs_exist():
    assert SCRIPT.is_file()
    assert REQUIREMENTS.is_file()
    pinned = {line.split('==')[0] for line in REQUIREMENTS.read_text().splitlines() if '==' in line}
    assert {'agent-framework', 'agent-framework-foundry', 'azure-identity'} <= pinned


@pytest.mark.parametrize('kind', CALLERS)
def test_every_environment_a_caller_offers_has_a_settings_file_with_the_required_keys(kind, settings_root):
    """The template builds <settings>/src/Agentic/<env>/<geography>-<env>.json from the parameters."""
    for environment in environment_values(CALLERS[kind]):
        path = settings_root / 'src' / 'Agentic' / environment / f'eastus-{environment}.json'
        assert path.is_file(), f'{path} is missing; the validation step would fail for {environment}'
        infrastructure = json.loads(path.read_text(encoding='utf-8'))['foundryAgents']['infrastructure']
        for key in ('foundryModelDeploymentName', 'foundryProjectEndpoint'):
            assert infrastructure.get(key), f'{path.name} has no {key}'


def test_the_settings_path_in_the_template_matches_the_layout_the_test_checks():
    script_text = next(
        step['inputs']['inlineScript'] for step in load(TEMPLATE)['steps']
        if step.get('task', '').startswith('AzureCLI@')
    )
    assert 'Rai.Agentic.Settings' in script_text
    assert (
        "src/Agentic/${{ parameters.environment }}/"
        "${{ parameters.geography }}-${{ parameters.environment }}.json"
    ) in script_text
