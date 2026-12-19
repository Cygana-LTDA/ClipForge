"""Asset catalog of the Cenário 3D, its explicit fetch command and the CC BY credits (see catalog.py,
fetch.py and credits.py)."""
from .catalog import (ACCEPTED_LICENSES, ASSETS_ENV, ATTRIBUTION_LICENSES, LIBRARY_PATH, Asset, AssetFile, Library,
                      LibraryError, default_assets_root, load_library, parse_library)

__all__ = ["ACCEPTED_LICENSES", "ASSETS_ENV", "ATTRIBUTION_LICENSES", "LIBRARY_PATH", "Asset", "AssetFile", "Library",
           "LibraryError", "default_assets_root", "load_library", "parse_library"]
