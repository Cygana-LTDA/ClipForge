"""No test reads or fills the cache of the machine (~/.cache/clipforge/vertical-ad)."""
import pytest

from media import media_cache


@pytest.fixture(autouse=True)
def _own_cache(tmp_path_factory, monkeypatch):
    monkeypatch.setenv(media_cache.ENV, str(tmp_path_factory.mktemp("cache")))
