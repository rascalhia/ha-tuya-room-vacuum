"""Load protocol.py/const.py without importing Home Assistant."""

import pathlib
import sys
import types

PKG = "trv"
_path = pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "tuya_room_vacuum"
_pkg = types.ModuleType(PKG)
_pkg.__path__ = [str(_path)]
sys.modules.setdefault(PKG, _pkg)
