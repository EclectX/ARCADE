"""Abstract base class for SPICE switch devices."""

from Components.Device import Device


class AbstractSwitch(Device):
    """Provide shared state and node connections for switch implementations.

    Concrete switch subclasses must implement SPICE netlist and subcircuit
    generation. The base class assigns the top, bottom, and control nodes used
    by switch instances.
    """

    def __init__(self, name: str, parameters: dict = {}) -> None:
        """Initialize a switch with a name and model parameters.

        Args:
            name: Instance name used in SPICE netlists.
            parameters: Switch model and instance parameters.
        """
        self.name = name
        self.parameters = parameters
        super().__init__()

    def netlist(self) -> str:
        """Build the SPICE instance line for the switch.

        Raises:
            NotImplementedError: If a concrete subclass does not implement this method.

        Returns:
            A SPICE switch instance line.
        """
        raise NotImplementedError("Subclasses must implement netlist method")

    def subcircuit(self) -> str:
        """Build the SPICE model or subcircuit definition for the switch.

        Raises:
            NotImplementedError: If a concrete subclass does not implement this method.

        Returns:
            A SPICE model or subcircuit definition.
        """
        raise NotImplementedError("Subclasses must implement netlist method")

    def component_netlist(self) -> str:
        """Build the switch fragment used inside a switched component.

        Raises:
            NotImplementedError: If a concrete subclass does not implement this method.

        Returns:
            A SPICE switch fragment.
        """
        raise NotImplementedError("Subclasses must implement netlist method")

    def connect(self, nodeList: list) -> None:
        """Assign the top, bottom, and control nodes.

        Args:
            nodeList: Three nodes in top, bottom, and control order.
        """
        self.top_node = nodeList[0]
        self.bottom_node = nodeList[1]
        self.control_node = nodeList[2]

    def get_parameters(self) -> dict:
        """Return the switch model and instance parameters.

        Returns:
            A mapping of parameter names to values.
        """
        return self.parameters
    