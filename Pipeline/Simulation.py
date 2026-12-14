"""LTspice simulation execution for generated crossbar netlists."""

from spicelib import SimRunner
from spicelib import SpiceEditor

import logging as log

from spicelib.simulators.ltspice_simulator import LTspice

import time


class Simulation:
    """Run and time an LTspice transient simulation.

    The netlist in the run directory is edited to append transient timing,
    relative-tolerance, and plot-compression settings before execution.
    """

    def __init__(self, config, run_dir, sim_duration):
        """Initialize an LTspice simulation.

        Args:
            config: Circuit and simulation configuration containing SPICE
                timeout and relative-tolerance settings.
            run_dir: Directory containing ``netlist.net`` and receiving
                LTspice output.
            sim_duration: Transient simulation duration in seconds.
        """
        self.config = config
        self.run_dir = run_dir
        self.sim_duration = sim_duration

    def run_test_sim(self):
        """Execute the configured LTspice transient simulation.

        Raises:
            Exception: Propagates exceptions from netlist loading or the
                simulation runner. Callers normally convert these to
                `SimFailedException`.

        Returns:
            None. Wall-clock execution time is stored in ``sim_real_time``.
        """

        self.start_time = time.time()
        verbose = True if log.getLogger().getEffectiveLevel() <= log.INFO else False

        timeout = self.config["SIMULATION"]["SPICE"]["TIMEOUT"]
        runner = SimRunner(
            simulator=LTspice,
            output_folder=self.run_dir,
            verbose=verbose
        )
        # runner = SimRunner(simulator=NGspiceSimulator, output_folder='./temp')
        netlist = SpiceEditor(self.run_dir / "netlist.net")  # load netlist

        reltol = self.config["SIMULATION"]["SPICE"]["RELTOL"]

        # Add transient analysis command
        # .tran <total_time>
        netlist.add_instructions(f".tran {self.sim_duration}s")
        netlist.add_instructions(f".option reltol={reltol}")
        # Disable LTspice compression to speed up reading of raw files
        netlist.add_instructions(".options plotwinsize=0")

        # .options reltol=0.001 ptrantau=0 gmin=1e-12 method=gear gshunt=1e-12 cshunt=1f
        # .tran 0 37.44m 0 1u uic

        log.info(f"Running Simulation for {self.sim_duration}s with relative tolerance {reltol}")

        runner.run(netlist, exe_log=True, timeout=timeout)  # run, and log console output to file

        runner.wait_completion()  # wait for simulation to complete

        sim_end_time = time.time()
        self.sim_real_time = sim_end_time - self.start_time
        log.info(f"Simulation completed in {self.sim_real_time:.2f} seconds.")
        

    def get_sim_time(self):
        """Return the measured wall-clock simulation duration.

        Returns:
            Wall-clock execution time in seconds.

        Raises:
            AttributeError: If `run_test_sim` has not completed successfully.
        """
        return self.sim_real_time
