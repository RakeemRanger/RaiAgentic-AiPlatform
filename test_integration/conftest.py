import os
from pathlib import Path

import pytest

DEFAULT_SETTINGS_ROOT = Path(__file__).resolve().parents[2] / 'Rai.Agentic.Settings'


@pytest.fixture(scope='session')
def settings_root():
    """The Rai.Agentic.Settings checkout. Override with RAI_SETTINGS_ROOT (CI checks it out elsewhere)."""
    root = Path(os.environ.get('RAI_SETTINGS_ROOT', DEFAULT_SETTINGS_ROOT))
    if not (root / 'src' / 'Agentic').is_dir():
        pytest.skip(f'Rai.Agentic.Settings not found at {root}; set RAI_SETTINGS_ROOT')
    return root
