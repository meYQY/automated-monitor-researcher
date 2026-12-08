import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DRIVER = os.path.dirname(HERE)
HARNESS = os.path.dirname(DRIVER)
for p in (HERE, DRIVER, os.path.join(HARNESS, "lib"), os.path.join(HARNESS, "eval"),
          os.path.join(HARNESS, "evaluator")):
    if p not in sys.path:
        sys.path.insert(0, p)
