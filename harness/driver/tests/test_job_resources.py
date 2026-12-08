"""The CPU/RAM the briefing promises (cfg cpu_cores / ram_gb) must be what the brain job (and so the sandbox) gets:
brain.sbatch's defaults equal config.example.yaml's values, its successor chain re-requests the config's values, and
brain.py logs the actual allocation (READINESS item 13)."""
import os
import re

import yaml

import common  # noqa: F401
from brain import job_resources_event

DRIVER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class _Log:
    def __init__(self):
        self.events = []

    def event(self, **r):
        self.events.append(r)


def _sbatch():
    return open(os.path.join(DRIVER, "brain.sbatch")).read()


def test_sbatch_defaults_equal_example_config():
    cfg = yaml.safe_load(open(os.path.join(DRIVER, "config.example.yaml")))
    text = _sbatch()
    assert re.search(rf"^#SBATCH --cpus-per-task={cfg['cpu_cores']}$", text, re.M)
    assert re.search(rf"^#SBATCH --mem={cfg['ram_gb']}G$", text, re.M)


def test_successor_chain_requests_the_config_values():
    text = _sbatch()
    chain = text[text.index("--dependency=afterany"):]
    assert '--cpus-per-task="$(cfg cpu_cores 32)"' in chain
    assert '--mem="$(cfg ram_gb 120)G"' in chain
    assert "SLURM_CPUS_PER_TASK" not in chain and "SLURM_MEM_PER_NODE" not in chain


def test_resources_event_matches_and_shortfall():
    log = _Log()
    rec = job_resources_event({"cpu_cores": 32, "ram_gb": 128}, log,
                              environ={"SLURM_CPUS_PER_TASK": "32", "SLURM_MEM_PER_NODE": "131072"})
    assert rec == {"cpus": 32, "ram_gb": 128.0, "briefed_cpus": 32, "briefed_ram_gb": 128, "short": False}
    assert log.events[-1]["kind"] == "brain_job_resources" and log.events[-1]["short"] is False
    rec = job_resources_event({"cpu_cores": 32, "ram_gb": 128}, log,
                              environ={"SLURM_CPUS_PER_TASK": "4", "SLURM_MEM_PER_NODE": "16384"})
    assert rec["short"] is True and rec["cpus"] == 4 and rec["ram_gb"] == 16.0


def test_resources_event_outside_slurm_is_silent():
    log = _Log()
    assert job_resources_event({"cpu_cores": 32, "ram_gb": 128}, log, environ={}) is None
    assert log.events == []
