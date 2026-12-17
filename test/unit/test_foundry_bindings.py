import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
TEMPLATE = REPO / 'infra' / 'main.parameters-template.json'
BICEP = REPO / 'infra' / 'main.bicep'
BINDINGS = REPO / 'src' / 'Deploy' / 'Foundry' / 'ReconcileFoundry.json'


@pytest.fixture(scope='module')
def template():
    return json.loads(TEMPLATE.read_text(encoding='utf-8'))['parameters']


@pytest.fixture(scope='module')
def manifest():
    return json.loads(BINDINGS.read_text(encoding='utf-8'))


def test_template_parameters_match_bicep(template):
    declared = set(re.findall(r'^param (\w+)', BICEP.read_text(encoding='utf-8'), re.M))
    assert set(template) == declared


def test_every_template_entry_is_a_value_token(template):
    for name, entry in template.items():
        assert list(entry) == ['value'], f'{name} must only define "value"'
        assert re.fullmatch(r'__[A-Za-z0-9]+__', entry['value']), f'{name} must be a token'


def test_every_token_has_a_binding_and_every_binding_is_used(template, manifest):
    tokens = {entry['value'] for entry in template.values()}
    rules = {rule['find'] for rule in manifest['reconcile']}
    assert tokens - rules == set(), 'tokens without a binding'
    assert rules - tokens == set(), 'bindings without a token'


def test_bindings_resolve_against_sample_settings(template, manifest):
    import importlib.util

    path = REPO / '.pipelines' / 'scripts' / 'release' / 'reconcile_release.py'
    spec = importlib.util.spec_from_file_location('reconcile_release', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def sample(expression):
        dotted = re.fullmatch(r'\$config\(([A-Za-z0-9_.]+)\)', expression).group(1)
        return dotted

    settings = {}
    expressions = [manifest['deployment'][key] for key in manifest['deployment']]
    expressions += [rule['replaceWith'] for rule in manifest['reconcile']]
    for expression in expressions:
        node = settings
        *parents, leaf = sample(expression).split('.')
        for part in parents:
            node = node.setdefault(part, {})
        node[leaf] = False if leaf in ('createResourceGroup', 'disableLocalAuth') else 10 if leaf == 'deploymentCapacity' else f'{leaf}-value'

    parameter_file = module.ArmParameterFile.model_validate({
        '$schema': 'schema', 'contentVersion': '1.0.0.0', 'parameters': template,
    })
    resolved, context = module.reconcile_parameters(parameter_file, module.BindingManifest.model_validate(manifest), settings)
    assert context.resource_group_name == 'foundryGroupName-value'
    assert context.create_resource_group is False
    assert resolved.parameters['deploymentCapacity'].value == 10
    assert all(not str(p.value).startswith('__') for p in resolved.parameters.values())
