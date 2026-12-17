import argparse
import json
import re
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

CONFIG_FIND_PATTERN = re.compile(r"__[A-Za-z0-9]+__")
CONFIG_REPLACE_WITH_PATTERN = re.compile(r"\$config\(([A-Za-z0-9_.]+)\)")

class ReconcileRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    find: str
    replace_with: str = Field(alias="replaceWith")

    @field_validator("find")
    @classmethod
    def validate_token(cls, value: str) -> str:
        if not CONFIG_FIND_PATTERN.fullmatch(value):
            raise ValueError(f"Invalid token: {value!r}")
        return value

    @field_validator("replace_with")
    @classmethod
    def validate_config_expression(cls, value: str) -> str:
        if not CONFIG_REPLACE_WITH_PATTERN.fullmatch(value):
            raise ValueError(f"Invalid config expression: {value!r}")
        return value


class DeploymentBinding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resource_group_name: str = Field(alias="resourceGroupName")
    location: str
    create_resource_group: str = Field(alias="createResourceGroup")

    @field_validator("resource_group_name", "location", "create_resource_group")
    @classmethod
    def validate_config_expression(cls, value: str) -> str:
        if not CONFIG_REPLACE_WITH_PATTERN.fullmatch(value):
            raise ValueError(f"Invalid config expression: {value!r}")
        return value


class BindingManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    deployment: DeploymentBinding
    reconcile: list[ReconcileRule]

    @model_validator(mode="after")
    def require_unique_tokens(self):
        tokens = [rule.find for rule in self.reconcile]
        if len(tokens) != len(set(tokens)):
            raise ValueError("Each find token must be unique")
        return self


class ArmParameter(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: Any


class ArmParameterFile(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    schema_uri: str = Field(alias="$schema")
    content_version: str = Field(alias="contentVersion")
    parameters: dict[str, ArmParameter]


class DeploymentContext(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    resource_group_name: str = Field(alias="resourceGroupName")
    location: str
    create_resource_group: bool = Field(alias="createResourceGroup")


def get_config_value(settings: dict[str, Any], expression: str) -> Any:
    match = CONFIG_REPLACE_WITH_PATTERN.fullmatch(expression)
    if not match:
        raise ValueError(f"Invalid config expression: {expression!r}")

    value: Any = settings
    for key in match.group(1).split("."):
        if not isinstance(value, dict) or key not in value:
            raise KeyError(f"Config path does not exist: {match.group(1)!r}")
        value = value[key]

    if value is None or (isinstance(value, str) and not value.strip()):
        raise ValueError(f"Config path has no value: {match.group(1)!r}")
    return value


def reconcile_parameters(
    parameter_file: ArmParameterFile,
    manifest: BindingManifest,
    settings: dict[str, Any],
) -> tuple[ArmParameterFile, DeploymentContext]:
    rules = {rule.find: rule for rule in manifest.reconcile}
    used_tokens: set[str] = set()

    for parameter in parameter_file.parameters.values():
        value = parameter.value
        if isinstance(value, str) and CONFIG_FIND_PATTERN.fullmatch(value):
            rule = rules.get(value)
            if rule is None:
                raise ValueError(f"No reconcile rule found for token {value!r}")
            parameter.value = get_config_value(settings, rule.replace_with)
            used_tokens.add(value)

    unused_tokens = set(rules) - used_tokens
    if unused_tokens:
        raise ValueError(f"Reconcile rules reference tokens not present in the parameter file: {sorted(unused_tokens)}")

    context = DeploymentContext(
        resourceGroupName=get_config_value(settings, manifest.deployment.resource_group_name),
        location=get_config_value(settings, manifest.deployment.location),
        createResourceGroup=get_config_value(settings, manifest.deployment.create_resource_group),
    )
    return parameter_file, context


def resolve_files(settings_path: Path, manifest_path: Path, template_path: Path,
                  parameters_output: Path, context_output: Path) -> DeploymentContext:
    settings = json.loads(settings_path.read_text(encoding="utf-8"))
    manifest = BindingManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    parameter_file = ArmParameterFile.model_validate_json(template_path.read_text(encoding="utf-8"))
    resolved, context = reconcile_parameters(parameter_file, manifest, settings)

    parameters_output.parent.mkdir(parents=True, exist_ok=True)
    context_output.parent.mkdir(parents=True, exist_ok=True)
    parameters_output.write_text(resolved.model_dump_json(by_alias=True, indent=2) + "\n", encoding="utf-8")
    context_output.write_text(context.model_dump_json(by_alias=True, indent=2) + "\n", encoding="utf-8")
    return context


def main() -> None:
    parser = argparse.ArgumentParser(description="Resolve tokenized ARM parameters from environment settings.")
    parser.add_argument("--settings", type=Path, required=True)
    parser.add_argument("--bindings", type=Path, required=True)
    parser.add_argument("--template", type=Path, required=True)
    parser.add_argument("--parameters-output", type=Path, required=True)
    parser.add_argument("--context-output", type=Path, required=True)
    args = parser.parse_args()

    context = resolve_files(
        args.settings,
        args.bindings,
        args.template,
        args.parameters_output,
        args.context_output,
    )
    print(f"Resolved parameters for resource group {context.resource_group_name!r} in {context.location!r}.")


if __name__ == "__main__":
    main()




