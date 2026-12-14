"""Resistor device for SPICE circuit netlists."""

from Components.Device import Device


class Resistor(Device):
    """Represent a resistor with a fixed SPICE resistance value."""

    def __init__(self, name: str, resistance: float) -> None:
        """Initialize a resistor.

        Args:
            name: Instance name used in the SPICE netlist.
            resistance: Resistance value in ohms.
        """
        self.name = name
        self.resistance = resistance
        super().__init__()

    def subcircuit(self) -> str:
        """Return an empty subcircuit definition for this basic device.

        Returns:
            An empty string.
        """
        return ""

    def connect(self, nodeList: list) -> None:
        """Assign the two circuit nodes connected by the resistor.

        Args:
            nodeList: Two nodes in first-node, second-node order.
        """
        self.node1 = nodeList[0]
        self.node2 = nodeList[1]

    def netlist(self) -> str:
        """Build the SPICE instance line for this resistor.

        Returns:
            A resistor instance containing name, nodes, and resistance.
        """
        return f"R{self.name} {self.node1} {self.node2} {self.resistance}\n"

    def component_netlist(self) -> str:
        """Build the resistor fragment used inside a switched component.

        Returns:
            A fixed-name resistor instance containing nodes and resistance.
        """
        return f"R_res {self.node1} {self.node2} {self.resistance}\n"
