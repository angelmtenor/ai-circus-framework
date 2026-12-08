"""Models trained before an upgrade still load.

Regression: shap 0.54 dropped its numba dependency, so the lock removed numba, and every explainer pickled by
shap <= 0.52 (all models trained before that upgrade) failed in joblib.load() with
`ModuleNotFoundError: No module named 'numba'`: each prediction request hung until the client gave up.
"""

from __future__ import annotations

import importlib.util

import pytest


@pytest.mark.parametrize("module", ["numba", "shap", "lightgbm"])
def test_modules_old_artifacts_reference_are_installed(module: str) -> None:
    assert importlib.util.find_spec(module) is not None
