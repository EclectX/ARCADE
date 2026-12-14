"""Run ISCAS85 input-sweep experiments for supported circuit algorithms."""

import logging as log
from Pipeline.Pipeline import Pipeline
from Algorithm.Algorithm import Algorithm
import pathlib
from Config.config import get_config, OUTPUT_DIR

from ..algorithms.iscas85_algorithms import (
    simpler_c17,
    simpler_c432,
    simpler_c499,
    simpler_c880,
    simpler_c1355,
    simpler_c1908,
    simpler_c3540,
)

# V2 algorithms with limited number of parallel inits
from ..algorithms.iscas85_algorithms import simpler_c499_v2, simpler_c880_v2, simpler_c1355_v2, simpler_c1908_v2

local_config_path = pathlib.Path(__file__).parent / "memsim_ecm_config.json"


def run_experiment(algorithm: Algorithm, run_name: str):
    """Run an input sweep for one ISCAS85 algorithm.

    Args:
        algorithm: Algorithm instance to evaluate.
        run_name: Output-directory name for this experiment.
    """
    log.basicConfig(level=log.CRITICAL)

    config = get_config(local_config_path)

    run_dir = OUTPUT_DIR / run_name
    run_dir.mkdir(parents=True, exist_ok=True)

    sweep = Pipeline(config, output_dir=run_dir)

    sweep.run(algorithm)


def run_c17():
    """Run the C17 input-sweep experiment."""
    run_experiment(simpler_c17, "C17")


def run_c432():
    """Run the C432 input-sweep experiment."""
    run_experiment(simpler_c432, "C432")


def run_c499():
    """Run the C499 input-sweep experiment."""
    run_experiment(simpler_c499, "C499")


def run_c499_v2():
    """Run the C499 V2 input-sweep experiment."""
    run_experiment(simpler_c499_v2, "C499_v2")


def run_c880():
    """Run the C880 input-sweep experiment."""
    run_experiment(simpler_c880, "C880")


def run_c880_v2():
    """Run the C880 V2 input-sweep experiment."""
    run_experiment(simpler_c880_v2, "C880_v2")


def run_c1355():
    """Run the C1355 input-sweep experiment."""
    run_experiment(simpler_c1355, "C1355")


def run_c1355_v2():
    """Run the C1355 V2 input-sweep experiment."""
    run_experiment(simpler_c1355_v2, "C1355_v2")


def run_c1908():
    """Run the C1908 input-sweep experiment."""
    run_experiment(simpler_c1908, "C1908")


def run_c1908_v2():
    """Run the C1908 V2 input-sweep experiment."""
    run_experiment(simpler_c1908_v2, "C1908_v2")


def run_c3540():
    """Run the C3540 input-sweep experiment."""
    run_experiment(simpler_c3540, "C3540")
