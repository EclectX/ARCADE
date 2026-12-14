"""SPICE wrapper for a component controlled by a switch."""

from Components.Device import Device


class SwitchedComponent(Device):
    """Connect a circuit component in series with a switch.

    The wrapper creates a SPICE subcircuit containing the component, switch,
    and PWL control-voltage source. It also supplies the instance netlist used
    to place the wrapper in a parent circuit.
    """

    def __init__(
        self,
        name: str,
        component: Device,
        switch: Device,
        switch_pwl_file=None,
    ) -> None:
        """Initialize a switched component.

        Args:
            name: Instance name used in the SPICE netlist.
            component: Circuit device to switch.
            switch: Switch device used to control the component connection.
            switch_pwl_file: Optional PWL file controlling the switch. Defaults
                to ``"{name}_switch.csv"``.
        """
        self.name = name
        self.component = component
        self.switch = switch
        # PWL file for controlling the switch. If not provided, it defaults to "{name}_switch.csv"
        # The switch is currently driven by a PWL ideal voltage source
        self.switch_pwl = switch_pwl_file
        if self.switch_pwl is None:
            self.switch_pwl = f"{name}_switch.csv"
        # Additional attributes to store extra nodes and parameters for netlist generation
        self.component_extra_nodes = self.component.get_extra_nodes()
        self.component_parameters = self.component.get_parameters()
        self.switch_extra_nodes = self.switch.get_extra_nodes()
        self.switch_parameters = self.switch.get_parameters()
        super().__init__()

    def subcircuit(self) -> str:
        """Build the SPICE subcircuit for this switched component.

        Returns:
            A complete subcircuit definition containing the component, switch,
            control-voltage source, and supporting parameters.
        """
        lines = []

        # Component definition
        component_extra_nodes = " ".join(self.component_extra_nodes)
        switch_extra_nodes = " ".join(self.switch_extra_nodes)
        lines.append(
            f".SUBCKT switched_{type(self.component).__name__} component_node switched_node control_node internal_node {component_extra_nodes} {switch_extra_nodes} \n"
        )
        self.component.connect(["component_node", "internal_node"])
        lines.append(self.component.component_netlist())

        # Switch definition
        
        # Legacy hardcoded ideal switch
        # lines.append(
        #     f"S_switch_{type(self.component).__name__} internal_node switched_node control_node 0 SW\n"
        # )
        
        self.switch.connect(["internal_node", "switched_node", "control_node"])
        lines.append(self.switch.component_netlist())
        
        # PWL source for controlling the switch
        lines.append(
            f"V_switch_{type(self.component).__name__}_ctrl control_node 0 PWL file={{switch_pwl_file}}\n"
        )
        lines.append(f'.param switch_pwl_file="{self.switch_pwl}"\n')
        lines.append(f".ENDS switched_{type(self.component).__name__}\n")
        lines.append("\n")
        return "".join(lines)

    def connect(self, nodeList: list) -> None:
        """Assign the component-side and switched-side circuit nodes.

        Args:
            nodeList: Two nodes in component-node, switched-node order.
        """
        self.component_node = nodeList[0]
        self.switched_node = nodeList[1]

    def connect_sw_component(self, component_node: str, switched_node: str) -> None:
        """Assign the component and switched nodes using explicit arguments.

        Args:
            component_node: Node connected to the component.
            switched_node: Node exposed on the switched side.
        """
        self.component_node = component_node
        self.switched_node = switched_node

    def netlist(self) -> str:
        """Build the SPICE instance line for this switched component.

        Returns:
            A subcircuit call containing control, internal, extra, and
            component-parameter nodes.
        """
        internal_node = f"{self.name}_internal"
        component_extra_nodes = " ".join(
            [f"{self.name}_{node}" for node in self.component_extra_nodes]
        )
        component_parameters = ", ".join(
            [
                f'{key}="{value}"' if type(value) is str else f"{key}={value}"
                for key, value in self.component_parameters.items()
            ]
        )
        if component_parameters:
            component_parameters = f", {component_parameters}"
        return f'X{self.name} {self.component_node} {self.switched_node} {self.name}_control {internal_node} {component_extra_nodes} switched_{type(self.component).__name__} params: switch_pwl_file="{self.switch_pwl}"{component_parameters}\n'

    def get_circuit_id(self) -> str:
        """Return an identifier combining the wrapper and component types.

        Returns:
            A circuit identifier such as ``SwitchedComponent(Memristor)``.
        """
        return type(self).__name__ + f"({self.component.get_circuit_id()})"
