"""Project-level conftest to limit test discovery to tests/ directory."""

import os
import pytest


def pytest_collection_modifyitems(config, items):
    """Modify collected items to exclude sample_projects tests."""
    rootdir = config.rootdir
    
    # Build a set of item paths to remove
    to_remove = set()
    for item in items:
        if hasattr(item, 'fspath'):
            fpath = str(item.fspath)
            # Check if the path is under sample_projects
            try:
                rel = os.path.relpath(fpath, rootdir)
                if rel.startswith("sample_projects"):  # noqa: E712
                    to_remove.add(item)
            except ValueError:
                pass
    
    # Remove the unwanted items
    for item in to_remove:
        items.remove(item)