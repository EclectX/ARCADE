"""Orchestration and aggregation of memristor model-variation sweeps."""

import json
from tqdm import tqdm
from .InputSweep import InputSweep
from .ModelParameterGenerator import ModelParameterGenerator
from Algorithm.Algorithm import Algorithm
import logging as log
import pathlib
import numpy as np


class ModelVarianceSweep:
    """Run static, Monte Carlo, or parameter-sweep model evaluations.

    A single run executes the input sweep once with static or per-run varied
    parameters. A parameter sweep executes a separate input sweep for each
    generated parameter combination.
    """

    def __init__(self, run_dir: pathlib.Path, config: dict):
        """Initialize the model-variation sweep.

        Args:
            run_dir: Root output directory for run data and summaries.
            config: Circuit and simulation configuration. The
                ``MODEL_VARIATION_TYPE`` setting selects the execution mode.
        """
        self.run_dir = run_dir
        self.config = config
        
        self.variation_type = config["SIMULATION"]["MODEL_VARIATION_TYPE"]

        self.results = []

    def run(self, algorithm: Algorithm):
        """Execute the configured model-variation mode.

        Args:
            algorithm: Algorithm evaluated for each input combination.
        """

        if self.variation_type == "SWEEP":
            self.results = self.run_sweep(algorithm)
        else:
            self.results = self.run_single(algorithm)

    def run_single(self, algorithm: Algorithm):
        """Run one input sweep in STATIC or MONTE_CARLO mode.

        Args:
            algorithm: Algorithm evaluated by the input sweep.

        Returns:
            A one-element list containing the input-sweep summary. The
            ``parameters`` field identifies the sweep mode.
        """

        declaration = "STATIC" if self.variation_type == "NONE" else "MONTE_CARLO"
        
        run_dir = self.run_dir / "SingleRun"
        run_dir.mkdir(parents=True, exist_ok=True)
        pipeline = InputSweep(run_dir, self.config)
        pipeline.run(algorithm)
        result = pipeline.get_results()
        result["parameters"] = declaration
        return [result]

    def run_sweep(self, algorithm: Algorithm):
        """Run input sweeps for every generated model parameter combination.

        Args:
            algorithm: Algorithm evaluated for each parameter combination.

        Returns:
            A list of input-sweep summaries, one per parameter combination,
            including the applied parameters.
        """

        results = []

        param_sets = ModelParameterGenerator(self.config).get_sweep_combinations()

        log.info(f"Running parametric sweep with {len(param_sets)} parameter combinations...")

        for runno, params in enumerate(tqdm(param_sets, desc=f"Running param sweep")):

            # create a copy of the config for this run and update parameter values
            self.config["INSTANCE_MODEL_PARAMETER"] = params

            log.info(f"Running pipeline with parameters: {params}")

            # Run InputSweep with the current parameters

            # Create a directory for this run
            run_dir = self.run_dir / f"ParamSweep{runno}"
            run_dir.mkdir(parents=True, exist_ok=True)
            pipeline = InputSweep(run_dir, self.config)
            pipeline.run(algorithm)

            run_results = pipeline.get_results()
            run_results["parameters"] = params
            results.append(run_results)

        return results

    def get_results(self):
        """Aggregate sweep results, log them, and write the JSON report.

        Returns:
            A summary dictionary containing overall success, mismatch and
            exception counts, mean quality metrics, energy metrics, and
            simulation timing.

        Writes:
            ``results.json`` in ``run_dir`` with individual sweep summaries and
            the final aggregate summary.
        """
        for result in self.results:
            log.info(
                f"Parameters: {result['parameters']}, SimTime: {result['sim_time']}, Success: {result['success']}, Run Results: {result['result_counts']}, Total Quality: {result['total_quality_mean']:.4f}, Total Energy (pJ): {result['avg_energy_pJ']:.2f}"
            )

        self.results.append(
            {
                "summary": {
                    "success": all(r["success"] for r in self.results),
                    "model_variation_type": self.variation_type,
                    "fully_matching_runs": sum(r["result_counts"]["SUCCESS"] for r in self.results),
                    "intermediate_state_mismatch_runs": sum(
                        r["result_counts"]["INTERMEDIATE_STATE_MISMATCH"] for r in self.results
                    ),
                    "work_device_final_state_mismatch_runs": sum(
                        r["result_counts"]["END_STATE_MISMATCH_WORK"] for r in self.results
                    ),
                    "output_device_final_state_mismatch_runs": sum(
                        r["result_counts"]["END_STATE_MISMATCH_OUTPUT"] for r in self.results
                    ),
                    "exception_runs": sum(r["result_counts"]["EXCEPTION"] for r in self.results),
                    "sim_time": np.mean([r["sim_time"] for r in self.results]),
                    "total_quality_mean": np.mean([r["total_quality_mean"] for r in self.results]),
                    "total_quality_std": np.mean([r["total_quality_std"] for r in self.results]),
                    "end_state_quality_mean": np.mean([r["end_state_quality_mean"] for r in self.results]),
                    "end_state_quality_std": np.mean([r["end_state_quality_std"] for r in self.results]),
                    "output_quality_mean": np.mean([r["output_quality_mean"] for r in self.results]),
                    "output_quality_std": np.mean([r["output_quality_std"] for r in self.results]),
                    "average_energy_pJ": np.mean([r["avg_energy_pJ"] for r in self.results]),
                    "energy_std_pJ": np.mean([r["energy_std_pJ"] for r in self.results]),
                    "average_failed_outputs": np.mean([r["failed_outputs"] for r in self.results]),
                    "failed_outputs_std": np.std([r["failed_outputs"] for r in self.results]),
                }
            }
        )

        with open(self.run_dir / "results.json", "w") as f:
            json.dump(self.results, f, indent=4)

        return self.results[-1]["summary"]
