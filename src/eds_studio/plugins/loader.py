'''
Created on Dec 15, 2026

@author: jgnoss
'''
from __future__ import annotations
import importlib
import importlib.util
import inspect
from pathlib import Path
import pkgutil
from typing import List, Type, TypeVar
from eds_studio.plugins.contracts import (
    DeviceTemplatePlugin,
    ExporterPlugin,
    FunctionalBlockPlugin,
)

T = TypeVar("T")

def _instantiate_subclasses(mod, base_cls: Type[T]) -> List[T]:
    instances: List[T] = []
    for _, obj in inspect.getmembers(mod, inspect.isclass):
        if (
            issubclass(obj, base_cls)
            and obj is not base_cls
            and not inspect.isabstract(obj)
            and obj.__module__ == mod.__name__
        ):
            instances.append(obj())
    return instances

def _discover_plugins(
    builtin_pkg: str,
    user_subdir: Path | None,
    base_cls: Type[T],
) -> List[T]:
    plugins: List[T] = []
    seen_ids: set[str] = set()

    # 1. Built-in package modules (safe even inside PyInstaller/AppImage bundles)
    pkg = importlib.import_module(builtin_pkg)
    for mod_info in sorted(pkgutil.iter_modules(pkg.__path__), key=lambda m: m.name):
        if mod_info.name.startswith("_"):
            continue
        mod = importlib.import_module(f"{builtin_pkg}.{mod_info.name}")
        for inst in _instantiate_subclasses(mod, base_cls):
            pid = getattr(inst, "plugin_id", mod_info.name)
            if pid not in seen_ids:
                plugins.append(inst)
                seen_ids.add(pid)

    # 2. External user plugin folder (<AppConfigDir>/plugins/{templates,exporters})
    if user_subdir and user_subdir.is_dir():
        for py_file in sorted(user_subdir.glob("*.py")):
            if py_file.name.startswith("_"):
                continue
            mod_name = f"eds_user_plugin_{user_subdir.name}_{py_file.stem}"
            spec = importlib.util.spec_from_file_location(mod_name, py_file)
            if spec and spec.loader:
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                for inst in _instantiate_subclasses(mod, base_cls):
                    pid = getattr(inst, "plugin_id", py_file.stem)
                    if pid not in seen_ids:
                        plugins.append(inst)
                        seen_ids.add(pid)

    return plugins

def load_template_plugins(user_plugins_dir: str | Path | None = None) -> List[DeviceTemplatePlugin]:
    subdir = Path(user_plugins_dir) / "templates" if user_plugins_dir else None
    return _discover_plugins("eds_studio.plugins.templates", subdir, DeviceTemplatePlugin)

def load_exporter_plugins(user_plugins_dir: str | Path | None = None) -> List[ExporterPlugin]:
    subdir = Path(user_plugins_dir) / "exporters" if user_plugins_dir else None
    return _discover_plugins("eds_studio.plugins.exporters", subdir, ExporterPlugin)

def load_block_plugins(user_plugins_dir: str | Path | None = None) -> List[FunctionalBlockPlugin]:
    subdir = Path(user_plugins_dir) / "blocks" if user_plugins_dir else None
    blocks = _discover_plugins("eds_studio.plugins.blocks", subdir, FunctionalBlockPlugin)
    return sorted(blocks, key=lambda b: (b.sort_order, b.title))


