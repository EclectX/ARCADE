"""Piecewise-linear voltage source for SPICE circuit components."""

from Components.Device import Device


class PWLVoltage(Device):
    """Represent a SPICE PWL voltage source driven from a CSV file.

    The PWL source uses ``pwl_file`` from its parameters when supplied,
    otherwise it defaults to ``"{name}.csv"``.
    """

    def __init__(self, name: str, parameters: dict = {}) -> None:
        """Initialize a PWL voltage source.

        Args:
            name: Instance name used in the SPICE netlist.
            parameters: Source parameters, including optional ``pwl_file``.
        """
        self.name = name
        self.parameters = parameters
        super().__init__()

    def subcircuit(self) -> str:
        """Return an empty subcircuit definition for this standalone source.

        Returns:
            An empty string.
        """
        return ""

    def connect(self, nodeList: list) -> None:
        """Assign the positive and negative circuit nodes.

        Args:
            nodeList: Two nodes in positive-node, negative-node order.
        """
        self.positive_node = nodeList[0]
        self.negative_node = nodeList[1]

    def netlist(self) -> str:
        """Build the SPICE instance line for this PWL voltage source.

        Returns:
            A voltage instance referencing the configured PWL CSV file.
        """
        return f"V{self.name} {self.positive_node} {self.negative_node} PWL file=\"{self.parameters.get('pwl_file', f'{self.name}.csv')}\"\n"

    def component_netlist(self) -> str:
        """Build the PWL source fragment used inside a switched component.

        Returns:
            A PWL voltage instance and its ``pwl_file`` parameter definition.
        """
        lines = []
        lines.append(
            f"V_pwl {self.positive_node} {self.negative_node} PWL file={{pwl_file}}\n"
        )
        lines.append(
            f".param pwl_file=\"{self.parameters.get('pwl_file', f'{self.name}.csv')}\"\n"
        )
        return "".join(lines)

    def get_parameters(self) -> dict:
        """Return the PWL voltage source parameters.

        Returns:
            A mapping of parameter names to values.
        """
        return self.parameters
