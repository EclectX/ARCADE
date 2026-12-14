"""Comparison of emulated algorithm states against simulated memristor states."""

import json
import pathlib
from Algorithm.Algorithm import Algorithm

import numpy as np
import pandas as pd

import logging as log


class StateQualityReport:
    """Measure and classify differences between expected and simulated states.

    The report emulates micro-instructions to produce expected crossbar states,
    extracts simulated states at cycle boundaries, and calculates total, end,
    and output-quality differences. Failures are classified as intermediate,
    work-state end mismatches, or critical output mismatches.
    """

    def __init__(
        self,
        run_dir: pathlib.Path,
        config: dict,
        algorithm: Algorithm,
        time_index: list[float],
        state_traces: pd.DataFrame,
        initial_state: np.ndarray | None = None,
    ):
        """Initialize a state-quality comparison.

        Args:
            run_dir: Directory for comparison text, JSON, and NumPy artifacts.
            config: Simulation configuration containing the state threshold.
            algorithm: Algorithm used to generate expected states.
            time_index: Simulation time points for each cycle boundary.
            state_traces: DataFrame of memristor state traces indexed by time.
            initial_state: Optional initial-state map for the crossbar.
        """
        self.run_dir = run_dir
        self.config = config
        self.rows, self.cols = algorithm.shape
        self.algorithm = algorithm
        # Every cycle consists of rise, hold, fall and idel. The state is measured at the end of the idle phase after the operation has ended.
        # every 4th time point from time_index
        self.time_index = time_index[::4]
        self.state_traces = state_traces

        if initial_state is None:
            self.initial_state = np.zeros((self.rows, self.cols), dtype=float)
            self.init_str = self.initial_state.astype(str)
        else:
            self.initial_state = initial_state
            self.init_str = initial_state
            # Replace all 'h' with 1 and 'l' with 0 in the initial state
            self.initial_state = np.where(
                self.initial_state == "h", "1", self.initial_state
            )
            self.initial_state = np.where(
                self.initial_state == "l", "0", self.initial_state
            )
            self.initial_state = self.initial_state.astype(float)

        self.threshold = self.config["ANALYSIS"]["STATE_THRESHOLD"]

    def get_states_from_algorithm(self):
        """Emulate instructions and store the expected crossbar state per cycle."""
        # Initialize the state of the crossbar
        state = self.initial_state.copy()

        self.alg_states_over_time = np.zeros(
            (len(self.algorithm.instructions) + 1, self.rows, self.cols), dtype=float
        )
        # Store the initial state as the first entry in states_over_time
        self.alg_states_over_time[0] = state.copy()

        log.debug("Emulating algorithm to get expected states over time...")
        log.debug(f"Initial state:\n{state}\n{'-'*50}")

        for t, instr in enumerate(self.algorithm.instructions):

            if not instr.tr:
                for row in instr.rows:
                    log.debug(f"Instruction: {instr}, Row Nr. {row}")
                    inputs = state[row, instr.input_columns].tolist()
                    outputs = state[row, instr.output_columns].tolist()
                    log.debug(f"Before: Inputs: {inputs}, Outputs: {outputs}")
                    inputs, outputs = instr.logic(inputs, outputs)
                    log.debug(f"After: Inputs: {inputs}, Outputs: {outputs}")
                    state[row, instr.input_columns] = inputs
                    state[row, instr.output_columns] = outputs
                    log.debug(f"Updated Row {row}: {state[row]}")
                    log.debug("-" * 50)
            else:
                for col in instr.rows:
                    log.debug(f"Instruction: {instr}, Column Nr. {col}")
                    inputs = state[instr.input_columns, col].tolist()
                    outputs = state[instr.output_columns, col].tolist()
                    log.debug(f"Before: Inputs: {inputs}, Outputs: {outputs}")
                    inputs, outputs = instr.logic(inputs, outputs)
                    log.debug(f"After: Inputs: {inputs}, Outputs: {outputs}")
                    state[instr.input_columns, col] = inputs
                    state[instr.output_columns, col] = outputs
                    log.debug(f"Updated Column {col}: {state[:, col]}")
                    log.debug("-" * 50)

            self.alg_states_over_time[t + 1] = state.copy()

    def get_states_from_simulation(self):
        """Extract thresholded and continuous states from the trace DataFrame."""
        self.sim_states_over_time = np.zeros(
            (len(self.time_index), self.rows, self.cols), dtype=float
        )
        self.sim_values_over_time = np.zeros(
            (len(self.time_index), self.rows, self.cols), dtype=float
        )

        log.debug(
            f"Extracting states from simulation at time points: {self.time_index}"
        )
        log.debug(f"State trace names: {self.state_traces.columns}")

        # find indices in state_traces.index that correspond to each time in time_index
        for t, time in enumerate(self.time_index):
            # find the closest time in state_traces.index to the current time
            closest_time_index = np.argmin(np.abs(self.state_traces.index - time))
            state_at_time = (
                self.state_traces.iloc[closest_time_index]
                .to_numpy()
                .reshape((self.rows, self.cols))
            )
            # Determine if the state is 0, 1 or indeterminate (x) based on the threshold
            self.sim_states_over_time[t] = np.where(
                state_at_time >= self.threshold,
                1,
                # Using 0.5 to represent indeterminate states (x)
                np.where(state_at_time <= (1 - self.threshold), 0, 0.5),
            )
            # Store the actual values for difference analysis
            self.sim_values_over_time[t] = np.round(state_at_time, decimals=6)

    def print_comparison_for_index(self, idx):
        """Format and log a row-by-row comparison for one cycle.

        Args:
            idx: Cycle index in the sampled time index.

        Returns:
            A list of formatted comparison lines.
        """
        lines = []
        lines.append(
            f"Time {self.time_index[idx]:.9f}s (Cycle {idx}/{len(self.time_index)-1}):"
        )
        if idx > 0 and idx - 1 < len(self.algorithm.instructions):
            lines.append(str(self.algorithm.instructions[idx - 1]))
        state_tab = 2 * self.cols
        val_tab = 8 * self.cols
        lines.append(
            f"{'Row':<6} [✓] {'Should be':<{state_tab}} {'Is':<{state_tab}} {'Values':<{val_tab}} {'Difference':<{val_tab}}"
        )
        for row in range(self.rows):
            alg_state = self.alg_states_over_time[idx][row]
            sim_state = self.sim_states_over_time[idx][row]
            state_mismatch = not np.array_equal(alg_state, sim_state)
            sim_values = self.sim_values_over_time[idx][row]
            diff = np.abs(alg_state - sim_values)
            lines.append(
                f"{'Row' + str(row):<6} [{'X' if state_mismatch else '✓'}] {str(alg_state):<{state_tab}} {str(sim_state):<{state_tab}} {str(sim_values):<{val_tab}} {str(diff):<{val_tab}}"
            )
        avg_total_diff = np.mean(
            np.abs(self.alg_states_over_time[idx] - self.sim_values_over_time[idx])
        )
        lines.append(
            f"Average difference for this time step: {avg_total_diff*100:.4f} %"
        )
        lines.append("-" * 100)

        log.info("\n".join(lines))

        return lines

    def compare_algorithm_and_simulation(self):
        """Compare algorithm states with simulation states and write reports.

        Returns:
            A result dictionary containing the result classification, success
            flag, failed output count, and average total, end-state, and output
            differences.

        Raises:
            ValueError: If emulated and simulated state arrays have different shapes.

        Writes:
            ``state_comparison.txt``, ``state_report.json``,
            ``sim_values.npy``, and ``state_differences.npy`` in ``run_dir``.
        """
        self.get_states_from_algorithm()
        self.get_states_from_simulation()

        if self.alg_states_over_time.shape != self.sim_states_over_time.shape:
            log.error(
                f"ERROR: Algorithm states shape {self.alg_states_over_time.shape} does not match simulation states shape {self.sim_states_over_time.shape}"
            )
            raise ValueError(
                "Algorithm and simulation states have different shapes, cannot compare."
            )

        # Print comparison for each time step and save to a text file
        with open(self.run_dir / "state_comparison.txt", "w", encoding="utf-8") as f:
            for t in range(len(self.time_index)):
                lines = self.print_comparison_for_index(t)
                f.write("\n".join(lines) + "\n")

        total_avg_diff = np.mean(
            np.abs(self.alg_states_over_time - self.sim_values_over_time)
        )
        log.info(
            f"Total average difference across all time steps: {total_avg_diff*100:.4f} %"
        )

        end_state_diffs = np.abs(
            self.alg_states_over_time[-1] - self.sim_values_over_time[-1]
        )
        mean_end_state_diff = np.mean(end_state_diffs)
        log.info(f"Difference in end state:\n{mean_end_state_diff}")
        

        if self.algorithm.output_idx is not None and self.algorithm.output_idx.size > 0:
            output_diffs = end_state_diffs[
                # row indices of output devices
                np.array(self.algorithm.output_idx)[:, 0],
                # column indices of output devices
                np.array(self.algorithm.output_idx)[:, 1],
            ]

            mean_output_diff = np.mean(output_diffs)
        else:
            mean_output_diff = 0.0

        result = {}
        result["result"] = "SUCCESS"
        result["avg_total_diff"] = total_avg_diff
        result["end_state_diff"] = mean_end_state_diff
        result["output_diff"] = mean_output_diff

        # compare failed timesteps
        failed_indices = [
            t
            for t in range(len(self.time_index))
            if not np.array_equal(
                self.alg_states_over_time[t], self.sim_states_over_time[t]
            )
        ]
        result["failed_outputs"] = 0
        if failed_indices:
            log.warning(
                f"FAILURE: Algorithm and simulation states differ at Cycles: {failed_indices} corresponding to times: {[f'{self.time_index[t]:.9f}s' for t in failed_indices]}"
            )
            # check if failure is also in end state or only in intermediate states
            # if last index is in failed_indices, then we have a failure in the end state, otherwise only in intermediate states
            if (len(self.time_index) - 1) in failed_indices:
                result["result"] = "END_STATE_MISMATCH_WORK"
                # Check if the end state fails at an output device (i.e. if alg and sim differ at an index in algorithm.outputs)
                # failed device indices at end state
                failed_device_indices = np.argwhere(
                    self.alg_states_over_time[-1] != self.sim_states_over_time[-1]
                )
                log.warning("Failure in end state at devices:")
                log.warning(failed_device_indices)
                log.warning(type(failed_device_indices))
                # check if any of the failed device indices are in algorithm.output_idx
                output_device_indices = np.array(self.algorithm.output_idx)
                log.warning("Output device indices:")
                log.warning(output_device_indices)
                log.warning(type(output_device_indices))
                # check if any of the failed device indices are in output_device_indices
                # both are 2D arrays with shape (num_failed_devices, 2) and (num_output_devices, 2). The inner arrays are [row, col] indices
                failed_outputs = sum(
                    1
                    for failed_device in failed_device_indices
                    if any(
                        np.array_equal(failed_device, output_device)
                        for output_device in output_device_indices
                    )
                )
                result["failed_outputs"] = failed_outputs
                if failed_outputs > 0:
                    result["result"] = "END_STATE_MISMATCH_OUTPUT"
                    log.warning(
                        "Failure affects output devices, this is a critical failure."
                    )
                else:
                    log.warning("Failure does not affect output devices")
            else:
                result["result"] = "INTERMEDIATE_STATE_MISMATCH"

        else:
            log.info(
                "SUCCESS: Algorithm states match simulation states at all time steps."
            )

        # Print States to JSON for further analysis
        state_report = {}
        for t in range(len(self.time_index)):
            if t > 0 and t - 1 < len(self.algorithm.instructions):
                instr = self.algorithm.instructions[t - 1]
            else:
                instr = "Initial State"
            state_report[f"time_{t}"] = {
                "Operation": str(instr),
                "Should be": self.alg_states_over_time[t].tolist(),
                "Is": self.sim_states_over_time[t].tolist(),
                "Values": self.sim_values_over_time[t].tolist(),
                "Difference": np.abs(
                    self.alg_states_over_time[t] - self.sim_values_over_time[t]
                ).tolist(),
                "Average Difference": float(
                    np.mean(
                        np.abs(
                            self.alg_states_over_time[t] - self.sim_values_over_time[t]
                        )
                    )
                ),
            }
        
        # save sim state array to .npy file for further analysis
        np.save(self.run_dir / "sim_values.npy", self.sim_values_over_time)

        # save state difference array to .npy file for further analysis
        state_diffs = np.abs(self.alg_states_over_time - self.sim_values_over_time)
        np.save(self.run_dir / "state_differences.npy", state_diffs)

        avg_diff_per_step = [
            float(
                np.mean(
                    np.abs(self.alg_states_over_time[t] - self.sim_values_over_time[t])
                )
            )
            for t in range(len(self.time_index))
        ]
        state_report["avg_diff_per_step"] = avg_diff_per_step

        result["success"] = result["result"] in [
            "SUCCESS",
            "INTERMEDIATE_STATE_MISMATCH",
            "END_STATE_MISMATCH_WORK",
        ]

        with open(self.run_dir / "state_report.json", "w") as f:
            state_report["initial_state"] = self.init_str.tolist()
            state_report["result"] = result
            json.dump(state_report, f, indent=4)

        return result
