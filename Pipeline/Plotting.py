import pandas as pd
import numpy as np
import json
import pathlib

from Algorithm.Algorithm import Algorithm

import utils.metric as metric

import matplotlib.pyplot as plt
from matplotlib.axes import Axes

import logging as log


class Plotter:
    """
    Plotter class: enables visualizations of energy, quality, validity of simulations.
    Requires previously saved simulation results.
    ======================================

    Energy: The energy of each (device-step) point is obtained by integrating over the step time.

    Quality: The quality of each (device-step) point via the state "S" => {Q = 1 - |S_meas - S_logic|}.

    Validity: The validity of each (device-step) point is found via {Q < 1 - thr}, "thr" is user definable via "state_threshold"

    ======================================

    Plotting functions to use:

    # Heatmap plotting functions #
    - plot_energy
    - plot_quality

    # Waveform plotting functions #
    - plot_waveform
    - plot_failing_waveforms
    """

    def __init__(
        self,
        config: dict,
        sim_path: pathlib.Path,
        algorithm: Algorithm
    ):

        self.sim_path = sim_path
        self.algorithm = algorithm
        
        # Check if Simulation exists
        if not self.sim_path.exists() or not self.sim_path.is_dir():
            raise FileNotFoundError(f"Simulation not found under: [{self.sim_path}]")

        self.num_param_sweeps = sum(
            1 for file in sim_path.iterdir() if file.name.startswith("ParamSweep")
        )

        first_sweep_path = self.sim_path / (f"ParamSweep0" if self.num_param_sweeps > 0 else "SingleRun")

        self.num_input_combs = sum(
            1 for file in first_sweep_path.iterdir() if file.name.startswith("InputSweep")
        )

        first_energy_file = (
            self.sim_path
            / ("ParamSweep0" if self.num_param_sweeps > 0 else "SingleRun")
            / "InputSweep_0"
            / "energy_consumption.json"
        )

        if not first_energy_file.exists():
            raise FileNotFoundError(
                f"No energy_consumption.json found in {self.sim_path}. Cannot infer simulation parameters."
            )
        self.devices = list(
            json.load(open(first_energy_file))["time_0"]["device_energy"].keys()
        )

        # Extract trace names and labels from the algorithm

        # Algorithm inputs is a dict like {'A': (0, 0), 'B': (0, 1), 'Cin': (0, 2)}
        # A, B and Cin are the names of the inputs, and (0, 0), (0, 1), (0, 2) are the corresponding device coordinates
        # Device coordinates map to the trace names "m_row_col" in the waveform csv files, e.g., "m_0_0", "m_0_1", "m_0_2"
        input_names = [f"m_{coord[0]}_{coord[1]}" for coord in self.algorithm.inputs.values()]
        # Input labels are the names of the inputs, e.g., "A", "B", "Cin"
        input_labels = list(self.algorithm.inputs.keys())

        output_names = [f"m_{coord[0]}_{coord[1]}" for coord in self.algorithm.outputs.values()]
        output_labels = list(self.algorithm.outputs.keys())

        # All other devices are work devices, which can be inferred from the device list and the input/output names
        work_names = [dev for dev in self.devices if dev not in input_names and dev not in output_names and dev.startswith("m_")]
        # work devices are labeled as "w0", "w1", "w2", etc.
        work_labels = [f"w{i}" for i in range(len(work_names))]

        self.trace_names = [input_names] + [output_names] + [work_names]
        # remove empty lists from trace_names
        self.trace_names = [tracegroup for tracegroup in self.trace_names if tracegroup]
        self.trace_labels = input_labels + output_labels + work_labels
        self.trace_labels *= self.num_input_combs


        # Plot waveform interface requires a list of tuples of (input_combination, trace_name)
        self.waveform_data = [
            [(comb, trace) for trace in trace_group]  for comb in range(self.num_input_combs) for trace_group in self.trace_names
        ]


        # -------------------- Set Plotting Parameters -------------------
        self.cfg = config["PLOTTING"]

        self.fig_type = self.cfg["fig_type"]

        # add . if not present
        if not self.fig_type.startswith("."):
            self.fig_type = "." + self.fig_type

        self.t_cycle = config["CIRCUIT"]["TIMINGS"]["T_CYCLE"]
        self.state_threshold = config["ANALYSIS"]["STATE_THRESHOLD"]

    def run(self) -> None:
        """
        Run the plotting pipeline for the given simulation path and configuration.
        Saves all plots to the output folder.
        """

        rundirs = []

        if self.num_param_sweeps > 0:
            for sweep_num in range(self.num_param_sweeps):
                rundirs.append(self.sim_path / f"ParamSweep{sweep_num}")
        else:
            rundirs.append(self.sim_path / "SingleRun")

        for rundir in rundirs:

            self.plot_waveforms(
                names=self.waveform_data,
                labels=self.trace_labels,
                rundir=rundir,
            )

            self.plot_failing_waveforms(rundir=rundir)
            for plot_type in ["sum_devices", "sum_steps", "mean_comb"]:
                self.plot_energy(plot_type=plot_type, rundir=rundir)
            for plot_type in ["mean_devices", "mean_steps", "mean_comb"]:
                self.plot_quality(plot_type=plot_type, rundir=rundir)


    ###############################################################################################
    ###                                  Helper Functions                                       ###
    ###############################################################################################

    @staticmethod
    def read_energy(filename: pathlib.Path) -> np.ndarray:
        """
        Reads energy of a single file and returns a numpy tensor of shape (#devices, #steps)
        :param filename: Input file path
        :return: Energy tensor of shape (#devices, #steps)
        """
        with open(filename) as f:
            data = json.load(f)

        # Filter out the top-level "total" key, keeping only time steps
        steps = [key for key in data if key.startswith("time_")]
        # Sort steps numerically (time_0, time_1, ...)
        steps.sort(key=lambda s: int(s.split("_")[1]))

        devices = list(data[steps[0]]["device_energy"].keys())

        # Build array of shape (#devices, #steps)
        e_array = np.array(
            [
                [data[step]["device_energy"][device] for step in steps[1:]]
                for device in devices
            ]
        )

        return e_array

    @staticmethod
    def read_quality(filename: pathlib.Path) -> np.ndarray:
        """
        Reads quality of a single file and returns a numpy tensor of shape (#mems, #steps)
        :param filename: Input file path
        :return: Quality tensor of shape (#steps, #mems)
        """
        with open(filename) as f:
            data = json.load(f)

        # Filter out the top-level "total" key, keeping only time steps
        steps = [key for key in data if key.startswith("time_")]
        # Sort steps numerically (time_0, time_1, ...)
        steps.sort(key=lambda s: int(s.split("_")[1]))

        # Build array of shape (#devices, #steps)
        diff_array = np.array([data[step]["Difference"] for step in steps[1:]])
        diff_array_s = (1 - diff_array).squeeze()

        return diff_array_s.T

    @staticmethod
    def read_waveform(path: pathlib.Path) -> pd.DataFrame:
        """
        Reads waveform of a single csv file => pandas dataframe with (timesteps, memristor_states, V(m))
        :param path: Input file path
        :return: Waveform tensor of shape (2 x #memristors + 1)
        """
        df = pd.read_csv(path)
        df = df.rename(columns={df.columns[0]: "time"})
        return df

    def get_energy_tensor(self, rundir: pathlib.Path) -> np.ndarray:
        """
        Gets energy tensor of shape (#combs, #devices, #steps) from all input combinations
        :param rundir: Directory containing the simulation results
        :return: Energy numpy array of shape (#combs, #devices, #steps)
        """

        files = sorted(rundir.iterdir())
        num_combs = sum(1 for file in files if file.name.startswith("InputSweep"))

        e_combs_device = []
        for comb in range(num_combs):
            e_array = self.read_energy(
                rundir / f"InputSweep_{comb}" / "energy_consumption.json"
            )
            e_combs_device.append(e_array)

        return np.array(e_combs_device)

    def get_quality_tensor(self, rundir: pathlib.Path) -> np.ndarray:
        """
        Gets quality tensor of shape (#combs, #devices, #steps) from all input combinations
        :param rundir: Directory containing the simulation results
        :return: Quality numpy array of shape (#combs, #devices, #steps)
        """

        files = sorted(rundir.iterdir())
        num_combs = sum(1 for file in files if file.name.startswith("InputSweep"))

        q_combs_mem = []
        for comb in range(num_combs):
            q_array = self.read_quality(
                rundir / f"InputSweep_{comb}" / "state_report.json"
            )
            q_combs_mem.append(q_array)

        # Shape = (#comb, #col_ca, #row_ca, #steps)
        qual_tensor = np.array(q_combs_mem)

        if len(qual_tensor.shape) == 4:
            n_comb, n_col, n_row, n_steps = qual_tensor.shape
            reshaped = np.empty((n_comb, n_col * n_row, n_steps))

            for col in range(n_col):
                for row in range(n_row):
                    flat_idx = row * n_col + col  # col * n_row + row
                    reshaped[:, flat_idx, :] = qual_tensor[:, col, row, :]

            # Shape = (#comb, #col_ca, #row_ca, #steps)
            return reshaped

        # Return normal tensor if only 1 row was mapped
        return qual_tensor

    def get_waveform_tensor(self, rundir: pathlib.Path) -> list[pd.DataFrame]:
        """
        Gets waveform tensor of shape (#combs, 2 x #memristors + 1) from all input combinations
        :param rundir: Directory containing the simulation results
        :return: List of DataFrames with length=#combinations
        """

        files = sorted(rundir.iterdir())
        num_combs = sum(1 for file in files if file.name.startswith("InputSweep"))

        w_combs_mem = []
        for comb in range(num_combs):
            w_array = self.read_waveform(
                rundir / f"InputSweep_{comb}" / "waveforms.csv"
            )
            w_combs_mem.append(w_array)

        return w_combs_mem

    def filter_devices(self, tensor: np.ndarray) -> tuple[np.ndarray, list[str]]:
        """
        Filter out all devices that are not required.
        1) Filter out switches (set via "ignore_switches")
        2) Filter out resistors (set via "ignore_resistors")

        :param tensor: input tensor of shape (#combs, #devices, #steps)
        :return: Filtered tensor[:, FILTERED, :] & Updated list of valid device names
        """

        # Filter out switches from devices
        if self.cfg["ignore_switches"]:
            val_idx = [i for i, d in enumerate(self.devices) if "sw" not in d]
            tensor = tensor[:, val_idx, :]
            val_devices = [d for d in self.devices if "sw" not in d]
        else:
            val_devices = self.devices[:-1]

        # Filter out resistors from devices
        if self.cfg["ignore_resistors"]:
            val_idx = [i for i, d in enumerate(val_devices) if "res_" not in d]
            tensor = tensor[:, val_idx, :]
            val_devices = [d for d in val_devices if "res_" not in d]
        return tensor, val_devices

    def get_failures(self, rundir: pathlib.Path) -> np.ndarray:
        """
        Filters out all failures from the quality tensor for all memristors.

        :param rundir: Directory containing the simulation results
        :return: numpy array of failures of form (comb, memristor) x #failures
        """

        # Shape = (#comb, #col_ca, #row_ca, #steps)
        quality = self.get_quality_tensor(rundir)
        failures = np.where(quality < self.state_threshold)
        # [comb, device, step]
        failures = np.array(failures)
        return failures.T

    def build_failure_map(
        self, rundir: pathlib.Path
    ) -> dict[tuple[int, int], np.ndarray]:
        """
        Build a map of failure tensors of all memristors for easier lookup

        :param rundir: Directory containing the simulation results
        :return: map of failure tensors of form (comb, memristor) x #failures
        """

        # Shape = (#comb, #col_ca * #row_ca, #steps)
        failures = self.get_failures(rundir)

        failure_map = {}

        for comb, dev, step in failures:
            if (comb, dev) not in failure_map:
                failure_map[(comb, dev)] = []
            failure_map[(comb, dev)].append(step)

        return failure_map

    ###############################################################################################
    ###                                 Plotting Functions                                      ###
    ###############################################################################################

    def plot_energy(
        self,
        rundir: pathlib.Path,
        plot_type: str = "sum_devices",
        idx: int | None = None,
    ) -> None:
        """
        Plot the energy in different variants from tensor:
         (#combs, #devices, #steps)

        1) "sum_devices": Show comb vs steps (energy sum over devices)
        2) "sum_steps":   Show comb vs devices (energy sum over steps)
        3) "mean_comb":   Show devices vs step (mean energy over combs)
        4) "single_device": Show comb vs step (single device)
        5) "single_comb": Show devices vs step (single comb)
        6) "single_step": Show comb vs devices (single step)

        :param rundir: Directory containing the simulation results
        :param plot_type: Types of plots to show from 1)-6)
        Not required for SingleRun experiments.
        :param idx: Index of selected [4) device, 5) combination, 6) step]
        :return: Matplotlib figure with energy plot
        """

        fontsize = self.cfg["fontsize"]
        fontfamily = self.cfg["fontfamily"]
        colormap = self.cfg["colormap"]
        set_title = self.cfg["set_title"]
        transparent_bg = self.cfg["transparent_bg"]

        log.info(
            f"Plotting energy with plot_type: {plot_type}, idx: {idx} (default = 0)"
        )

        idx = idx if idx is not None else 0

        # get energy tensor (#combs, #steps, #devices)
        e_combs = self.get_energy_tensor(rundir)
        valid_devices = self.devices

        if plot_type == "sum_devices":
            e_comb = e_combs[:, -1, :]
            xlabel, ylabel = "Step", "Comb."
            title = "Total Energy over all Devices"

        elif plot_type == "sum_steps":
            e_combs, valid_devices = self.filter_devices(e_combs)
            e_comb = np.sum(e_combs[:, :-1, :], axis=2)
            xlabel, ylabel = "Device #", "Comb."
            title = "Total Energy over all Steps"

        elif plot_type == "mean_comb":
            e_combs, valid_devices = self.filter_devices(e_combs)
            e_comb = np.mean(e_combs[:, :-1, :], axis=0)
            xlabel, ylabel = "Step", "Device #"
            title = "Mean Energy over Combinations"

        elif plot_type == "single_device":
            e_comb = e_combs[:, idx, :]
            xlabel, ylabel = "Step", "Comb."
            title = f"Energy of Device: {self.devices[idx]}"

        elif plot_type == "single_comb":
            e_combs, valid_devices = self.filter_devices(e_combs)
            e_comb = e_combs[idx, :-1, :]
            xlabel, ylabel = "Step", "Device #"
            n_bits = (e_comb.shape[0] - 1).bit_length()
            title = f"Energy of Combination: {idx:0{n_bits}b}"

        elif plot_type == "single_step":
            e_combs, valid_devices = self.filter_devices(e_combs)
            e_comb = e_combs[:, :-1, idx]
            xlabel, ylabel = "Device #", "Comb."
            title = f"Energy at Step: {idx + 1}"

        else:
            raise ValueError(f"plot_type {plot_type} not recognized")

        # Properly scale the energy
        # Original values are in pJ
        e_scaled, unit = metric.scale_array(e_comb * 1e-12)

        max_shape = max(e_comb.shape)

        # Create figure and axis
        fig, ax = plt.subplots(figsize=(0.5 * max_shape, 0.5 * max_shape))
        # Show heatmap
        im = ax.imshow(
            e_scaled,
            aspect="auto",
            cmap=colormap,
            interpolation="nearest",
            origin="upper",
            vmin=np.nanmin(e_scaled),
            vmax=np.nanmax(e_scaled),
        )

        # Parameters
        cbar = fig.colorbar(im, ax=ax)
        cbar.set_label(f"Energy [{unit}J]", fontsize=fontsize, fontfamily=fontfamily)
        cbar.ax.tick_params(labelsize=fontsize, labelfontfamily=fontfamily)

        ax.set_xlabel(xlabel, fontsize=fontsize, fontfamily=fontfamily)
        ax.set_ylabel(ylabel, fontsize=fontsize, fontfamily=fontfamily)

        # Scale x and y ticks
        ax.set_yticks(np.arange(e_comb.shape[0]))
        if ylabel == "Comb.":
            n_bits = (e_comb.shape[0] - 1).bit_length()
            ax.set_yticklabels(
                [f"{i:0{n_bits}b}" for i in range(e_comb.shape[0])],
                fontsize=fontsize,
                fontfamily=fontfamily,
            )
        elif ylabel == "Device #":
            ax.set_yticklabels(
                valid_devices[:-1], fontsize=fontsize, fontfamily=fontfamily
            )

        ax.set_xticks(np.arange(e_comb.shape[1]))
        if xlabel == "Device #":
            ax.set_xticklabels(
                valid_devices[:-1],
                fontsize=fontsize,
                fontfamily=fontfamily,
                rotation=90,
            )
        else:
            ax.set_xticklabels(
                np.arange(e_comb.shape[1]) + 1,
                fontsize=fontsize,
                fontfamily=fontfamily,
            )

        if set_title:
            plt.title(
                title,
                fontfamily=fontfamily,
                fontsize=fontsize,
                fontweight="bold",
            )
        plt.tight_layout()
        plt.savefig(
            (rundir / f"energy_{plot_type}").with_suffix(self.fig_type),
            dpi=300,
            transparent=transparent_bg,
        )

    def plot_quality(
        self,
        rundir: pathlib.Path,
        plot_type: str = "mean_devices",
        idx: int | None = None,
    ) -> None:
        """
        Plot the quality in different variants from tensor:
         (#combs, #devices, #steps)

        1) "mean_devices": Show comb vs steps (quality mean over devices)
        2) "mean_steps":   Show comb vs devices (quality mean over steps)
        3) "mean_comb":   Show devices vs step (quality mean over combs)
        4) "single_device": Show comb vs step (single device)
        5) "single_comb": Show devices vs step (single comb)
        6) "single_step": Show comb vs devices (single step)

        :param plot_type: Types of plots to show from 1)-6)
        :param rundir: Directory containing the simulation results
        :param idx: Index of selected [4) device, 5) combination, 6) step]
        :return: Matplotlib figure with energy plot
        """

        log.info(f"Plotting quality with plot_type: {plot_type}, idx: {idx}")

        fontsize = self.cfg["fontsize"]
        fontfamily = self.cfg["fontfamily"]
        label_fontsize = self.cfg["label_fontsize"]
        colormap = self.cfg["colormap"]
        set_title = self.cfg["set_title"]
        transparent_bg = self.cfg["transparent_bg"]

        if plot_type in ["single_device", "single_comb", "single_step"] and idx is None:
            log.info("No index given, 0 selected by default")
            idx = 0
        else:
            idx = idx if idx is not None else 0

        def filter_devices_memristor(tensor):
            val_devices = [d for d in self.devices if d.startswith("m_")]
            return tensor, val_devices

        # get energy tensor (#combs, #steps, #devices)
        e_combs = self.get_quality_tensor(rundir)

        e_combs, valid_devices = filter_devices_memristor(e_combs)

        if plot_type == "mean_devices":
            e_comb = np.mean(e_combs, axis=1)
            xlabel, ylabel = "Step", "Comb."
            title = "Mean Quality over all memristors"
        elif plot_type == "mean_comb":
            e_comb = np.mean(e_combs, axis=0)
            xlabel, ylabel = "Step", "Device #"
            title = "Mean Quality over all Combinations"
        elif plot_type == "mean_steps":
            e_comb = np.mean(e_combs, axis=2)
            xlabel, ylabel = "Device #", "Comb."
            title = "Mean Quality over all Steps"
        elif plot_type == "single_device":
            e_comb = e_combs[:, idx, :]
            xlabel, ylabel = "Step", "Comb."
            title = f"Quality of Memristor: {valid_devices[idx]}"
        elif plot_type == "single_comb":
            e_comb = e_combs[idx, :, :]
            xlabel, ylabel = "Step", "Device #"
            n_bits = (e_comb.shape[0] - 1).bit_length()
            title = f"Quality of Combination: {idx:0{n_bits}b}"
        elif plot_type == "single_step":
            e_comb = e_combs[:, :, idx]
            xlabel, ylabel = "Device #", "Comb."
            title = f"Quality at Step: {idx+1}"
        else:
            raise ValueError(f"plot_type {plot_type} not recognized")

        max_shape = max(e_comb.shape)

        # Create figure and axis
        fig, ax = plt.subplots(figsize=(0.6 * max_shape, 0.6 * max_shape))
        # Show heatmap
        im = ax.imshow(
            e_comb,
            aspect="auto",
            cmap=colormap,
            interpolation="nearest",
            origin="upper",
            vmin=0,
            vmax=1,
        )

        # Parameters
        cbar = fig.colorbar(im, ax=ax)
        cbar.set_label(f"State Quality", fontsize=label_fontsize, fontfamily=fontfamily)
        cbar.ax.tick_params(labelsize=fontsize, labelfontfamily=fontfamily)

        ax.set_xlabel(xlabel, fontsize=label_fontsize, fontfamily=fontfamily)
        ax.set_ylabel(ylabel, fontsize=label_fontsize, fontfamily=fontfamily)

        # Scale x and y ticks
        ax.set_yticks(np.arange(e_comb.shape[0]))
        if ylabel == "Comb.":
            n_bits = (e_comb.shape[0] - 1).bit_length()
            ax.set_yticklabels(
                [f"{i:0{n_bits}b}" for i in range(e_comb.shape[0])],
                fontsize=fontsize,
                fontfamily=fontfamily,
            )
        elif ylabel == "Device #":
            ax.set_yticklabels(valid_devices, fontsize=fontsize, fontfamily=fontfamily)

        ax.set_xticks(np.arange(e_comb.shape[1]))
        if xlabel == "Device #":
            ax.set_xticklabels(
                valid_devices,
                fontsize=fontsize,
                fontfamily=fontfamily,
                rotation=90,
            )
        else:
            ax.set_xticklabels(
                np.arange(e_comb.shape[1]) + 1,
                fontsize=fontsize,
                fontfamily=fontfamily,
            )

        plt.tight_layout()
        if set_title:
            plt.title(
                title,
                fontfamily=fontfamily,
                fontsize=fontsize,
                fontweight="bold",
            )
        plt.savefig(
            (rundir / f"quality_{plot_type}").with_suffix(self.fig_type),
            dpi=300,
            transparent=transparent_bg,
        )

    def add_failure_highlighter(
        self,
        axis: Axes,
        comb: int,
        steps: np.ndarray,
        wv_name: str,
        highlight_color: str = "red",
        width_scale: float = 2.0,
        alpha: float = 0.3,
    ) -> Axes:
        """
        Adds failure highlighting to the given axis for every step that fails.
        Failure is defined for (memristor-step) when {Q < 1 - thr}

        :param axis: axis to add failure highlighting to
        :param comb: input combination index
        :param steps: array of steps to add failure highlighting to
        :param wv_name: name of waveform with failure highlighting
        :param highlight_color: color of failure highlighting
        :param width_scale: (width_scale * wv_linewidth)
        :param alpha: alpha of failure highlighting
        :return: axis with failure highlighting added
        """

        rundir = self.sim_path / (
            f"ParamSweep0" if self.num_param_sweeps > 0 else "SingleRun"
        )
        waveforms = self.get_waveform_tensor(rundir)

        time = waveforms[comb]["time"]
        signal = waveforms[comb][wv_name]

        # build mask covering all failing steps
        mask = np.zeros_like(time, dtype=bool)

        for step in steps:
            t_start = step * self.t_cycle
            t_end = (step + 1) * self.t_cycle
            mask |= (time >= t_start) & (time <= t_end)

        axis.plot(
            time[mask],
            signal[mask],
            color=highlight_color,
            linewidth=self.cfg["wv_linewidth"] * width_scale,
            zorder=0,
            alpha=alpha,
        )

        return axis

    def plot_waveforms(
        self,
        names: list[list[tuple[int, str]]],
        rundir: pathlib.Path,
        labels: list[str] = [],
    ) -> None:
        """
        Plot an arbitrary number of waveforms for n row-wise subplots in the form of:
        [[(i, name),...,(i, name)], ..., [(j, name), ..., (k, name)]]; i,j,k = int

        Each list plots m waveforms in subplot i for i in 1:n

        :param names: list of sublists with (idx, name) pairs
        :param rundir: directory containing the simulation results
        :param labels: list of labels, that should match flattened names list

        """

        log.info(f"Plotting waveforms for combinations and devices: {names}")

        fontsize = self.cfg["fontsize"]
        fontfamily = self.cfg["fontfamily"]
        label_fontsize = self.cfg["label_fontsize"]
        wv_linewidth = self.cfg["wv_linewidth"]
        wv_colors = self.cfg["wv_colors"]
        wv_highlight_fails = self.cfg["wv_highlight_fails"]
        wv_legend = self.cfg["wv_legend"]
        wv_legend_fontsize = self.cfg["wv_legend_fontsize"]
        wv_legend_loc = self.cfg["wv_legend_loc"]
        set_grid = self.cfg["set_grid"]
        transparent_bg = self.cfg["transparent_bg"]
        x_offset_pc = self.cfg["x_offset_pc"]
        y_offset_pc = self.cfg["y_offset_pc"]

        flat_names = [name for sublist in names for _, name in sublist]
        values = (
            labels
            if (labels is not None and len(labels) == len(flat_names))
            else flat_names
        )
        label_dict = dict(zip(flat_names, values))

        waveforms = self.get_waveform_tensor(rundir)

        # Get max steps and cycle time
        max_t = waveforms[0]["time"].max()
        steps = [self.t_cycle * i for i in range(int(max_t // self.t_cycle) + 2)]

        fig, axes = plt.subplots(
            figsize=(8, 2.5 * len(names)), nrows=len(names), sharex=True, sharey=True
        )
        # Fix for single plot
        axes = np.atleast_1d(axes)

        n_bits = (len(waveforms) - 1).bit_length()
        # Plot all waveforms
        for i, names_subplot in enumerate(names):
            for j, tup in enumerate(names_subplot):
                comb, name = tup

                assert (
                    name in waveforms[comb].keys()
                ), f"The device {name} does not exist in this simulation."

                axes[i].plot(
                    waveforms[comb]["time"],
                    waveforms[comb][name],
                    label=f"{label_dict[name]}@{comb:0{n_bits}b}",
                    linewidth=wv_linewidth,
                    linestyle=self.cfg["wv_lstyles"][j % len(self.cfg["wv_lstyles"])],
                    color=wv_colors[j % len(wv_colors)],
                )

        for ax in axes.flat:
            # Set X-axis parameters
            ax.set_xlim(
                [
                    0 - self.t_cycle * x_offset_pc / 100,
                    max_t + self.t_cycle * x_offset_pc / 100,
                ]
            )
            ax.set_xticks(steps)
            ax.set_xticklabels(
                np.arange(len(steps)),
                fontsize=fontsize,
                fontfamily=fontfamily,
            )

            # Set Y-axis parameters
            ax.set_yticks([0, 0.5, 1])
            ax.set_yticklabels(
                [0, 0.5, 1],
                fontsize=fontsize,
                fontfamily=fontfamily,
            )
            ax.set_ylim([-y_offset_pc / 100, 1 + y_offset_pc / 100])
            ax.set_ylabel(
                "State",
                fontsize=label_fontsize,
                fontfamily=fontfamily,
            )

        # Highlight failures (adapt failure function for different highlightings
        if wv_highlight_fails:
            failure_map = self.build_failure_map(rundir)

            # device name → index (avoid repeated np.where)
            device_index = {
                d: i - 1 for i, d in enumerate(self.devices) if d.startswith("m_")
            }

            for subplot_idx, values in enumerate(names):

                axis = axes[subplot_idx]

                for combi, name in values:

                    dev_idx = device_index.get(name)
                    if dev_idx is None:
                        continue

                    steps = failure_map.get((combi, dev_idx), np.array([]))
                    self.add_failure_highlighter(axis, combi, steps, name)

        # Set grid if True
        if set_grid:
            for ax in axes:
                ax.grid(linestyle="-", linewidth=0.5, color="lightgray")

        # Set legend if True
        if wv_legend:
            for ax in axes:
                ax.legend(
                    fontsize=wv_legend_fontsize,
                    loc=wv_legend_loc,
                    prop={"family": fontfamily},
                )

        axes[-1].set_xlabel(
            "Step",
            fontsize=fontsize,
            fontfamily=fontfamily,
        )
        plt.tight_layout()
        plt.savefig(
            (rundir / "waveform").with_suffix(self.fig_type),
            dpi=300,
            transparent=transparent_bg,
        )

    def plot_failing_waveforms(
        self,
        rundir: pathlib.Path,
    ) -> None:
        """
        Plot all waveforms that fail at any step under <output dir> // figs // Failed_States.
        One figure per combination, containing all failing memristors.

        :param rundir: directory containing the simulation results
        """

        log.info("Plotting failing waveforms for all combinations and memristors.")

        fontsize = self.cfg["fontsize"]
        fontfamily = self.cfg["fontfamily"]
        transparent_bg = self.cfg["transparent_bg"]
        set_grid = self.cfg["set_grid"]
        wv_linewidth = self.cfg["wv_linewidth"]
        wv_lstyles = self.cfg["wv_lstyles"]
        wv_colors = self.cfg["wv_colors"]
        wv_legend_fontsize = self.cfg["wv_legend_fontsize"]
        wv_legend_loc = self.cfg["wv_legend_loc"]
        x_offset_pc = self.cfg["x_offset_pc"]
        y_offset_pc = self.cfg["y_offset_pc"]

        files = sorted(rundir.iterdir())
        num_combs = sum(1 for file in files if file.name.startswith("InputSweep"))

        failure_map = self.build_failure_map(rundir)
        waveforms = self.get_waveform_tensor(rundir)

        max_t = waveforms[0]["time"].max()
        steps_list = [self.t_cycle * i for i in range(int(max_t // self.t_cycle) + 2)]

        devices = [d for d in self.devices if d.startswith("m_")]
        n_bits = (num_combs - 1).bit_length()

        # group failures by combination
        comb_map = {}
        for (comb, dev_idx), steps in failure_map.items():
            comb_map.setdefault(comb, []).append((dev_idx, steps))

        for comb, failures in comb_map.items():

            fig, ax = plt.subplots(figsize=(10, 3))

            time = waveforms[comb]["time"]

            for plot_idx, (dev_idx, steps) in enumerate(failures):
                wv_name = devices[dev_idx]
                signal = waveforms[comb][wv_name]

                # plot waveform
                ax.plot(
                    time,
                    signal,
                    label=f"{wv_name}@{comb:0{n_bits}b}",
                    linewidth=wv_linewidth,
                    linestyle=wv_lstyles[plot_idx % len(wv_lstyles)],
                    color=wv_colors[plot_idx % len(wv_colors)],
                )

                # highlight failing regions
                self.add_failure_highlighter(ax, comb, steps, wv_name)

            # Set X-axis parameters
            ax.set_xlim(
                (
                    0 - self.t_cycle * x_offset_pc / 100,
                    max_t + self.t_cycle * x_offset_pc / 100,
                )
            )
            ax.set_xticks(steps_list)
            ax.set_xticklabels(
                np.arange(len(steps_list)),
                fontsize=fontsize,
                fontfamily=fontfamily,
            )

            if set_grid:
                ax.grid(linestyle="-", linewidth=0.5, color="lightgray")

            # Set Y-axis parameters
            ax.set_yticks([0, 0.5, 1])
            ax.set_yticklabels(
                ["0", "0.5", "1"], fontsize=fontsize, fontfamily=fontfamily
            )
            ax.set_ylim((-y_offset_pc / 100, 1 + y_offset_pc / 100))
            ax.legend(
                fontsize=wv_legend_fontsize,
                prop={"family": fontfamily},
                loc=wv_legend_loc,
            )

            fig_dir = rundir / "Failed_States"
            fig_dir.mkdir(parents=True, exist_ok=True)
            fig_name = f"failing_waveforms_comb_{comb:0{n_bits}b}"
            plt.tight_layout()
            plt.savefig(
                (fig_dir / fig_name).with_suffix(self.fig_type),
                dpi=300,
                transparent=transparent_bg,
            )

            plt.close(fig)