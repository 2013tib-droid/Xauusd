"""Scratch pytest plugin: force a directory enumeration order for Path.glob (sorted or reversed).
Simulates filesystems that enumerate entries differently; never edits the audited sources."""
import os
import pathlib

_order = os.environ.get("IQA_GLOB_ORDER", "sorted")
_real = pathlib.Path.glob


def _glob(self, pattern, *args, **kwargs):
    items = sorted(_real(self, pattern, *args, **kwargs))
    return iter(reversed(items) if _order == "reversed" else items)


pathlib.Path.glob = _glob
