"""Per-instruction and per-device energy estimation from SPICE power traces."""

import numpy as np
import pandas as pd
import json
import logging as log
import pathlib
from plotly import graph_objects as go
from Algorithm.Algorithm import Algorithm


class EnergyEstimation:
    """Calculate device and supply energy from SPICE power traces.

    Power values are integrated over each micro-instruction time interval using
    the trapezoidal rule. Device and supply energies are reported in picojoules
    and written to ``energy_consumption.json`` in the run directory.

    Attributes:
        shape: Crossbar dimensions as (rows, columns).
        config: Circuit and simulation configuration.
        run_dir: Directory where energy reports and plots are written.
        algorithm: Ordered micro-instructions executed by the simulation.
        alg_timetrace: Instruction boundary timestamps aligned to power trace data.
    """

    def __init__(self, config: dict, run_dir: pathlib.Path, algorithm: Algorithm, alg_timetrace: list[float]):
        """Initialize an energy estimator for one simulation run.

        Args:
            config: Circuit and simulation configuration.
            run_dir: Directory containing trace data and receiving energy reports.
            algorithm: Algorithm used by the simulation.
            alg_timetrace: Simulation time index, sampled at the end of each micro-instruction.
        """
        self.shape: tuple[int, int] = algorithm.shape
        self.config: dict = config
        self.run_dir: pathlib.Path = run_dir
        self.algorithm: list = algorithm.instructions
        self.alg_timetrace: list[float] = alg_timetrace[::4]

    def calc_energy_consumption(self, df: pd.DataFrame) -> dict:
        """Integrate power traces and calculate energy per instruction.

        Args:
            df: Power-trace DataFrame whose index is simulation time and whose
                columns contain names such as ``P(m_0_0)``, ``P(c0)``, or
                ``P(r0)``.

        Returns:
            A nested energy dictionary. It contains instruction-specific
            ``device_energy`` and ``supply_energy`` mappings, ``step_energies``,
            and the rounded total supply energy in picojoules.

        Raises:
            KeyError: If a required power-trace column is missing.
        """

        t_prev = 0

        energies = {}
        
        rows, cols = self.shape

        # find indices in state_traces.index that correspond to each time in time_index
        for t, time in enumerate(self.alg_timetrace):
            # find the closest time in state_traces.index to the current time
            closest_time_index = int(np.argmin(np.abs(df.index - time)))

            # timespan list all times from index between t_prev and  at closest_time_index
            timespan = df.index[(df.index > t_prev) & (df.index <= df.index[closest_time_index])]
            df_timespan = df.loc[timespan]

            energy_consumption_devices = {}
            for row in range(rows):
                # row resisitors
                if self.config["CIRCUIT"]["CROSSBAR"]["PULL_RESISTOR"]:
                    energy_consumption_devices[f"res_r{row}"] = (
                        np.trapezoid(df_timespan[f"P(res_r{row})"], timespan) * 1e12
                    )
                for col in range(cols):
                    # Memristive devices
                    energy_consumption_devices[f"m_{row}_{col}"] = (
                        np.trapezoid(df_timespan[f"P(m_{row}_{col})"], timespan) * 1e12
                    )  # convert to pJ

            for col in range(cols):
                # col resisitors
                if self.config["CIRCUIT"]["CROSSBAR"]["PULL_RESISTOR"]:
                    energy_consumption_devices[f"res_c{col}"] = (
                        np.trapezoid(df_timespan[f"P(res_c{col})"], timespan) * 1e12
                    )  # convert to pJ

            # switches
            if self.config["CIRCUIT"]["CROSSBAR"]["1T1R"]:
                for row in range(rows):
                    for col in range(cols):
                        energy_consumption_devices[f"sw_m_{row}_{col}"] = (
                            np.trapezoid(df_timespan[f"P(sw_m_{row}_{col})"], timespan) * 1e12
                        )

            for col in range(cols):
                energy_consumption_devices[f"sw_c{col}"] = np.trapezoid(df_timespan[f"P(sw_c{col})"], timespan) * 1e12

            for row in range(rows):
                energy_consumption_devices[f"sw_r{row}"] = np.trapezoid(df_timespan[f"P(sw_r{row})"], timespan) * 1e12

            if self.config["CIRCUIT"]["CROSSBAR"]["PULL_RESISTOR"]:
                for row in range(rows):
                    energy_consumption_devices[f"sw_res_r{row}"] = (
                        np.trapezoid(df_timespan[f"P(sw_res_r{row})"], timespan) * 1e12
                    )

                for col in range(cols):
                    energy_consumption_devices[f"sw_res_c{col}"] = (
                        np.trapezoid(df_timespan[f"P(sw_res_c{col})"], timespan) * 1e12
                    )

            energy_consumption_devices["total"] = sum(energy_consumption_devices.values())

            energy_consumption_supply = {}
            for col in range(cols):
                energy_consumption_supply[f"c{col}"] = np.trapezoid(df_timespan[f"P(c{col})"], timespan) * 1e12

            for row in range(rows):
                energy_consumption_supply[f"r{row}"] = np.trapezoid(df_timespan[f"P(r{row})"], timespan) * 1e12

            # If pull-up/down resistors are used, include their supply energy as well
            if self.config["CIRCUIT"]["CROSSBAR"]["PULL_RESISTOR"]:
                for row in range(rows):
                    energy_consumption_supply[f"res_r{row}"] = (
                        np.trapezoid(df_timespan[f"P(resv_r{row})"], timespan) * 1e12
                    )

                for col in range(cols):
                    energy_consumption_supply[f"res_c{col}"] = (
                        np.trapezoid(df_timespan[f"P(resv_c{col})"], timespan) * 1e12
                    )

            energy_consumption_supply["total"] = sum(energy_consumption_supply.values())

            if t > 0 and t - 1 < len(self.algorithm):
                log.debug(
                    f"Energy consumption for instruction {self.algorithm[t-1]} at time {time:.2e} s: {energy_consumption_devices['total']:.2f} pJ (devices), {energy_consumption_supply['total']:.2f} pJ (supply)"
                )

            energies[f"time_{t}"] = {
                "instruction": (str(self.algorithm[t - 1]) if t > 0 and t - 1 < len(self.algorithm) else "N/A"),
                "prev_time": t_prev,
                "current_time": time,
                "device_energy": energy_consumption_devices,
                "supply_energy": energy_consumption_supply,
            }

            t_prev = time

        # Sum all totals to get total energy consumption for the entire algorithm
        total_device_energy = sum(energy["device_energy"]["total"] for energy in energies.values())
        total_supply_energy = sum(energy["supply_energy"]["total"] for energy in energies.values())
        log.info(
            f"Total energy consumption for algorithm: {total_device_energy:.2f} pJ (devices), {total_supply_energy:.2f} pJ (supply)"
        )

        # Get total energy consumption for each instruction
        step_energies = [energy["supply_energy"]["total"] for energy in energies.values()]

        energies["step_energies"] = step_energies
        energies["total"] = np.round(total_supply_energy, 6)

        with open(self.run_dir / "energy_consumption.json", "w") as f:
            json.dump(energies, f, indent=4)

        if self.config["DEBUG"]["PLOT_ENERGIES"]:
            fig = go.Figure()

            # plot total energy consumption for memristors and supply over time
            time_points = [t for t in range(len(self.alg_timetrace))]
            dev_energies = [energies[f"time_{t}"]["device_energy"]["total"] for t in range(len(self.alg_timetrace))]
            supply_energies = [energies[f"time_{t}"]["supply_energy"]["total"] for t in range(len(self.alg_timetrace))]

            fig.add_trace(
                go.Scatter(
                    x=time_points,
                    y=dev_energies,
                    mode="lines+markers",
                    name="Device Energy (pJ)",
                )
            )
            fig.add_trace(
                go.Scatter(
                    x=time_points,
                    y=supply_energies,
                    mode="lines+markers",
                    name="Supply Energy (pJ)",
                )
            )
            fig.update_layout(
                title="Energy Consumption Over Time",
                xaxis_title="Time (Cycle)",
                yaxis_title="Energy (pJ)",
            )
            # write fig to html file
            fig.write_html(self.run_dir / "energies.html")

        return energies
