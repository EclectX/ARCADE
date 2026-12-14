"""Crossbar netlist construction for memristive Logic-in-Memory circuits."""

from Components.Device import Device
from Components.Memristor import Memristor
from Components.Resistor import Resistor
from Components.SwitchedComponent import SwitchedComponent
from Components.PWLVoltage import PWLVoltage

from Components.IdealSwitch import IdealSwitch
from Components.NMosSwitch import NMosSwitch
from Components.PMosSwitch import PMosSwitch

import numpy as np


class Crossbar:
    """Generate SPICE drivers and memristor devices for a crossbar.

    The crossbar dimensions, initial state, topology, switch model, pull
    resistors, and initial-state variation are read from the supplied
    configuration. Netlist fragments and PWL waveform names are accumulated
    during generation.

    Attributes:
        config: Circuit and simulation configuration.
        switched: Whether the crossbar uses 1T1R switched memristors.
        pull_res: Whether pull-down resistors are included.
        pull_resistance: Pull-resistor resistance.
        rows: Number of crossbar rows.
        cols: Number of crossbar columns.
        initial_state: Initial state map for memristors.
        input_waveforms: PWL waveform files referenced by the netlist.
        memristor_devicenames: Names of generated memristor instances.
        netlist_lines: Generated SPICE netlist lines.
    """

    def __init__(
        self,
        config: dict,
        rows: int,
        cols: int,
        initial_state: np.ndarray,
    ) -> None:
        """Initialize a crossbar netlist generator.

        Args:
            config: Circuit and simulation configuration dictionary.
            rows: Number of crossbar rows.
            cols: Number of crossbar columns.
            initial_state: Initial-state map indexed by row and column.
        """
        self.config = config
        self.switched = config["CIRCUIT"]["CROSSBAR"]["1T1R"]
        self.pull_res = config["CIRCUIT"]["CROSSBAR"]["PULL_RESISTOR"]
        self.pull_resistance = config["CIRCUIT"]["CROSSBAR"]["PULL_RESISTANCE"]

        self.w_init_on = config["CIRCUIT"]["CROSSBAR"]["W_INIT_ON"]
        self.w_init_off = config["CIRCUIT"]["CROSSBAR"]["W_INIT_OFF"]
        self.w_init_offset = config["CIRCUIT"]["CROSSBAR"]["W_INIT_OFFSET"]
        self.w_init_std = config["CIRCUIT"]["CROSSBAR"]["W_INIT_STD"]
        self.w_init_max_sigma = config["CIRCUIT"]["CROSSBAR"]["W_INIT_MAX_SIGMA"]

        self.w_init_variation = config["SIMULATION"]["W_INIT_VARIATION"]

        self.rows = rows
        self.cols = cols
        self.initial_state = initial_state

        self.input_waveforms = []
        self.memristor_devicenames = []
        self.netlist_lines = []

    def add_pwl_voltage(self, name: str) -> PWLVoltage:
        """Create a PWL voltage source and register its waveform file.

        Args:
            name: Voltage-source instance name.

        Returns:
            A PWL voltage source configured to read ``pwl/<name>.csv``.
        """
        voltage = PWLVoltage(name, parameters={"pwl_file": f"pwl/{name}.csv"})
        self.input_waveforms.append(f"{name}.csv")
        return voltage

    def add_switch(self, name: str, type: str = "NMOS") -> Device:
        """Create a configured ideal, NMOS, or PMOS switch.

        Args:
            name: Switch instance name.
            type: ``"PMOS"`` for a PMOS switch; otherwise an NMOS switch is
                used when MOS switching is enabled.

        Returns:
            The configured switch device.
        """
        if self.config["CIRCUIT"]["SWITCHING"]["SWITCH_MODEL"] == "MOS":
            sw_conf = self.config["CIRCUIT"]["SWITCHING"]["NMOS_PARAMS"]
            parameters = {
                "Vt": sw_conf.get("Vt", 0.5),
                "KP": sw_conf.get("KP", 1e6),
                "LAMBDA": sw_conf.get("LAMBDA", 0),
                "L": sw_conf.get("L", 1e-6),
                "W": sw_conf.get("W", 1e-6),
            }
            if type == "PMOS":
                switch = PMosSwitch(name, parameters=parameters)
            else:
                switch = NMosSwitch(name, parameters=parameters)
        else:
            sw_conf = self.config["CIRCUIT"]["SWITCHING"]["IDEAL_PARAMS"]
            parameters = {
                "Ron": sw_conf.get("Ron", 1.0),
                "Roff": sw_conf.get("Roff", 1e6),
                "Vt": sw_conf.get("Vt", 0.5),
            }
            switch = IdealSwitch(name, parameters=parameters)
        return switch

    def add_voltage_driver(self, name: str) -> SwitchedComponent:
        """Create a PWL-controlled voltage driver.

        Args:
            name: Base name for the driver and its enable waveform.

        Returns:
            A switched PWL voltage component used as a crossbar driver.
        """
        driver = SwitchedComponent(
            f"{name}_driver",
            component=self.add_pwl_voltage(name),
            switch=self.add_switch(f"{name}_switch", type="PMOS"),
            switch_pwl_file=f"pwl/{name}_en.csv",
        )
        self.input_waveforms.append(f"{name}_en.csv")
        return driver

    def get_initial_state(self, row: int, col: int) -> int:
        """Resolve the initial memristor state for one crossbar position.

        Integer, string, continuous, high, and low state symbols are supported.
        High and low states may be sampled from normal distributions when
        initial-state variation is enabled.

        Args:
            row: Crossbar row index.
            col: Crossbar column index.

        Returns:
            The resolved initial memristor state value.

        Raises:
            ValueError: If the state map contains an unsupported value.
        """
        state = self.initial_state[row][col]

        if state == 0 or state == "0":
            return self.w_init_off
        elif state == 1 or state == "1":
            return self.w_init_on
        elif isinstance(state, float):
            # Interpreted as a continuous value between 0 and 1
            return self.w_init_off + state * (self.w_init_on - self.w_init_off)
        elif state in ("h", "H"):
            # High (1 with variation)
            if self.w_init_variation:
                mean = self.w_init_on - self.w_init_offset
                high = np.random.normal(mean, self.w_init_std)
                # Ensure high is below w_init_on and above mean - max_sig * std
                return max(min(high, self.w_init_on), mean - self.w_init_max_sigma * self.w_init_std)
            else:
                return self.w_init_on
        elif state in ("l", "L"):
            # Low (0 with variation)
            if self.w_init_variation:
                mean = self.w_init_off + self.w_init_offset
                low = np.random.normal(mean, self.w_init_std)
                # Ensure low is above w_init_off and below mean + max_sig * std
                return min(max(low, self.w_init_off), mean + self.w_init_max_sigma * self.w_init_std)
            else:
                return self.w_init_off
        else:
            raise ValueError(
                f"Invalid initial state value at ({row}, {col}): {state}. Must be 0, 1, '0', '1', 'h' or 'l'."
            )

    def add_memristor(self, name: str, w_init: int = 0) -> Memristor:
        """Create a direct memristor instance (1R topology).

        Args:
            name: Memristor instance name.
            w_init: Initial normalized or physical memristor state.

        Returns:
            A configured memristor device.
        """

        mem = Memristor(name, parameters={"w_init": w_init}, config=self.config)
        self.memristor_devicenames.append(name)
        return mem

    def add_1t1r_memristor(self, name: str, w_init: int = 0) -> SwitchedComponent:
        """Create a memristor paired with a switch in 1T1R topology.

        Args:
            name: Base name for the memristor and switch.
            w_init: Initial normalized or physical memristor state.

        Returns:
            A switched component containing the memristor.
        """
        sw_mem = SwitchedComponent(
            name,
            component=self.add_memristor(name, w_init=w_init),
            switch=self.add_switch(f"{name}_switch", type="PMOS"),
            switch_pwl_file=f"pwl/{name}.csv",
        )
        self.input_waveforms.append(f"{name}.csv")
        return sw_mem

    def add_switched_resistor(self, name: str, resistance: float) -> SwitchedComponent:
        """Create an switched resistor for a crossbar pull-down.

        Args:
            name: Base name for the resistor and switch.
            resistance: Resistor value in ohms.

        Returns:
            A switched resistor component.
        """
        res = Resistor(name, resistance=resistance)
        sw_res = SwitchedComponent(
            f"SwRes_{name}",
            component=res,
            switch=self.add_switch(f"{name}_switch", type="NMOS"),
            switch_pwl_file=f"pwl/{name}_en.csv",
        )
        self.input_waveforms.append(f"{name}_en.csv")
        return sw_res

    def make_crossbar(self) -> None:
        """Build all crossbar drivers, pull resistors, and memristors.

        Generated instance lines and component subcircuits are appended to
        ``netlist_lines``. PWL waveform references are recorded in
        ``input_waveforms``.
        """

        # Colum drivers for Operation voltages
        self.netlist_lines.append("* Column Drivers and Pull-Down Resistors\n")
        for col in range(self.cols):
            driver = self.add_voltage_driver(f"c_{col}")
            driver.connect_sw_component(component_node=f"c{col}", switched_node="0")
            self.netlist_lines.append(driver.netlist())
            if self.pull_res:
                # Add push-pull resistor to column
                sw_res = self.add_switched_resistor(f"res_c{col}", resistance=self.pull_resistance)
                sw_res.connect_sw_component(component_node=f"c{col}_res", switched_node=f"c{col}")

                res_voltage = self.add_pwl_voltage(f"res_c{col}_v")
                res_voltage.connect([f"c{col}_res", "0"])

                self.netlist_lines.append(sw_res.netlist())
                self.netlist_lines.append(res_voltage.netlist())

        self.netlist_lines.append("\n* Row Drivers and Pull-Down Resistors\n")
        for row in range(self.rows):
            # Row driver for SET and RESET
            row_driver = self.add_voltage_driver(f"r_{row}")
            row_driver.connect_sw_component(component_node=f"r{row}", switched_node="0")
            self.netlist_lines.append(row_driver.netlist())

            # Add Push-Pull Resistor
            if self.pull_res:
                sw_res = self.add_switched_resistor(f"res_r{row}", resistance=self.pull_resistance)
                sw_res.connect_sw_component(component_node=f"r{row}_res", switched_node=f"r{row}")

                res_voltage = self.add_pwl_voltage(f"res_r{row}_v")
                res_voltage.connect([f"r{row}_res", "0"])

                self.netlist_lines.append(sw_res.netlist())
                self.netlist_lines.append(res_voltage.netlist())

        self.netlist_lines.append("\n* Memristor Crossbar\n")
        for row in range(self.rows):
            for col in range(self.cols):

                if self.switched:
                    mem = self.add_1t1r_memristor(f"m_{row}_{col}", w_init=self.get_initial_state(row, col))
                    mem.connect_sw_component(component_node=f"c{col}", switched_node=f"r{row}")
                    self.netlist_lines.append(mem.netlist())
                else:
                    mem = self.add_memristor(f"m_{row}_{col}", w_init=self.get_initial_state(row, col))
                    mem.connect([f"c{col}", f"r{row}"])
                    self.netlist_lines.append(mem.netlist())

        # Add subcircuits at the end
        self.netlist_lines.append("\n* Component Subcircuit Definitions\n")
        for circuit in Device.subcircuit_registry.values():
            self.netlist_lines.append(circuit)

    def get_netlist_lines(self) -> list[str]:
        """Return the accumulated SPICE netlist lines.

        Returns:
            A list of netlist and subcircuit lines.
        """
        return self.netlist_lines

    def get_input_waveforms(self) -> list[str]:
        """Return PWL waveform filenames referenced by the crossbar.

        Returns:
            A list of relative waveform filenames.
        """
        return self.input_waveforms
