"""SPICE netlist file assembly for a memristive crossbar circuit."""

import pathlib

import numpy as np

from .Crossbar import Crossbar

# Ever array has
# - rows ✓
# - cols ✓
# - row select lines ✓
# - col select lines ✓
# - devices at each crosspoint ✓
# - optional device selectors (Switches, Transistors) ✓
# - optional periphery (pulldowns, pullups, etc) ✓
# - optional partitioning (subarrays)


class Netlist:
    """Generate and write the SPICE netlist for a configured crossbar.

    The netlist assembler delegates crossbar devices, drivers, pull resistors,
    switches, and subcircuit definitions to `Crossbar`.
    """

    def __init__(
        self,
        run_dir: pathlib.Path,
        config: dict,
        shape: tuple[int, int],
        initial_state: np.ndarray,
    ) -> None:
        """Initialize a netlist writer for a crossbar.

        Args:
            run_dir: Directory where ``netlist.net`` is written.
            config: Circuit and simulation configuration.
            shape: Crossbar dimensions as (rows, columns).
            initial_state: Initial-state map indexed by row and column.
        """
        self.rows, self.cols = shape
        self.initial_state = initial_state

        self.netlist_lines = []
        self.config = config

        self.netlist_lines.append(f"* SPICE Netlist for Memristive Crossbar\n")

        self.file_path = run_dir / "netlist.net"

        self.crossbar = Crossbar(config, self.rows, self.cols, self.initial_state)

    def make_netlist_file(self):
        """Generate the crossbar netlist and write it to disk.

        This method appends the SPICE end marker after all crossbar and
        subcircuit lines and writes the complete result to ``netlist.net``.
        """

        self.crossbar.make_crossbar()
        self.netlist_lines.extend(self.crossbar.get_netlist_lines())

        self.netlist_lines.append(".END\n")

        with open(self.file_path, "w") as f:
            for i, line in enumerate(self.netlist_lines):
                f.write(line)

    def get_waveform_filenames(self):
        """Return PWL waveform files referenced by the generated netlist.

        Returns:
            A list of relative waveform filenames.
        """
        return self.crossbar.get_input_waveforms()
