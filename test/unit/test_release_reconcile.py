import importlib.util
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

RESOLVER_PATH = Path(__file__).resolve().parents[2] / ".pipelines" / "scripts" / "release" / "reconcile_release.py"
RESOLVER_SPEC = importlib.util.spec_from_file_location("resolve_deployment", RESOLVER_PATH)
if RESOLVER_SPEC is None or RESOLVER_SPEC.loader is None:
    raise ImportError(f"Cannot load deployment resolver from {RESOLVER_PATH}")
resolve_deployment = importlib.util.module_from_spec(RESOLVER_SPEC)
RESOLVER_SPEC.loader.exec_module(resolve_deployment)


def test_resolves_parameters_and_deployment_context(tmp_path):
    settings = {
        "sreAgent": {
            "mainRgName": "rai-agent-test-rg",
            "agentMsiName": "rai-agent-test-msi",
            "sreAgentName": "rai-agent-test",
            "geography": {"azure_name": "eastus"},
            "createResourceGroup": True,
        }
    }
    template = {
        "$schema": "https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#",
        "contentVersion": "1.0.0.0",
        "parameters": {
            "region": {"value": "__AgentRegion__"},
            "msi_name": {"value": "__AgentMsiName__"},
            "sreAgentName": {"value": "__AgentName__"},
        },
    }
    manifest = {
        "deployment": {
            "resourceGroupName": "$config(sreAgent.mainRgName)",
            "location": "$config(sreAgent.geography.azure_name)",
            "createResourceGroup": "$config(sreAgent.createResourceGroup)",
        },
        "reconcile": [
            {"find": "__AgentRegion__", "replaceWith": "$config(sreAgent.geography.azure_name)"},
            {"find": "__AgentMsiName__", "replaceWith": "$config(sreAgent.agentMsiName)"},
            {"find": "__AgentName__", "replaceWith": "$config(sreAgent.sreAgentName)"},
        ],
    }

    paths = {
        "settings": tmp_path / "settings.json",
        "template": tmp_path / "parameters.template.json",
        "manifest": tmp_path / "bindings.json",
    }
    paths["settings"].write_text(json.dumps(settings), encoding="utf-8")
    paths["template"].write_text(json.dumps(template), encoding="utf-8")
    paths["manifest"].write_text(json.dumps(manifest), encoding="utf-8")
    parameters_output = tmp_path / "resolved" / "main.parameters.json"
    context_output = tmp_path / "resolved" / "deployment-context.json"

    context = resolve_deployment.resolve_files(
        paths["settings"], paths["manifest"], paths["template"],
        parameters_output, context_output,
    )

    resolved = json.loads(parameters_output.read_text(encoding="utf-8"))
    assert resolved["parameters"]["region"]["value"] == "eastus"
    assert resolved["parameters"]["msi_name"]["value"] == "rai-agent-test-msi"
    assert resolved["parameters"]["sreAgentName"]["value"] == "rai-agent-test"
    assert context.resource_group_name == "rai-agent-test-rg"
    assert context.create_resource_group is True
    assert json.loads(context_output.read_text(encoding="utf-8"))["location"] == "eastus"
    assert json.loads(context_output.read_text(encoding="utf-8"))["createResourceGroup"] is True


def test_rejects_parameter_token_without_binding():
    parameter_file = resolve_deployment.ArmParameterFile.model_validate({
        "$schema": "schema",
        "contentVersion": "1.0.0.0",
        "parameters": {"name": {"value": "__Unbound__"}},
    })
    manifest = resolve_deployment.BindingManifest.model_validate({
        "deployment": {
            "resourceGroupName": "$config(sreAgent.mainRgName)",
            "location": "$config(sreAgent.geography.azure_name)",
            "createResourceGroup": "$config(sreAgent.createResourceGroup)",
        },
        "reconcile": [],
    })
    with pytest.raises(ValueError, match="No reconcile rule"):
        resolve_deployment.reconcile_parameters(
            parameter_file,
            manifest,
            {"sreAgent": {"mainRgName": "rg", "geography": {"azure_name": "eastus"}, "createResourceGroup": False}},
        )


def test_rejects_missing_config_path():
    with pytest.raises(KeyError, match="Config path does not exist"):
        resolve_deployment.get_config_value({}, "$config(sreAgent.missing)")


def test_rejects_invalid_tokens_and_config_expressions():
    with pytest.raises(ValidationError):
        resolve_deployment.ReconcileRule(find="_bad_", replaceWith="$config(sreAgent.name)")
    with pytest.raises(ValidationError):
        resolve_deployment.ReconcileRule(find="__Good__", replaceWith="$settings(sreAgent.name)")