"""General DC, AC, and PWL voltage source for SPICE circuits."""

from Components.Device import Device

class Voltage(Device):
    """Represent a configurable SPICE voltage source.

    Supported modes are DC, AC, and PWL. For PWL sources, ``voltage_value``
    is expected to identify the PWL file.
    """

    def __init__(self, name: str, node_positive: str, node_negative: str, voltage_mode: str = 'DC', voltage_value: float | str = 0) -> None:
        """Initialize a voltage source.

        Args:
            name: Instance name used in the SPICE netlist.
            node_positive: Positive terminal node.
            node_negative: Negative terminal node.
            voltage_mode: Source mode: ``"DC"``, ``"AC"``, or ``"PWL"``.
            voltage_value: DC/AC magnitude or PWL file value.

        Raises:
            ValueError: If an unsupported voltage mode is used by ``netlist``.
        """
        self.name = name
        self.node_positive = node_positive
        self.node_negative = node_negative
        self.voltage_mode = voltage_mode
        self.voltage_value = voltage_value
        super().__init__()

    def netlist(self) -> str:
        """Build the SPICE instance line for this voltage source.

        Returns:
            A voltage instance line for the configured source mode.

        Raises:
            ValueError: If ``voltage_mode`` is not DC, AC, or PWL.
        """
        match self.voltage_mode:
            case 'DC':
                return f"V{self.name} {self.node_positive} {self.node_negative} DC {self.voltage_value}"
            case 'AC':
                return f"V{self.name} {self.node_positive} {self.node_negative} AC {self.voltage_value}"
            case 'PWL':
                return f"V{self.name} {self.node_positive} {self.node_negative} PWL file={self.voltage_value}"
            case _:
                raise ValueError(f"Unsupported voltage mode: {self.voltage_mode}")