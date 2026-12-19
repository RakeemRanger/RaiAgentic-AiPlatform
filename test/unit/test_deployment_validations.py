import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / '.pipelines' / 'scripts' / 'release' / 'deployment_validations.py'
SPEC = importlib.util.spec_from_file_location('deployment_validations', SCRIPT)
dv = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dv)


def write_settings(tmp_path, **overrides):
    infrastructure = {
        'foundryModelDeploymentName': 'my-deployment',
        'foundryProjectEndpoint': 'https://example.services.ai.azure.com/api/projects/p',
    }
    infrastructure.update(overrides)
    path = tmp_path / 'settings.json'
    path.write_text(json.dumps({'foundryAgents': {'infrastructure': infrastructure}}), encoding='utf-8')
    return path


def fake_model(answer=None, error=None):
    async def ask(infrastructure):
        if error:
            raise error
        return answer
    return ask


def test_loads_required_settings(tmp_path):
    infrastructure = dv.load_foundry_settings(write_settings(tmp_path))
    assert infrastructure['foundryModelDeploymentName'] == 'my-deployment'


@pytest.mark.parametrize('missing', ['foundryModelDeploymentName', 'foundryProjectEndpoint'])
def test_missing_setting_is_a_settings_error(tmp_path, missing):
    with pytest.raises(dv.ValidationError) as caught:
        dv.load_foundry_settings(write_settings(tmp_path, **{missing: ''}))
    assert caught.value.exit_code == dv.EXIT_BAD_SETTINGS
    assert missing in str(caught.value)


def test_missing_file_and_missing_section_are_settings_errors(tmp_path):
    with pytest.raises(dv.ValidationError) as missing_file:
        dv.load_foundry_settings(tmp_path / 'nope.json')
    assert missing_file.value.exit_code == dv.EXIT_BAD_SETTINGS

    path = tmp_path / 'empty.json'
    path.write_text('{}', encoding='utf-8')
    with pytest.raises(dv.ValidationError) as no_section:
        dv.load_foundry_settings(path)
    assert no_section.value.exit_code == dv.EXIT_BAD_SETTINGS


@pytest.mark.parametrize('answer', ['RangerAi', 'rangerai', 'RangerAi.', '  "RangerAi"\n', 'RANGER AI'])
def test_answer_matches_tolerates_case_and_punctuation(answer):
    assert dv.answer_matches(answer)


@pytest.mark.parametrize('answer', ['', 'Azure OpenAI', 'I am RangerAi and also other things', None])
def test_answer_matches_rejects_other_answers(answer):
    assert not dv.answer_matches(answer)


def test_validate_returns_the_answer_when_it_matches(tmp_path):
    assert dv.validate(write_settings(tmp_path), ask=fake_model('RangerAi')) == 'RangerAi'


def test_validate_fails_on_a_wrong_answer(tmp_path):
    with pytest.raises(dv.ValidationError) as caught:
        dv.validate(write_settings(tmp_path), ask=fake_model('Something else'))
    assert caught.value.exit_code == dv.EXIT_VALIDATION_FAILED


@pytest.mark.parametrize('message, exit_code', [
    ('Error code: 401 - Unauthorized', dv.EXIT_AUTH_FAILED),
    ('Error code: 403 - PermissionDenied', dv.EXIT_AUTH_FAILED),
    ('Error code: 404 - DeploymentNotFound', dv.EXIT_VALIDATION_FAILED),
    ('connection reset', dv.EXIT_VALIDATION_FAILED),
])
def test_model_errors_map_to_exit_codes(tmp_path, message, exit_code):
    with pytest.raises(dv.ValidationError) as caught:
        dv.validate(write_settings(tmp_path), ask=fake_model(error=RuntimeError(message)))
    assert caught.value.exit_code == exit_code


def test_auth_failure_tells_the_operator_which_role_to_grant(tmp_path):
    with pytest.raises(dv.ValidationError) as caught:
        dv.validate(write_settings(tmp_path), ask=fake_model(error=RuntimeError('Error code: 403')))
    assert 'Cognitive Services OpenAI User' in str(caught.value)


def test_main_returns_zero_on_success(tmp_path, monkeypatch):
    monkeypatch.setattr(dv, 'validate', lambda path: 'RangerAi')
    assert dv.main(['--settings', str(write_settings(tmp_path))]) == dv.EXIT_OK


def test_main_returns_the_error_code_and_logs_an_azure_devops_issue(tmp_path, capsys):
    assert dv.main(['--settings', str(tmp_path / 'nope.json')]) == dv.EXIT_BAD_SETTINGS
    assert '##vso[task.logissue type=error]' in capsys.readouterr().out


def test_main_returns_auth_code_when_the_model_rejects_the_identity(tmp_path, monkeypatch):
    def reject(path):
        raise dv.classify_error(RuntimeError('Error code: 403'))
    monkeypatch.setattr(dv, 'validate', reject)
    assert dv.main(['--settings', str(write_settings(tmp_path))]) == dv.EXIT_AUTH_FAILED
