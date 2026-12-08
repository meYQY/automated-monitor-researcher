"""Local evaluation runner (see amr_eval.run)."""

import os as _os
import sys as _sys

try:   # the metric module ships in harness/eval (bound at /opt/amr/eval in the container)
    import metric as _metric  # noqa: F401
except ImportError:   # installed from the source tree (pip install -e .): use the tree's harness/eval
    _eval = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))), "eval")
    if _os.path.isfile(_os.path.join(_eval, "metric.py")):
        _sys.path.insert(0, _eval)
