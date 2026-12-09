import pytest


@pytest.fixture(autouse=True)
def isolated_keys_ng_state(tmp_path_factory, monkeypatch):
    """Keep local security state (vault policy pins) out of the real user profile."""
    monkeypatch.setenv("KEYS_NG_STATE_DIR", str(tmp_path_factory.mktemp("keys-ng-state")))
