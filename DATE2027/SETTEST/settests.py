"""Generate and run SET parallelism tests for memristor crossbar operations."""

from Algorithm.Algorithm import Algorithm
from Algorithm.Parser.IlimAlgorithm import IlimAlgorithm
from Algorithm.MicroOperations.SET import SET
from Pipeline.Pipeline import Pipeline
import logging as log
import pandas as pd
import plotly.graph_objects as go
import pathlib
import json

from Config.config import OUTPUT_DIR, get_config

SIZE = 7

settest_algo_dir = pathlib.Path(__file__).parent / "algorithms"

def create_set_algorithms():
    """Generate ILIM algorithms for powers-of-two parallel SET counts.

    Existing ILIM files in the algorithm directory are removed. One algorithm
    is generated for each parallel SET width from 1 through ``2**SIZE``.

    Returns:
        None. Generated ILIM files are written under ``settest_algo_dir``.
    """
    
    # clean up existing algorithms
    for algo_file in settest_algo_dir.glob("*.ilim"):
        algo_file.unlink()

    num_mems = 2**SIZE
    parallel_sets = [2**i for i in range(SIZE+1)]

    # fixed parameters for all algorithms
    source = "ARCADE Testing Algorithm"
    shape = (1, num_mems)

    for parallel_set in parallel_sets:
        
        alg = Algorithm()
        name = f"SETTEST_{len(alg.instructions)}"
        description = f"Algorithm for {parallel_set} parallel sets on {num_mems} devices"
        
        
        # instructions for the algorithm
        instructions = []
        for i in range(num_mems // parallel_set):
            devices_to_set = list(range(i * parallel_set, (i + 1) * parallel_set))
            instr = SET(devices_to_set, [0])
            instructions.append(instr)
            
        alg.from_parameters(name, source, description, instructions, shape, None)
        
        # save the algorithm
        alg.to_ilim(settest_algo_dir / f"parallel_set_{parallel_set}_{num_mems}.ilim")


def run_settests():
    """Load and execute all generated SET test algorithms.

    Algorithms are sorted in descending instruction count, so configurations
    with fewer parallel SET devices run first.

    Returns:
        None. Pipeline outputs are written beneath the SETTEST output directory.
    """
    
    algos = []

    for algo_file in settest_algo_dir.glob("*.ilim"):
        algo = IlimAlgorithm(algo_file)
        algos.append(algo)

    # sort algorithms by number of instructions (i.e. the inverse of the number of parallel sets)

    algos.sort(key=lambda x: len(x.instructions), reverse=True)

    local_config_path = pathlib.Path(__file__).parent / "memsim_ecm_config.json"
    
    log.basicConfig(level=log.CRITICAL)
    config = get_config(local_config_path)
    
    for algo in algos:

        run_dir = OUTPUT_DIR / "SETTESTS" / f"SETTEST_{len(algo.instructions)}"
        run_dir.mkdir(parents=True, exist_ok=True)

        sweep = Pipeline(config, output_dir=run_dir)

        sweep.run(algo)

def plot_results():
    """Plot average quality and energy against SET parallelism.

    The function reads completed SET test summaries, writes a combined CSV,
    and displays a two-axis Plotly chart.

    Returns:
        None. A CSV and interactive chart are produced in the output directory.
    """
    
    result_dir = OUTPUT_DIR / "SETTESTS"
    
    qualities = []
    energies = []
    parallel_sets = []
    
    for run in result_dir.iterdir():
        if run.is_dir():
            results_file = run / "SingleRun" / "input_sweep_results.json"
            if results_file.exists():
                with open(results_file, "r") as f:
                    results = json.load(f)
                parallel_sets.append(2**SIZE / int(run.name.split("_")[-1]))
                qualities.append(results["summary"]["total_quality_mean"])
                energies.append(results["summary"]["avg_energy_pJ"])
    
    # create pandas dataframe for plotting use parallel sets as index
    df = pd.DataFrame({
        "parallel_sets": parallel_sets,
        "qualities": qualities,
        "energies": energies
    })
    df = df.set_index("parallel_sets")
    
    # sort by parallel sets
    df = df.sort_index()
    
    df.to_csv(OUTPUT_DIR / "SETTESTS" / "settest_results.csv")
    
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df.index, y=df["qualities"], mode='lines+markers', name='Average Quality'))
    fig.add_trace(go.Scatter(x=df.index, y=df["energies"], mode='lines+markers', name='Average Energy (pJ)', yaxis="y2"))
    fig.update_layout(
        title="SETTEST Results",
        xaxis_title="Parallel Sets",
        yaxis=dict(title="Average Quality", side="left"),
        yaxis2=dict(title="Average Energy (pJ)", side="right", overlaying="y")
    )
    fig.show()
    
def get_average_row_voltage():
    """Print average positive row voltages recorded by each SET test run.

    Values at or below 0.0001 volts are excluded from each row-voltage mean.

    Returns:
        None. A mean voltage summary is printed for every available run.
    """
    
    result_dir = OUTPUT_DIR / "SETTESTS"
    
    row_traces = {}
    
    for run in result_dir.iterdir():
        if run.is_dir():
            results_file = run / "SingleRun" / "InputSweep_0" /"row_traces.csv"
            if results_file.exists():
                with open(results_file, "r") as f:
                    row_df = pd.read_csv(f)
                row_traces[run.name] = row_df
                
    # get average row voltage for every run when row voltages is > 0 
    for run_name, row_df in row_traces.items():
        avg_row_voltage = row_df[row_df > 0.0001].mean()
        print(f"Average row voltage for {run_name}: {avg_row_voltage} V")