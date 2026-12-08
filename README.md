# RaiAgentic-AiPlatform

## Azure DevOps Pipeline

The unofficial build is defined in `.pipelines/build/unofficial-build.yml`. It uses the GitHub service connection `github.com_RakeemRanger (1)` to resolve the `RangerAi.GovernedPipelines` templates and the `Rai.Agentic.Settings` repository. The build job checks out both this repository and the settings repository.

The pipeline extends `/v2/rai-arm-governed-pipeline.yml@templates` on `refs/heads/main`, selects `build-unofficial`, and supplies its own stage through `buildStages`. Template paths are relative to the referenced repository, not to the agent's source directory. Verify the service connection can access both repositories and that the required-template check matches the repository, ref, and path.

The build publishes `drop_raiagentice-aiplatofrom` containing the compiled `main.json` ARM template and generated `main.parameters.json`. The shared unofficial template adds a post-build stage for an SPDX SBOM and Microsoft Security DevOps checks. The current `infra/main.bicep` declares parameters but has no resource or module declarations, so the compiled template contains no resources.

## Running Python

The build's `Agent Build Bundle` PowerShell task runs `.pipelines/build/scripts/build.py` on a `windows-latest` agent. The pipeline constructs `SETTINGS_PATH` from `appName` and `environment` and sets `BUILD_SCRIPT` to the script path. Both use `$(Build.SourcesDirectory)`, which contains separate repository directories for the multi-checkout job. The task passes these variables through its environment and invokes Python with `-s` for the settings file.

The script loads JSON, runs `az --help`, and uses `run_cmd.py` for subprocess execution. Command output is written to the job log; a missing command or nonzero exit fails Python and the PowerShell task. Do not print settings, tokens, or other secrets to logs. `az --help` checks CLI availability only; it does not authenticate to Azure. Azure operations requiring authentication should use an appropriately scoped Azure service connection and an authenticated task.

The build selects Python 3.11 with `UsePythonVersion@0`, installs `test/requirements.txt`, and runs pytest over the entire `test` directory before creating the bundle. Conventionally named unit, functional, and other tests under that directory are discovered; all required service dependencies must be available to the job. Test results are published in JUnit format, and failures prevent the bundle from being published.

The script reads `infra/main.parameters.template.json`, substitutes whole-value tokens from the selected settings plus the pipeline's `environment` and `region` parameters, and compiles `infra/main.bicep` to `main.json`. The region defaults to `eastus` and can be overridden when running the pipeline. Unknown tokens and missing values fail the build. Do not put secrets in settings used to generate the published artifact. The current stage settings contain test resource names; update them before using stage.

For local checks, use Python 3.11 and Azure CLI, then run:

```sh
python .pipelines/build/scripts/build.py -s /path/to/agent-test.json \
	--template infra/main.parameters.template.json --output /tmp/main.parameters.json \
	--environment test --region eastus --bicep infra/main.bicep --arm-output /tmp/main.json
python -m pip install -r test/requirements.txt
python -m pytest test
```

## Release And Reviews

The separate `RangerAi.GovernedPipelines` repository contains official and unofficial ARM release templates. Their shared release job validates the ARM, SBOM, and SARIF artifacts and runs subscription `what-if` only; it does not deploy resources. The current unofficial release expects `drop_arm-template`, not this build's `drop_raiagentice-aiplatofrom`, and does not use the generated parameters. It also runs a subscription-scoped what-if, while this app's Bicep entrypoint targets a resource group. These contracts must be aligned before using the release. The `rai-arm-release` Azure DevOps environment is intended to require one approval from the `Ranger AI Release Approvers` group. Build jobs do not use that environment. Check the environment's **Approvals and checks** in Azure DevOps before relying on the gate.

The governed templates repository has a `CODEOWNERS` file. GitHub enforces owner review only when branch protection or a ruleset requires it; a PR author cannot approve their own PR. The release environment approval is separate from GitHub review.

## Extending Pipeline Scripts

Build and release can share Python utilities when both need them. A possible future layout is `.pipelines/python/pipeline_scripts/` with an `__init__.py`, shared modules, and separate build and release entry points. Add `.pipelines/python` to `PYTHONPATH`, then invoke modules with `python -m pipeline_scripts.build` or `python -m pipeline_scripts.release`. This package and release entry point are not implemented yet. If shared scripts live in the templates repository instead, check out that repository explicitly; a template reference alone does not make its scripts available to a job.

## Troubleshooting

- **Template not found:** Check the repository alias, ref, `.yml` extension, and repository-relative template path.
- **Settings path empty or missing:** Check both repository checkouts, `SETTINGS_PATH`, the selected environment, and runtime variable expansion in the task.
- **Import error:** Check the module name, checkout location, and Python import path. The current helper is alongside `build.py`.
- **Command not found or command failure:** Check the agent's `PATH`, installed tools, and task log. On Windows, `run_command` resolves executables such as `az.cmd` using `PATH`.
- **Missing release artifacts:** Ensure the selected build publishes the expected ARM artifact and the shared post-build stage publishes the SBOM and SARIF evidence.

## References

- [Customize Python pipelines](https://learn.microsoft.com/en-us/azure/devops/pipelines/ecosystems/customize-python)
- [Use YAML templates](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/templates)
- [Pipeline approvals and checks](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/approvals)
- [Required code owner reviews](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners#codeowners-and-branch-protection)