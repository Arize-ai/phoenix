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


def list_top_level_bound_names(path: Path) -> list[str]:
    bound_names: list[str] = []
    statements = list(ast.parse(path.read_bytes()).body)
    while statements:
        statement = statements.pop()
        if isinstance(statement, (ast.If, ast.Try)):
            statements.extend(statement.body)
            statements.extend(statement.orelse)
            if isinstance(statement, ast.Try):
                statements.extend(statement.finalbody)
                for handler in statement.handlers:
                    statements.extend(handler.body)
        elif isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bound_names.append(statement.name)
        elif isinstance(statement, ast.ImportFrom) and statement.module == "__future__":
            continue
        elif isinstance(statement, (ast.Import, ast.ImportFrom)):
            bound_names.extend(
                alias.asname or alias.name.partition(".")[0] for alias in statement.names
            )
        elif isinstance(statement, (ast.Assign, ast.AnnAssign)):
            targets = statement.targets if isinstance(statement, ast.Assign) else [statement.target]
            for target in targets:
                bound_names.extend(
                    node.id for node in ast.walk(target) if isinstance(node, ast.Name)
                )
    return bound_names


PUBLIC_MODULE_PATHS = list_public_module_paths()


@pytest.mark.parametrize("module_path", PUBLIC_MODULE_PATHS, ids=get_module_name)
def test_public_module_declares_all(module_path: Path) -> None:
    bound_names = list_top_level_bound_names(module_path)
    if not any(not name.startswith("_") for name in bound_names):
        return
    assert "__all__" in bound_names, (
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
