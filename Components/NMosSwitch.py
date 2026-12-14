"""NMOS transistor implementation for SPICE switch devices."""

from Components.AbstractSwitch import AbstractSwitch


class NMosSwitch(AbstractSwitch):
    """Represent an NMOS transistor used as a circuit switch.

    The switch uses the ``NMOSSW`` SPICE model and exposes configurable
    threshold voltage, process gain, channel length, and channel width.
    """

    def netlist(self) -> str:
        """Build the SPICE instance line for this NMOS switch.

        Returns:
            An NMOS transistor instance line with top, bottom, and control nodes.
        """
        params = ", ".join([f"{key}={value}" for key, value in self.parameters.items()])
        if params:
            params = f" params: {params}"
        return f"M{self.name} {self.top_node} {self.bottom_node} {self.control_node} 0 NMOSSW L={self.parameters.get('L', 1e-6)} W={self.parameters.get('W', 1e-6)}\n"

    def subcircuit(self) -> str:
        """Build the SPICE model definition for this NMOS switch.

        Returns:
            An ``NMOSSW`` MOS model using configured or default threshold,
            transconductance, and channel-length modulation values.
        """
        return ".model NMOSSW NMOS(VTO={} KP={} LAMBDA={})\n\n".format(
            self.parameters.get("Vt", 0.5),
            self.parameters.get("KP", 1e6),
            self.parameters.get("LAMBDA", 0),
        )

    def component_netlist(self) -> str:
        """Build the NMOS-switch fragment used inside a switched component.

        Returns:
            A fixed-name NMOS transistor instance with configured dimensions.
        """
        return f"M_switch {self.top_node} {self.bottom_node} {self.control_node} 0 NMOSSW L={self.parameters.get('L', 1e-6)} W={self.parameters.get('W', 1e-6)}\n"
