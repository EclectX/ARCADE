"""Run ISCAS85 model-parameter variance sweeps and summarize the results."""

import logging as log
from Pipeline.Pipeline import Pipeline
from Algorithm.Algorithm import Algorithm
import pathlib
from Config.config import get_config, OUTPUT_DIR
import json
import numpy as np

from ..algorithms.iscas85_algorithms import simpler_c17, simpler_c432


local_config_path = pathlib.Path(__file__).parent / "memsim_ecm_config.json"

RUNS_PER_VARIATION = 50

sigma = {
    "R_off": 193.315, # 10% variation
    "R_on": 17.4,     # 10% variation
    "v_off": 0.0156,  # 1% variation
    "v_on": 0.0039    # 1% variation
}

sigma_factors = [0.2, 0.4, 0.6, 0.8, 1.0, 1.2, 1.4, 1.6, 1.8, 2.0]

def get_model_config_for_run(model_parameter: dict, sigma_factor: float):
    """Apply a scaled standard deviation to model parameters.

    Args:
        model_parameter: Model parameter dictionary to update.
        sigma_factor: Multiplier applied to predefined parameter variation levels.

    Returns:
        The updated model parameter dictionary. Parameters outside ``sigma``
        receive zero standard deviation.
    """

    for param, stats in model_parameter.items():
        if param in sigma:
            stats["std"] = sigma[param] * sigma_factor
        else:
            stats["std"] = 0  # No variation for parameters not in the sigma dictionary
    
    return model_parameter

def run_experiment(algorithm: Algorithm, run_name: str):
    """Run repeated model-variance sweeps for one ISCAS85 algorithm.

    Args:
        algorithm: Algorithm instance to evaluate.
        run_name: Output-directory name for this variance experiment.

    Returns:
        None. Raw results and aggregate quality/energy summaries are written
        to JSON files in the experiment output directory.
    """
    
    log.basicConfig(level=log.CRITICAL)
    config = get_config(local_config_path)
    
    model_parameter = config["SIMULATION"]["MODEL_PARAMETER"]
    
    results = {}
    summary = {}
    
    for sigma_factor in sigma_factors:
        results[f"{sigma_factor}_sigma"] = {}
        for run in range(RUNS_PER_VARIATION):
            
            config["SIMULATION"]["MODEL_PARAMETER"] = get_model_config_for_run(model_parameter, sigma_factor)
            
            run_dir = OUTPUT_DIR / run_name / f"{sigma_factor}_sigma" / f"run_{run}"
            run_dir.mkdir(parents=True, exist_ok=True)

            sweep = Pipeline(config, output_dir=run_dir)

            sweep.run(algorithm)
            results[f"{sigma_factor}_sigma"][str(run)] = sweep.get_results()
            
        # Get Min, Max, Mean, Std for each metric across runs
        summary[f"{sigma_factor}_sigma"] = {
            "min_quality": np.min([results[f"{sigma_factor}_sigma"][str(run)]["total_quality_mean"] for run in range(RUNS_PER_VARIATION)]),
            "max_quality": np.max([results[f"{sigma_factor}_sigma"][str(run)]["total_quality_mean"] for run in range(RUNS_PER_VARIATION)]),
            "mean_quality": np.mean([results[f"{sigma_factor}_sigma"][str(run)]["total_quality_mean"] for run in range(RUNS_PER_VARIATION)]),
            "std_quality": np.std([results[f"{sigma_factor}_sigma"][str(run)]["total_quality_mean"] for run in range(RUNS_PER_VARIATION)]),
            "min_energy": np.min([results[f"{sigma_factor}_sigma"][str(run)]["average_energy_pJ"] for run in range(RUNS_PER_VARIATION)]),
            "max_energy": np.max([results[f"{sigma_factor}_sigma"][str(run)]["average_energy_pJ"] for run in range(RUNS_PER_VARIATION)]),
            "mean_energy": np.mean([results[f"{sigma_factor}_sigma"][str(run)]["average_energy_pJ"] for run in range(RUNS_PER_VARIATION)]),
            "std_energy": np.std([results[f"{sigma_factor}_sigma"][str(run)]["average_energy_pJ"] for run in range(RUNS_PER_VARIATION)]),
        }
        
        with open(OUTPUT_DIR / run_name  / f"{sigma_factor}_sigma" / "results.json", "w") as f:
            json.dump(results[f"{sigma_factor}_sigma"], f, indent=4)
        with open(OUTPUT_DIR / run_name  / f"{sigma_factor}_sigma" / "summary.json", "w") as f:
            json.dump(summary[f"{sigma_factor}_sigma"], f, indent=4)
        

    with open(OUTPUT_DIR / run_name / "variance_sweep_results.json", "w") as f:
        json.dump(results, f, indent=4)
        
    with open(OUTPUT_DIR / run_name / "variance_sweep_summary.json", "w") as f:
        json.dump(summary, f, indent=4)

def run_c17_variance():
    """Run model-variance sweeps for the C17 algorithm."""
    run_experiment(simpler_c17, "C17Variance")

def run_c432_variance():
    """Run model-variance sweeps for the C432 algorithm."""
    run_experiment(simpler_c432, "C432Variance")