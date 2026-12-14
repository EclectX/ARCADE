"""PWL waveform generation for micro-instruction-driven crossbar controls."""

import pathlib
import pandas as pd
from Algorithm.MicroOperations.MicroInstruction import MicroInstruction
import utils.metric as metric

import logging as log


class Waveform:
    """Build PWL control signals for crossbar micro-instructions.

    The waveform record combines rise, pulse, fall, and idle timing for every
    voltage and memory-enable signal. It also adds isolation voltages for
    inactive axes in 1R circuits and exports one PWL file per signal.
    """

    def __init__(self, shape: tuple[int, int], config: dict, run_dir: pathlib.Path):
        """Initialize the waveform generator.

        Args:
            shape: Crossbar dimensions as (rows, columns).
            config: Circuit timing and voltage configuration.
            run_dir: Directory containing the run and receiving PWL files.
        """

        self.shape = shape
        self.record = pd.DataFrame()
        self.config = config
        self.run_dir = run_dir
        self.instructions: list[MicroInstruction] = []
        self.index = []

        # make pwl directory if it doesn't exist
        pwl_dir = self.run_dir / "pwl"
        pwl_dir.mkdir(parents=True, exist_ok=True)

    def create_record(self) -> None:
        """Build the combined voltage waveform DataFrame.

        Each micro-instruction uses rise, pulse, fall, and idle timing. Isolation
        voltage and enable signals are added for inactive 1R crossbar axes.
        """
        master_wave_record = pd.DataFrame()

        op_config = self.config["CIRCUIT"]["VOLTAGES"]
        timings = self.config["CIRCUIT"]["TIMINGS"]
        do_iso = not self.config["CIRCUIT"]["CROSSBAR"]["1T1R"]

        time_index = pd.Timestamp(0)

        for instr in self.instructions:

            voltages = instr.get_voltages(op_config)

            if do_iso:
                iso_voltage = instr.get_iso_voltage(op_config)
                enable_voltage = op_config["V_ENABLE"]
                # swap row and column prefixes if transposed instruction
                row_prefix = "c_" if instr.tr else "r_"
                col_prefix = "r_" if instr.tr else "c_"
                n_rows = self.shape[1] if instr.tr else self.shape[0]
                n_cols = self.shape[0] if instr.tr else self.shape[1]

                for row in range(n_rows):
                    if row not in instr.rows:
                        voltages[f"{row_prefix}{row}"] = iso_voltage
                        voltages[f"{row_prefix}{row}_en"] = enable_voltage

                # Instructions that apply voltages to both rows and columns (e.g. SET/RESET) need isolation on both axes
                if instr.is_bipolar:
                    for col in range(n_cols):
                        if col not in instr.input_columns and col not in instr.output_columns:
                            voltages[f"{col_prefix}{col}"] = iso_voltage
                            voltages[f"{col_prefix}{col}_en"] = enable_voltage

            for signal, voltage in voltages.items():
                times = [
                    time_index,
                    time_index + pd.Timedelta(seconds=timings["T_RISE"]),
                    time_index + pd.Timedelta(seconds=timings["T_RISE"]) + pd.Timedelta(seconds=timings["T_PULSE"]),
                    time_index
                    + pd.Timedelta(seconds=timings["T_RISE"])
                    + pd.Timedelta(seconds=timings["T_PULSE"])
                    + pd.Timedelta(seconds=timings["T_FALL"]),
                ]
                wave_record = pd.DataFrame(
                    {signal: [0, voltage, voltage, 0]},
                    index=pd.DatetimeIndex(times, name="time"),
                )
                # Instert wave_record into master_wave_record, aligning on the time index
                col = wave_record.columns[0]
                combined_index = master_wave_record.index.union(wave_record.index)
                combined_index = combined_index.infer_objects()
                master_wave_record = master_wave_record.reindex(combined_index).sort_index()
                master_wave_record.loc[wave_record.index, col] = wave_record[col]
                # De-fragment master_wave_record
                master_wave_record = master_wave_record.copy()
            time_index += pd.Timedelta(seconds=timings["T_CYCLE"])

        # Add extra 0 at the end of the simulation
        for col in master_wave_record.columns:
            master_wave_record.loc[time_index, col] = 0

        master_wave_record.fillna(0, inplace=True)

        # Sort columns with c_ first, then m_, then r_
        sorted_columns = sorted(
            master_wave_record.columns, key=lambda x: (0 if x.startswith("c_") else 1 if x.startswith("m_") else 2, x)
        )
        master_wave_record = master_wave_record[sorted_columns]

        self.record = master_wave_record

    def make_waveforms(self) -> None:
        """Convert timing to seconds and write PWL waveform files.

        Writes:
            ``pwl.csv`` and one CSV PWL file per signal below ``run_dir/pwl``.
        """

        log.debug(self.record)

        # convert index to integer time in seconds
        self.index = (self.record.index - self.record.index[0]).total_seconds().values

        # convert to SI units
        si_index = [metric.si_str(t) for t in self.index]

        # use the SI index as the index of the record
        self.record.index = si_index

        self.record.to_csv(self.run_dir / "pwl.csv")

        for column in self.record.columns:

            filename = self.run_dir / "pwl" / f"{column}.csv"
            self.record[[column]].to_csv(filename, header=False)

    def generate_waveforms(self, instructions=[]) -> None:
        """Generate PWL records for an instruction sequence.

        Args:
            instructions: Ordered micro-instructions to convert into waveforms.
        """
        self.instructions = instructions
        self.create_record()
        self.make_waveforms()

    def get_waveform_filenames(self) -> list[str]:
        """Return filenames generated for each waveform signal.

        Returns:
            A list of signal names suffixed with ``.csv``.
        """
        record_names = self.record.columns.tolist()
        return [f"{name}.csv" for name in record_names]

    def check_waveforms(self, files_from_netlist: list[str]) -> None:
        """Compare generated waveforms with PWL files referenced by the netlist.

        Args:
            files_from_netlist: PWL filenames expected by the netlist.

        Missing netlist files are replaced by constant-zero PWL files. Extra
        generated files are reported as signals absent from the netlist.
        """
        created_files = set(self.get_waveform_filenames())
        netlist_files = set(files_from_netlist)
        extra_files = created_files - netlist_files
        missing_files = netlist_files - created_files

        if missing_files:
            log.debug(f"Missing waveform files from Netlist: {missing_files}")
            log.debug("Creating missing waveform files with default 0V values...")
            for file in missing_files:
                with open(self.run_dir / "pwl" / file, "w") as f:
                    f.write("0 0\n")
                    f.write(f"{self.index[-1]} 0\n")

        if extra_files:
            log.debug(f"Signals generated missing in netlist: {extra_files}")

        if not missing_files:
            log.debug("All expected waveform files are present.")

    def get_sim_time(self) -> float:
        """Return the final waveform timestamp.

        Returns:
            Total simulation duration in seconds.
        """
        return self.index[-1]

    def get_time_index(self) -> list[float]:
        """Return all waveform timestamps.

        Returns:
            A list of timestamps in seconds.
        """
        return self.index
