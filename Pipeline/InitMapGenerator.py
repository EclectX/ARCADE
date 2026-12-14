"""Generation of initial-state maps for input sweeps."""

import pathlib
import logging as log
import random
import numpy as np
from Algorithm.Algorithm import Algorithm


class InitMapGenerator:
    """Generate initial crossbar state maps for a simulation sweep.

    The generator supports all combinations of algorithm input positions,
    a random subset of combinations, or an explicitly configured list of maps.
    State-variation runs can additionally repeat selected maps in the output
    list.
    """

    def __init__(self, run_dir: pathlib.Path, config: dict, algorithm: Algorithm) -> None:
        """Initialize the initial-state generator.

        Args:
            run_dir: Directory where the sweep will write its results.
            config: Simulation and circuit configuration.
            algorithm: Algorithm whose initial state and crossbar shape define
                valid input maps.
        """
        self.run_dir: pathlib.Path = run_dir
        self.algorithm: Algorithm = algorithm

        ## Read Config for Input Sweep Parameters

        # Input Pattern Sweeps
        self.sweep_type = config["SIMULATION"]["INPUTS"]["RUN_TYPE"]
        n_sweeps = config["SIMULATION"]["INPUTS"]["MONTE_CARLO_RUNS"]

        # Configured input list for LIST sweep type
        self.input_list = config["SIMULATION"]["INPUTS"]["LIST_INPUTS"]

        # Init State Variance
        self.state_variance = config["SIMULATION"]["W_INIT_VARIATION"]
        self.state_variance_runs = config["SIMULATION"]["W_INIT_RUNS"] if self.state_variance else 1

        if self.sweep_type == "MONTE_CARLO":
            self.n_sweeps = n_sweeps
        elif self.sweep_type in ["ALL", "LIST"]:
            self.n_sweeps = None

    def get_list(self) -> list[np.ndarray]:
        """Generate initial-state maps according to the configured sweep type.

        A map may contain ``"h"`` or ``"l"`` symbols for varied initial states,
        or ``"1"`` and ``"0"`` for fixed binary states. LIST mode preserves the
        explicitly configured maps and validates them against the algorithm shape.

        Returns:
            Initial-state arrays in sweep order. Each array has the algorithm's
            crossbar shape.

        Raises:
            ValueError: If the algorithm is missing, LIST input maps are invalid,
                a map shape differs from the algorithm shape, or the sweep type
                is unsupported.
        """
        
        init_map_list = []

        if self.algorithm is None:
            raise ValueError("Algorithm must be set before generating init map.")

        ## Run a simulation for each initialisation provided by the algorithm
        if self.sweep_type == "LIST":
            # Use the provided list of input maps for the sweep
            # n_sweeps is ignored in this case, as the number of sweeps is determined by the length of the list
            if not isinstance(self.input_list, list):
                raise ValueError(
                    "For LIST input sweep type, INPUTS.LIST_INPUTS must be a list of 2d input maps. E.g. [[[0, 1], [1, 0]], [[1, 1], [0, 0]]]"
                )
            # compare shapes of input maps to algorithm shape
            for m in self.input_list:
                if np.array(m).shape != self.algorithm.shape:
                    raise ValueError(
                        f"All input maps must have the same shape as the algorithm. Algorithm shape: {self.algorithm.shape}, input map shape: {np.array(m).shape}"
                    )

            init_map_list = [np.array(m, dtype=str) for m in self.input_list]
            log.info(f"Input map is a list of {len(init_map_list)} maps. Running sweep for each map.")

        ## Generate combinations from algorithm inpit map. Either all or a random subset (MONTE_CARLO)
        elif self.sweep_type in ["MONTE_CARLO", "ALL"]:
            alg_init_map = self.algorithm.init_map
            log.info(f"Input map: {alg_init_map}")

            # input map has either 0, 1 or "x" for each cell in the crossbar, where "x" means the input can be either 0 or 1.
            # We want to run a test for each combination of inputs where "x" can be 0 or 1.

            # Get all combinations of inputs
            input_count = np.sum(alg_init_map == "x")
            n_combinations = 1 << int(input_count)

            # all
            if self.n_sweeps is None or self.n_sweeps > n_combinations:
                log.info(f"Running sweep for all {n_combinations} combinations.")
                selected_combinations = range(n_combinations)

            # If n_sweeps is set, we only want to run a random subset of the combinations
            else:
                log.info(f"Running sweep for a random subset of {self.n_sweeps} combinations.")
                try:
                    selected_combinations = random.sample(range(n_combinations), k=self.n_sweeps)
                except OverflowError:
                    # Fallback for extremely large integer ranges where len(range(...)) overflows.
                    selected = set()
                    while len(selected) < self.n_sweeps:
                        selected.add(random.randrange(n_combinations))
                    selected_combinations = list(selected)

            # Create a list of input maps for each combination
            for i in selected_combinations:
                current_input_map = [row.copy() for row in alg_init_map]

                # Fill in the "x" values based on the current combination
                bit_index = 0
                for row in range(len(current_input_map)):
                    for col in range(len(current_input_map[row])):
                        if current_input_map[row][col] == "x":
                            if self.state_variance:
                                current_input_map[row][col] = "h" if (i >> bit_index) & 1 else "l"
                            else:
                                current_input_map[row][col] = "1" if (i >> bit_index) & 1 else "0"
                            bit_index += 1
                init_map_list.append(np.array(current_input_map, dtype=str))

        else:
            raise ValueError(f"Invalid input sweep type: {self.sweep_type}. Must be 'MONTE_CARLO', 'ALL', or 'LIST'.")

        # Multiply init map by number of W_INIT_RUNS to run each combination multiple times to account for Init State Variance
        if self.state_variance_runs > 1:
            init_map_expanded = []
            for _ in range(self.state_variance_runs):
                init_map_expanded.extend(init_map_list)
            init_map_list = init_map_expanded
    
        return init_map_list
