"""Base interface for SPICE circuit device components."""


class Device:
    """Define the shared interface and subcircuit registry for circuit devices.

    Subclasses provide a SPICE subcircuit, netlist representation, connection
    behavior, and optional extra nodes or parameters. Constructing a device
    registers its subcircuit under its circuit identifier.

    Attributes:
        subcircuit_registry: Mapping of circuit identifiers to SPICE subcircuits.
    """

    subcircuit_registry: dict[str, str] = {}

    def __init__(self) -> None:
        """Register this device type's subcircuit."""
        Device.subcircuit_registry[self.get_circuit_id()] = self.subcircuit()

    def subcircuit(self) -> str:
        """Return the SPICE subcircuit definition for this device.

        Returns:
            A SPICE subcircuit string, or an empty string if none is required.
        """
        return ""

    def netlist(self) -> str:
        """Return the SPICE instance line for this device.

        Returns:
            A SPICE netlist line, or an empty string if none is required.
        """
        return ""

    def component_netlist(self) -> str:
        """Return the netlist fragment used when the device is a component.

        Subclasses may override this to provide parameters or node layouts
        appropriate for a component-level subcircuit.

        Returns:
            The component's SPICE netlist fragment.
        """
        return self.netlist()

    def get_extra_nodes(self) -> list:
        """Return additional internal nodes exposed by the device.

        Returns:
            A list of extra node names.
        """
        return []

    def get_parameters(self) -> dict:
        """Return parameters required to instantiate the device.

        Returns:
            A mapping of parameter names to values.
        """
        return {}

    def connect(self, nodeList: list) -> None:
        """Assign SPICE nodes to the device's connection points.

        Args:
            nodeList: Nodes in the order required by the device.
        """
        pass

    def get_circuit_id(self) -> str:
        """Return the identifier used to register this device subcircuit.

        Subclasses that compose other devices may override this to distinguish
        combinations that require separate subcircuit definitions.

        Returns:
            A unique circuit identifier, normally based on the concrete class name.
        """
        return type(self).__name__
