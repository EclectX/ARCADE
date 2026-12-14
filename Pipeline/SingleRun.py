"""End-to-end execution of one algorithm run with one initial-state map."""

from .Netlist import Netlist
from .Waveform import Waveform
from .Simulation import Simulation
from .TraceReader import TraceReader
from .EnergyEstimation import EnergyEstimation
from .StateQualityReport import StateQualityReport
from .Exceptions import SimFailedException
from Algorithm.Algorithm import Algorithm
import numpy as np
import pandas as pd
import logging as log
import pathlib
import json


class SingleRun:
    """Execute netlist, waveform, simulation, and analysis stages for one run.

    A single run uses one algorithm and one initial-state map. It writes
    configuration, ILIM, netlist, waveform, trace, quality, and energy artifacts
    under a dedicated run directory.
    """

    def __init__(
        self,
        name: str,
        run_dir: pathlib.Path,
        config: dict,
        algorithm: Algorithm,
        initial_state: np.ndarray | None = None,
    ):
        """Initialize a single simulation run.

        Args:
            name: Run-directory name.
            run_dir: Parent directory for this run.
            config: Circuit and simulation configuration.
            algorithm: Algorithm to execute.
            initial_state: Optional crossbar initial-state map. If omitted, all
                devices start at the zero state.

        Writes:
            ``run_config.json`` and ``algorithm.ilim`` in the new run directory.
        """
        self.name = name
        self.config = config
        self.algorithm = algorithm

        if initial_state is None:
            self.initial_state = np.zeros(self.algorithm.shape, dtype=int)
            # convert to string type for netlist generation
            self.initial_state = self.initial_state.astype(str)
        else:
            self.initial_state = initial_state

        # Create a directory for this pipeline run
        self.run_dir = run_dir / self.name
        self.run_dir.mkdir(parents=True, exist_ok=True)
        with open(self.run_dir / f"run_config.json", "w") as f:
            json.dump(self.config, f, indent=4)
        with open(self.run_dir / f"algorithm.ilim", "w") as f:
            f.write(self.algorithm.to_ilim())

        log.info(f"Pipeline '{self.name}' initialized with run directory: {self.run_dir}")
        log.info(
            f"Algorithm with {len(self.algorithm.instructions)} instructions and shape {self.algorithm.shape} initialized."
        )

        if log.getLogger().isEnabledFor(log.DEBUG):
            self.algorithm.summary()
            self.algorithm.instructions_summary()

    def netlist(self):
        """Generate the SPICE crossbar netlist for this run."""
        log.info("Generating test circuit netlist...")
        netlist = Netlist(
            self.run_dir,
            config=self.config,
            shape=self.algorithm.shape,
            initial_state=self.initial_state,
        )
        netlist.make_netlist_file()
        self.input_waveforms = netlist.get_waveform_filenames()
        return

    def waveform(self):
        """Generate PWL waveforms and determine the transient duration."""
        wf = Waveform(self.algorithm.shape, self.config, self.run_dir)
        wf.generate_waveforms(self.algorithm.instructions)
        wf.check_waveforms(self.input_waveforms)
        self.simtime = wf.get_sim_time()
        self.time_index = wf.get_time_index()
        log.info(f"Generated waveforms with simulation time: {self.simtime} seconds")
        return

    def simulate(self):
        """Run LTspice and record wall-clock simulation time.

        Raises:
            SimFailedException: If LTspice raises an execution error.
        """
        log.info("Running test simulation...")
        sim = Simulation(self.config, self.run_dir, sim_duration=self.simtime)
        try:
            sim.run_test_sim()
        except Exception as e:
            raise SimFailedException(f"Simulation failed: {e}")

        self.sim_real_time = sim.get_sim_time()

    def read_simulation_data(self):
        """Read raw LTspice traces and export combined waveform data."""
        sim = TraceReader(self.algorithm.shape, self.config, self.run_dir)

        sim.process_simulation_data()

        self.processing_time = sim.get_processing_time()

        self.state_traces = sim.get_state_traces()
        self.energy_traces = sim.get_energy_traces()

        # export traces for external analysis
        export_df = sim.get_export_traces()
        export_df.to_csv(self.run_dir / "waveforms.csv", index=True)
        sim.close_files()
        return

    def energy_estimation(self):
        """Estimate device and supply energy from the simulation traces.

        Raises:
            SimFailedException: If state or energy traces are unavailable.
        """
        if self.state_traces.empty or self.energy_traces.empty:
            log.error("State traces or energy traces are empty. Simulation might have failed.")
            self.total_energy = None
            raise SimFailedException("Cannot perform energy estimation without valid simulation traces.")
        energy_estimator = EnergyEstimation(self.config, self.run_dir, self.algorithm, self.time_index)
        energies = energy_estimator.calc_energy_consumption(self.energy_traces)
        self.total_energy = energies.get("total", None)
        return

    def report(self):
        """Compare emulated and simulated state evolution."""
        rep = StateQualityReport(
            self.run_dir,
            self.config,
            self.algorithm,
            self.time_index,
            self.state_traces,
            initial_state=self.initial_state,
        )
        self.report_result = rep.compare_algorithm_and_simulation()
        return

    def get_time_index(self):
        """Return the simulation instruction time index.

        Returns:
            A list of simulation times in seconds.
        """
        return self.time_index

    def reset_pipeline(self):
        """Reset result and timing fields before a new pipeline execution."""
        self.report_result = {}
        self.total_energy = 0
        self.state_traces = pd.DataFrame()
        self.time_index = []
        self.sim_real_time = 0
        self.processing_time = 0

    def run_pipeline(self):
        """Run all stages and capture simulation failures as result records.

        Raises:
            ValueError: If configuration or algorithm data is missing.

        Returns:
            None. Use `get_results` to retrieve the run summary.
        """
        if not self.config or not self.algorithm:
            raise ValueError("Config and algorithm must be set before running the pipeline.")
        self.reset_pipeline()
        try:
            self.netlist()
            self.waveform()
            self.simulate()
            self.read_simulation_data()
            self.energy_estimation()
            self.report()
        except SimFailedException as e:
            log.error(f"Pipeline run failed: {e}")
            self.report_result = {
                "success": False,
                "result": "EXCEPTION",
                "failed_outputs": 0,
                "avg_total_diff": 0,
                "end_state_diff": 0,
                "output_diff": 0,
            }

    def get_results(self):
        """Build the compact result dictionary for this single run.

        Returns:
            Success status, classification, output counts and quality metrics,
            picojoule energy, and real and processing times.
        """
        return {
            "success": self.report_result["success"],
            "result": self.report_result["result"],
            "failed_outputs": self.report_result.get("failed_outputs", 0),
            "avg_total_quality": 1 - self.report_result["avg_total_diff"],
            "end_state_quality": 1 - self.report_result["end_state_diff"],
            "output_quality": 1 - self.report_result["output_diff"],
            "energy_pJ": self.total_energy,
            "sim_time": self.time_index[-1],
            "sim_real_time": self.sim_real_time,
            "processing_time": self.processing_time,
        }
