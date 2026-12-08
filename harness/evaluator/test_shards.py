"""evaluator/launch.py shard_count: small eval sets get fewer shards than eval_gpus (one vLLM start-up, one queue wait)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from launch import shard_count  # noqa: E402

assert shard_count(20, 2, 40) == 1          # the dry subset: 1 shard
assert shard_count(279, 2, 40) == 2         # full dev-val: capped by eval_gpus
assert shard_count(279, 3, 40) == 3
assert shard_count(100, 3, 40) == 3         # ceil(100/40) = 3
assert shard_count(50, 3, 40) == 2
assert shard_count(20, 2, 40, explicit=2) == 2   # --shards wins
assert shard_count(1, 3, 40) == 1
assert shard_count(5, 8, 1) == 5            # never more shards than trajectories
print("ok shard_count")
