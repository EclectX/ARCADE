"""SPICE raw-data parsing and crossbar trace extraction."""

from plotly import graph_objects as go
import re

import pandas as pd
import numpy as np
import logging as log

import pathlib

from .Exceptions import SimFailedException
import time


class TraceReader:
    """Read SPICE binary traces and derive crossbar state and power data.

    The reader locates the binary section of ``netlist_1.raw``, memory-maps the
    selected real or complex data, and exposes state, voltage, current, power,
    control, and internal traces as pandas DataFrames.
    """

    def __init__(self, shape, config, run_dir):
        """Initialize a trace reader for one simulation run.

        Args:
            shape: Crossbar dimensions as (rows, columns).
            config: Circuit and simulation configuration.
            run_dir: Directory containing SPICE raw and log files.
        """
        self.shape = shape
        self.config = config
        self.run_dir = run_dir

        self.traces = []
        self.time_trace = []
        self.store = None

    def process_simulation_data(self):
        """Parse the SPICE raw header and memory-map its binary trace data.

        Raises:
            SimFailedException: If the raw or log file is missing.
            ValueError: If the binary marker or header text cannot be found.

        Writes:
            An interactive waveform HTML file when enabled by debug settings.
        """
        
        start_time = time.time()
        
        # check if the files exist
        raw_file = self.run_dir / "netlist_1.raw"
        log_file = self.run_dir / "netlist_1.log"
        if not raw_file.exists() or not log_file.exists():
            log.error(f"Raw file {raw_file} or log file {log_file} does not exist. Simulation may have failed.")
            raise SimFailedException(f"Raw file {raw_file} or log file {log_file} does not exist. Simulation may have failed.")
        

        log.info(f"Raw file: {raw_file}, Log file: {log_file}")
        
        # 1. Read in chunks until "Binary:" is found (scale automatically to header size)
        markers = [
            ("Binary:\r\n".encode("utf-16-le"), "utf-16-le"),
            ("Binary:\n".encode("utf-16-le"), "utf-16-le"),
            ("Binary:\r\n".encode("utf-16-be"), "utf-16-be"),
            ("Binary:\n".encode("utf-16-be"), "utf-16-be"),
            (b"Binary:\r\n", "utf-8"),
            (b"Binary:\n", "utf-8"),
        ]

        buf = bytearray()
        header_text = None
        data_offset = None
        encoding = None

        with open(raw_file, "rb") as f:
            while True:
                chunk = f.read(65_536)  # 64 KB chunks
                if not chunk:
                    break
                buf.extend(chunk)
                for marker, enc in markers:
                    idx = buf.find(marker)
                    if idx != -1:
                        data_offset = idx + len(marker)
                        encoding = enc
                        header_text = bytes(buf[:idx]).decode(encoding, errors="replace")
                        break
                if data_offset is not None:
                    break

        if data_offset is None:
            raise ValueError("Could not locate 'Binary:' marker in .raw header.")

        if header_text is None:
            raise ValueError("Header text could not be decoded properly.")

        # 2. Parse Flags and ordered Variables from header_text
        flags = ""
        raw_names = []
        in_variables = False

        for line in header_text.splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.startswith("Flags:"):
                flags = stripped.split(":", 1)[1].strip().lower()
            elif stripped == "Variables:":
                in_variables = True
            elif in_variables:
                # Format: "<index>\t<name>\t<type>"
                parts = stripped.split("\t")
                if len(parts) >= 2 and parts[0].isdigit():
                    raw_names.append(parts[1])
                else:
                    in_variables = False

        # 3. Sanitize names while preserving index order
        self.traces = [name.replace("(", "_").replace(")", "").replace(":", "_") for name in raw_names]

        # 4. Build dtype and map binary block directly from disk
        is_complex = "complex" in flags
        is_double = "double" in flags

        if is_complex:
            dtypes = [(name, "<c16") for name in self.traces]
        else:
            val_dtype = "<f8" if is_double else "<f4"
            dtypes = [(self.traces[0], "<f8")] + [(name, val_dtype) for name in self.traces[1:]]

        row_dtype = np.dtype(dtypes)
        actual_points = (pathlib.Path(raw_file).stat().st_size - data_offset) // row_dtype.itemsize

        self.store = np.memmap(
            raw_file,
            dtype=row_dtype,
            mode="r",
            offset=data_offset,
            shape=(actual_points,),
        )
        
        self.time_trace = self.store["time"]
        self.traces = self.traces[1:]  # Exclude time from traces
        
        log.info(f"Number of traces: {len(self.traces)}")
        log.info(f"Trace length: {len(self.time_trace)}")
        
        log.info(f"Total data points: {len(self.time_trace) * len(self.traces)}")
        
        self.processing_time = time.time() - start_time
        
        log.info(f"Trace processing completed in {self.processing_time:.2f} seconds.")
        
        self.plot_results()
    
    def get_processing_time(self):
        """Return time spent parsing and preparing the raw trace data.

        Returns:
            Processing time in seconds.
        """
        return self.processing_time

    def get_state_traces(self) -> pd.DataFrame:
        """Return memristor state voltage traces sorted by row and column.

        Returns:
            DataFrame indexed by simulation time, with one state column per
            memristor.
        """
        if self.traces is None or self.store is None:
            log.error("No traces found in the simulation data.")
            return pd.DataFrame()  # Return empty DataFrame if no data is available

        state_traces = [trace for trace in self.traces if trace.startswith("V_") and trace.endswith("_state")]

        state_data = {trace: self.store[trace] for trace in state_traces}

        # sort state traces by row and column indices
        def extract_indices(trace_name):
            match = re.search(r"(\d+)_(\d+)", trace_name)
            if match:
                return int(match.group(1)), int(match.group(2))
            else:
                return float("inf"), float("inf")  # Put non-matching traces at the end

        sorted_state_traces = sorted(state_traces, key=extract_indices)

        state_data = {trace: state_data[trace] for trace in sorted_state_traces}

        # create pandas dataframe for state traces and time

        df = pd.DataFrame(state_data, index=self.time_trace)
        return df

    def get_row_col_traces(self) -> pd.DataFrame:
        """Return row and column voltage traces and save row voltages to CSV.

        Returns:
            DataFrame containing row and column voltage traces.
        """
        if self.traces is None or self.store is None:
            return pd.DataFrame()  # Return empty DataFrame if no data is available

        row_col_traces = [trace for trace in self.traces if re.match(r"V_c\d+", trace) or re.match(r"V_r\d+", trace)]

        row_col_data = {trace: self.store[(trace)] for trace in row_col_traces}

        # Save row voltages to a csv file for easier analysis
        row_voltage_df = pd.DataFrame(
            {trace: row_col_data[trace] for trace in row_col_traces if trace.startswith("V_r")},
            index=self.time_trace,
        )
        row_voltage_df.to_csv(self.run_dir / "row_voltages.csv", index=True)

        row_col_df = pd.DataFrame(row_col_data, index=self.time_trace)
        return row_col_df

    def get_voltage_differences(self) -> pd.DataFrame:
        """Calculate memristor terminal voltage differences.

        Returns:
            DataFrame containing one voltage-difference column per memristor.
        """

        if self.store is None:
            return pd.DataFrame()  # Return empty DataFrame if no data is available

        # More accurate voltage differences for 1T1R:
        # V(m_{row}_{col}_vdiff) = V(c{col}) - V(m_{row}_{col}_internal)

        vdiff_data = {}
        rows, cols = self.shape
        for row in range(rows):
            for col in range(cols):
                # get column traces to df
                mem_name = f"m_{row}_{col}"
                terminal_voltage = (
                    self.store[(f"V_{mem_name}_internal")]
                    if self.config["CIRCUIT"]["CROSSBAR"]["1T1R"]
                    else self.store[(f"V_r{row}")]
                )
                vdiff_data[f"V_{mem_name}_vdiff"] = self.store[(f"V_c{col}")] - terminal_voltage

        vdiff_df = pd.DataFrame(vdiff_data, index=self.time_trace)

        return vdiff_df

    def get_mem_currents(self) -> pd.DataFrame:
        """Return memristor branch current traces.

        Returns:
            DataFrame containing one current column per memristor.
        """

        if self.store is None:
            return pd.DataFrame()  # Return empty DataFrame if no data is available

        current_data = {}
        rows, cols = self.shape
        for row in range(rows):
            for col in range(cols):
                mem = f"m_{row}_{col}"
                current_trace = (
                    f"Ix_x{mem}_component_node" if self.config["CIRCUIT"]["CROSSBAR"]["1T1R"] else f"Ix_x{mem}_vp"
                )
                current_data[current_trace] = self.store[(current_trace)]

        mem_current_df = pd.DataFrame(current_data, index=self.time_trace)

        return mem_current_df

    def get_mem_power(self) -> pd.DataFrame:
        """Calculate instantaneous absolute memristor power.

        Returns:
            DataFrame containing one power column per memristor.
        """

        if self.store is None:
            return pd.DataFrame()  # Return empty DataFrame if no data is available

        power_data = {}
        rows, cols = self.shape
        v_mem = self.get_voltage_differences()
        i_mem = self.get_mem_currents()
        for row in range(rows):
            for col in range(cols):
                current_trace = (
                    f"Ix_xm_{row}_{col}_component_node"
                    if self.config["CIRCUIT"]["CROSSBAR"]["1T1R"]
                    else f"Ix_xm_{row}_{col}_vp"
                )
                mem_name = f"m_{row}_{col}"
                power_data[f"P({mem_name})"] = np.abs(v_mem[f"V_m_{row}_{col}_vdiff"]) * np.abs(
                    i_mem[current_trace]
                )

        power_df = pd.DataFrame(power_data, index=self.time_trace)
        return power_df

    def get_supply_currents(self) -> pd.DataFrame:
        """Return column and row voltage-driver branch currents.

        Returns:
            DataFrame containing one current column per row or column driver.
        """

        if self.store is None:
            return pd.DataFrame()  # Return empty DataFrame if no data is available

        current_data = {}
        cols = self.shape[1]
        for col in range(cols):
            current_trace = f"Ix_xc_{col}_driver_component_node"
            current_data[current_trace] = self.store[(current_trace)]

        for row in range(self.shape[0]):
            current_trace = f"Ix_xr_{row}_driver_component_node"
            current_data[current_trace] = self.store[(current_trace)]

        supply_curr_df = pd.DataFrame(current_data, index=self.time_trace)
        return supply_curr_df

    def get_supply_power(self) -> pd.DataFrame:
        """Calculate instantaneous row, column, and pull-resistor supply power.

        Returns:
            DataFrame containing named supply-power columns.
        """
        if self.store is None:
            return pd.DataFrame()  # Return empty DataFrame if no data is available

        power_data = {}
        cols = self.shape[1]
        for col in range(cols):
            v_col = np.abs(self.store[(f"V_c_{col}_driver_internal")] - self.store[(f"V_c{col}")])
            i_col = np.abs(self.store[(f"Ix_xc_{col}_driver_component_node")])
            power_data[f"P(c{col})"] = v_col * i_col

        for row in range(self.shape[0]):
            v_row = np.abs(self.store[(f"V_r_{row}_driver_internal")] - self.store[(f"V_r{row}")])
            i_row = np.abs(self.store[(f"Ix_xr_{row}_driver_component_node")])
            power_data[f"P(r{row})"] = v_row * i_row

        if self.config["CIRCUIT"]["CROSSBAR"]["PULL_RESISTOR"]:
            for row in range(self.shape[0]):
                v_row_res = np.abs(self.store[(f"V_r{row}_res")])
                i_row_res = np.abs(self.store[(f"Ix_xswres_res_r{row}_component_node")])
                power_data[f"P(resv_r{row})"] = v_row_res * i_row_res

            for col in range(self.shape[1]):
                v_col_res = np.abs(self.store[(f"V_c{col}_res")])
                i_col_res = np.abs(self.store[(f"Ix_xswres_res_c{col}_component_node")])
                power_data[f"P(resv_c{col})"] = v_col_res * i_col_res

        power_df = pd.DataFrame(power_data, index=self.time_trace)
        return power_df

    def get_resistor_voltage_differences(self) -> pd.DataFrame:
        """Return terminal-voltage differences for pull resistors.

        Returns:
            DataFrame containing row and column resistor voltage differences.
        """

        if self.store is None:
            return pd.DataFrame()  # Return empty DataFrame if no data is available

        vdiff_data = {}
        rows, cols = self.shape
        for row in range(rows):
            # row resisitors
            # res_r<row>_diff = V(r{row}) - V(r<row>_res)
            vdiff_data[f"V(res_r{row}_diff)"] = self.store[(f"V_r_{row}")] - self.store[(f"V_r_{row}_res")]

        for col in range(cols):
            # col resisitors
            # res_c<col>_diff = V(c{col}) - V(c{col}_res)
            vdiff_data[f"V(res_c{col}_diff)"] = self.store[(f"V_c_{col}")] - self.store[(f"V_c_{col}_res")]

        res_voltage_df = pd.DataFrame(vdiff_data, index=self.time_trace)
        return res_voltage_df

    def get_resistor_currents(self) -> pd.DataFrame:
        """Return pull-resistor branch current traces.

        Returns:
            DataFrame containing one current column per pull resistor.
        """

        if self.store is None:
            return pd.DataFrame()  # Return empty DataFrame if no data is available

        current_data = {}
        rows, cols = self.shape
        for row in range(rows):
            # row resisitors
            # res_r<row>_current = Ix(xswres_res_r{row}:component_node)
            current_data[f"Ix_xswres_res_r{row}_component_node)"] = self.store[(f"Ix_xswres_res_r{row}_component_node")]

        for col in range(cols):
            # col resisitors
            # res_c<col>_current = Ix(xswres_res_c{col}:component_node)
            current_data[f"Ix_xswres_res_c{col}_component_node)"] = self.store[(f"Ix_xswres_res_c{col}_component_node")]

        current_df = pd.DataFrame(current_data, index=self.time_trace)
        return current_df

    def get_resistor_power(self) -> pd.DataFrame:
        """Calculate instantaneous pull-resistor power.

        Returns:
            DataFrame containing resistor power, or an empty DataFrame when pull
            resistors are disabled.
        """

        if self.store is None:
            return pd.DataFrame()  # Return empty DataFrame if no data is available

        if not self.config["CIRCUIT"]["CROSSBAR"]["PULL_RESISTOR"]:
            return pd.DataFrame()  # Return empty DataFrame if pull resistors are not used

        power_data = {}
        rows, cols = self.shape
        for row in range(rows):
            # row resisitors
            v_row_res = np.abs(self.store[(f"V_swres_res_r{row}_internal")] - self.store[(f"V_r{row}_res")])
            i_row_res = np.abs(self.store[(f"Ix_xswres_res_r{row}_component_node")])
            power_data[f"P(res_r{row})"] = v_row_res * i_row_res

        for col in range(cols):
            # col resisitors
            v_col_res = np.abs(self.store[(f"V_swres_res_c{col}_internal")] - self.store[(f"V_c{col}_res")])
            i_col_res = np.abs(self.store[(f"Ix_xswres_res_c{col}_component_node")])
            power_data[f"P(res_c{col})"] = v_col_res * i_col_res

        power_df = pd.DataFrame(power_data, index=self.time_trace)
        return power_df

    def get_resistor_supply_voltages(self) -> pd.DataFrame:
        """Return row and column pull-resistor supply-node voltages.

        Returns:
            DataFrame containing resistor supply-node voltage traces.
        """

        if self.store is None:
            return pd.DataFrame()  # Return empty DataFrame if no data is available

        voltage_data = {}
        rows, cols = self.shape
        for row in range(rows):
            # row resisitors: V(r{row}_res)
            voltage_data[f"V(r{row}_res)"] = self.store[(f"V_r{row}_res")]

        for col in range(cols):
            # col resisitors: V(c{col}_res)
            voltage_data[f"V(c{col}_res)"] = self.store[(f"V_c{col}_res")]

        voltage_df = pd.DataFrame(voltage_data, index=self.time_trace)
        return voltage_df

    def get_switch_power(self) -> pd.DataFrame:
        """Calculate instantaneous power for memristor, driver, and pull switches.

        Returns:
            DataFrame containing named switch-power columns.
        """
        if self.store is None:
            return pd.DataFrame()  # Return empty DataFrame if no data is available

        power_data = {}
        rows, cols = self.shape

        # 1T1R switches
        if self.config["CIRCUIT"]["CROSSBAR"]["1T1R"]:
            for row in range(rows):
                for col in range(cols):
                    mem_name = f"m_{row}_{col}"
                    v_sw_diff = self.store[(f"V_{mem_name}_internal")] - self.store[(f"V_r{row}")]
                    i_sw = self.store[(f"Ix_x{mem_name}_component_node")]
                    power_data[f"P(sw_{mem_name})"] = np.abs(v_sw_diff) * np.abs(i_sw)

        # Row / Col driver switches
        for col in range(cols):
            v_col_sw_diff = self.store[(f"V_c_{col}_driver_internal")]  # - 0 since other terminal is at 0V
            i_col_sw = self.store[(f"Ix_xc_{col}_driver_component_node")]
            power_data[f"P(sw_c{col})"] = np.abs(v_col_sw_diff) * np.abs(i_col_sw)

        for row in range(rows):
            v_row_sw_diff = self.store[(f"V_r_{row}_driver_internal")]  # - 0 since other terminal is at 0V
            i_row_sw = self.store[(f"Ix_xr_{row}_driver_component_node")]
            power_data[f"P(sw_r{row})"] = np.abs(v_row_sw_diff) * np.abs(i_row_sw)

        # Switches for pull-up/down resistors
        if self.config["CIRCUIT"]["CROSSBAR"]["PULL_RESISTOR"]:
            for row in range(rows):
                v_row_sw_diff = self.store[(f"V_r{row}")] - self.store[(f"V_swres_res_r{row}_internal")]
                i_row_sw = self.store[(f"Ix_xswres_res_r{row}_component_node")]
                power_data[f"P(sw_res_r{row})"] = np.abs(v_row_sw_diff) * np.abs(i_row_sw)

            for col in range(cols):
                v_col_sw_diff = self.store[(f"V_c{col}")] - self.store[(f"V_swres_res_c{col}_internal")]
                i_col_sw = self.store[(f"Ix_xswres_res_c{col}_component_node")]
                power_data[f"P(sw_res_c{col})"] = np.abs(v_col_sw_diff) * np.abs(i_col_sw)

        power_df = pd.DataFrame(power_data, index=self.time_trace)
        return power_df

    def get_control_traces(self) -> pd.DataFrame:
        """Return switch control-node traces.

        Returns:
            DataFrame containing control traces, or an empty DataFrame without raw data.
        """

        if self.traces is None or self.store is None:
            return pd.DataFrame()  # Return empty DataFrame if no data is available

        control_traces = [trace for trace in self.traces if "_control" in trace]
        control_data = {trace: self.store[(trace)] for trace in control_traces}
        return pd.DataFrame(control_data, index=self.time_trace)

    def get_internal_traces(self) -> pd.DataFrame:
        """Return switched-component internal-node voltage traces.

        Returns:
            DataFrame containing internal-node traces, or an empty DataFrame
            without raw data.
        """

        if self.traces is None or self.store is None:
            return pd.DataFrame()  # Return empty DataFrame if no data is available

        internal_traces = [trace for trace in self.traces if "_internal" in trace]
        internal_data = {trace: self.store[(trace)] for trace in internal_traces}
        return pd.DataFrame(internal_data, index=self.time_trace)

    def get_export_traces(self) -> pd.DataFrame:
        """Build the combined state and voltage-difference export DataFrame.

        Returns:
            DataFrame with normalized state columns and memristor voltage
            columns in external-analysis format.
        """
        state_traces = self.get_state_traces()
        # rename columns to match export format: V_m_{row}_{col}_state -> m_{row}_{col}
        state_traces.columns = [state.replace("V_m_", "m_").replace("_state", "") for state in state_traces.columns]
        vdiff_traces = self.get_voltage_differences()
        # rename columns to match export format: V_m_{row}_{col}_vdiff -> V(m_{row}_{col})
        vdiff_names = []
        for vdiff in vdiff_traces.columns:
            mem_name = vdiff.replace("V_m_", "m_").replace("_vdiff", "")
            vdiff_names.append(f"V({mem_name})")
        vdiff_traces.columns = vdiff_names
        return pd.concat([state_traces, vdiff_traces], axis=1)

    def get_energy_traces(self) -> pd.DataFrame:
        """Combine memristor, resistor, switch, and supply power traces.

        Returns:
            Single DataFrame used by the energy estimator.
        """
        dfs = [
            # for device like energy estimation
            self.get_mem_power(),
            self.get_resistor_power(),
            self.get_switch_power(),
            # for supply energy estimation
            self.get_supply_power(),
        ]

        return pd.concat(dfs, axis=1)

    def plot_results(self):
        """Create an interactive Plotly HTML waveform plot when enabled.

        Enabled trace groups are selected by ``DEBUG.PLOT_WAVEFORMS``,
        ``PLOT_CONTROLS``, ``PLOT_INTERNALS``, and ``PLOT_CURRENTS``.
        """

        dfs = []

        # Filter traces according to config
        if self.config["DEBUG"]["PLOT_WAVEFORMS"]:
            # State traces
            dfs.append(self.get_state_traces())

            # Row and column voltage traces
            dfs.append(self.get_row_col_traces())
            dfs.append(self.get_voltage_differences())
        if self.config["DEBUG"]["PLOT_CONTROLS"]:
            dfs.append(self.get_control_traces())
        if self.config["DEBUG"]["PLOT_INTERNALS"]:
            dfs.append(self.get_internal_traces())
        if self.config["DEBUG"]["PLOT_CURRENTS"]:
            dfs.append(self.get_mem_currents())

        if len(dfs) == 0:
            return  # No traces to plot, exit early

        # Plotting df
        df = pd.concat(dfs, axis=1)

        fig = go.Figure()

        # sort columns to group traces by memristor
        # i.e. sort by appearance of m_{row}_{col} in column name
        def extract_indices(trace_name):
            match = re.search(r"m_(\d+)_(\d+)", trace_name)
            if match:
                return int(match.group(1)), int(match.group(2))
            else:
                return float("inf"), float("inf")  # Put non-matching traces at the end

        sorted_columns = sorted(df.columns, key=extract_indices)

        for trace in sorted_columns:
            is_current = trace.startswith("Ix(")
            fig.add_trace(
                go.Scatter(
                    x=self.time_trace,
                    y=df[trace],
                    mode="lines",
                    name=trace,
                    visible="legendonly",
                    yaxis="y2" if is_current else "y1",
                )
            )

        fig.update_layout(
            title="Simulation Results",
            xaxis_title="Time (s)",
            yaxis_title="Voltage (V)",
            yaxis2=dict(
                title="Current (A)",
                overlaying="y",
                side="right",
            ),
        )

        # write fig to html file
        fig.write_html(self.run_dir / "waveforms.html")
        
    def close_files(self):
        """Release the memory-mapped raw trace store."""
        if self.store is not None:
            del self.store
            self.store = None
