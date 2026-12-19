import ast
import importlib
import importlib.util
import sys
import warnings
from pathlib import Path

import pytest


def _clear_modules(prefix: str) -> None:
    for name in list(sys.modules):
        if name == prefix or name.startswith(f"{prefix}."):
            sys.modules.pop(name, None)


def test_importing_phoenix_evals_does_not_warn_about_deprecated_templating() -> None:
    _clear_modules("phoenix.evals")

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", DeprecationWarning)
        importlib.import_module("phoenix.evals")

    assert not any(
        "phoenix.evals.templating module is deprecated" in str(w.message) for w in caught
    )


def test_accessing_templating_still_warns_and_returns_module() -> None:
    _clear_modules("phoenix.evals")
    module = importlib.import_module("phoenix.evals")

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", DeprecationWarning)
        templating = module.templating

    assert any("phoenix.evals.templating module is deprecated" in str(w.message) for w in caught)
    assert templating.Template is not None


def test_importing_phoenix_evals_llm_does_not_warn_about_deprecated_wrapper() -> None:
    _clear_modules("phoenix.evals")

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", DeprecationWarning)
        importlib.import_module("phoenix.evals.llm")

    assert not any(
        "phoenix.evals.llm.wrapper module is deprecated" in str(w.message) for w in caught
    )


def test_importing_wrapper_directly_reexports_without_warning() -> None:
    _clear_modules("phoenix.evals.llm")

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", DeprecationWarning)
        wrapper = importlib.import_module("phoenix.evals.llm.wrapper")
        llm = importlib.import_module("phoenix.evals.llm.llm")

    assert not any(
        "phoenix.evals.llm.wrapper module is deprecated" in str(w.message) for w in caught
    )
    assert wrapper.LLM is llm.LLM
    assert wrapper.generate_classification_schema is llm.generate_classification_schema
    assert wrapper.show_provider_availability is llm.show_provider_availability


def _list_public_module_paths() -> list[tuple[str, Path]]:
    spec = importlib.util.find_spec("phoenix.evals")
    assert spec is not None and spec.submodule_search_locations is not None
    package_root = Path(next(iter(spec.submodule_search_locations)))
    public_modules: list[tuple[str, Path]] = []
    for source_path in sorted(package_root.rglob("*.py")):
        relative_parts = source_path.relative_to(package_root).with_suffix("").parts
        if relative_parts[-1] == "__init__":
            relative_parts = relative_parts[:-1]
        if any(part.startswith("_") for part in relative_parts):
            continue
        module_name = ".".join(("phoenix", "evals", *relative_parts))
        public_modules.append((module_name, source_path))
    return public_modules


PUBLIC_MODULE_PATHS = _list_public_module_paths()


def _declares_dunder_all(source_path: Path) -> bool:
    tree = ast.parse(source_path.read_bytes())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "__all__" for target in node.targets
        ):
            return True
        if (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "__all__"
        ):
            return True
    return False


@pytest.mark.parametrize(
    "module_name,source_path", PUBLIC_MODULE_PATHS, ids=[name for name, _ in PUBLIC_MODULE_PATHS]
)
def test_public_module_declares_dunder_all(module_name: str, source_path: Path) -> None:
    assert _declares_dunder_all(source_path), f"{module_name} does not declare __all__"


@pytest.mark.parametrize(
    "module_name", [name for name, _ in PUBLIC_MODULE_PATHS], ids=lambda name: str(name)
)
def test_public_module_dunder_all_names_exist(module_name: str) -> None:
    try:
        module = importlib.import_module(module_name)
    except ModuleNotFoundError as error:
        if error.name is not None and error.name.startswith("phoenix.evals"):
            raise
        pytest.skip(f"optional dependency {error.name} is not installed")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        missing_names = [name for name in module.__all__ if not hasattr(module, name)]
    assert not missing_names, f"{module_name}.__all__ lists undefined names: {missing_names}"
