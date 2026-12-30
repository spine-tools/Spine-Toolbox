#!/usr/bin/env python
"""Precompile Bokeh custom models so that nodejs is not required at runtime.

Run this whenever a custom model's JS/TS source changes. The compiled output is
written to ``spinetoolbox/plotting_resources/compiled_models.json``, which is
committed and shipped in the wheel. At import time ``spinetoolbox.plotting``
feeds it to Bokeh through a cache hook, so end users never need a JS compiler.

Requires nodejs (v18 or newer) to be installed.
"""

import hashlib
import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from bokeh.util.compiler import CustomModel, nodejs_compile  # noqa: E402
from spinetoolbox.plotting import CUSTOM_MODELS  # noqa: E402

OUTPUT = PROJECT_ROOT / "spinetoolbox" / "plotting_resources" / "compiled_models.json"


def compile_model(model_cls: type) -> dict:
    """Compile a single custom model, returning its source hash and compiled implementation."""
    model = CustomModel(model_cls)
    implementation = model.implementation
    compiled = nodejs_compile(implementation.code, lang=implementation.lang, file=implementation.file)
    if "error" in compiled:
        raise RuntimeError(compiled["error"])
    return {
        "source_hash": hashlib.sha256(implementation.code.encode("utf-8")).hexdigest(),
        "code": compiled.code,
        "deps": compiled.deps,
    }


def main() -> None:
    compiled = {CustomModel(model_cls).full_name: compile_model(model_cls) for model_cls in CUSTOM_MODELS}
    OUTPUT.write_text(json.dumps(compiled, indent=2, sort_keys=True) + "\n")
    print(f"Wrote {len(compiled)} model(s) to {OUTPUT}")


if __name__ == "__main__":
    main()
