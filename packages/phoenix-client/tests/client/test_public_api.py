import ast
import importlib
from pathlib import Path

import pytest

import phoenix.client

PACKAGE_ROOT = Path(phoenix.client.__file__).parent


def list_public_module_paths() -> list[Path]:
    return sorted(
        path
        for path in PACKAGE_ROOT.rglob("*.py")
        if not any(
            part.startswith("_") and part != "__init__.py"
            for part in path.relative_to(PACKAGE_ROOT).parts
        )
    )


def get_module_name(path: Path) -> str:
    relative_parts = path.relative_to(PACKAGE_ROOT).with_suffix("").parts
    if relative_parts[-1] == "__init__":
        relative_parts = relative_parts[:-1]
    return ".".join(("phoenix.client", *relative_parts))


def declares_all(path: Path) -> bool:
    tree = ast.parse(path.read_text())
    for node in tree.body:
        targets = []
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, ast.AnnAssign):
            targets = [node.target]
        if any(isinstance(target, ast.Name) and target.id == "__all__" for target in targets):
            return True
    return False


PUBLIC_MODULE_PATHS = list_public_module_paths()


@pytest.mark.parametrize("module_path", PUBLIC_MODULE_PATHS, ids=get_module_name)
def test_public_module_declares_all(module_path: Path) -> None:
    assert declares_all(module_path), (
        f"{get_module_name(module_path)} must declare __all__ so that only its intended "
        "names are part of the public API"
    )


@pytest.mark.parametrize("module_path", PUBLIC_MODULE_PATHS, ids=get_module_name)
def test_names_in_all_exist(module_path: Path) -> None:
    module_name = get_module_name(module_path)
    try:
        module = importlib.import_module(module_name)
    except ImportError as error:
        pytest.skip(f"{module_name} needs an optional dependency: {error}")
    missing_names = [name for name in getattr(module, "__all__", []) if not hasattr(module, name)]
    assert not missing_names, f"{module_name}.__all__ lists undefined names: {missing_names}"
