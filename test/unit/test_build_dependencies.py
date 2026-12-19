import sys
from pathlib import Path

SCRIPTS_ROOT = Path(__file__).resolve().parents[2] / '.pipelines'
sys.path.insert(0, str(SCRIPTS_ROOT))


def test_build_imports():
    from scripts import run_cmd  # noqa: F401
    from scripts.builds.foundry_arm_build import BuildAgent  # noqa: F401


def test_build_finds_bicep_entrypoint():
    from scripts.builds.foundry_arm_build import BuildAgent

    names = {path.name for path in BuildAgent().fetch_bicep_files()}
    assert 'main.bicep' in names


def test_create_arm_bundle_requires_inputs(tmp_path):
    import pytest
    from scripts.builds.foundry_arm_build import BuildAgent

    with pytest.raises(FileNotFoundError):
        BuildAgent().create_arm_bundle(tmp_path / 'missing.json', tmp_path / 'main.bicep', tmp_path / 'out')
