"""Ideal SPICE voltage-controlled switch implementation."""

from Components.AbstractSwitch import AbstractSwitch


class IdealSwitch(AbstractSwitch):
    """Represent an ideal voltage-controlled switch.

    The switch uses an SPICE ``SW`` model whose on resistance, off resistance,
    and threshold voltage are configurable through instance parameters.
    """

    def netlist(self) -> str:
        """Build the SPICE instance line for this ideal switch.

        Returns:
            A voltage-controlled switch instance with top, bottom, control,
            and optional instance parameters.
        """
        params = ", ".join([f"{key}={value}" for key, value in self.parameters.items()])
        if params:
            params = f" params: {params}"
        return f"S{self.name} {self.top_node} {self.bottom_node} {self.control_node} 0 SW{params}\n"

    def subcircuit(self) -> str:
        """Build the SPICE model definition for this ideal switch.

        Returns:
            An ``SW`` model definition using configured or default on
            resistance, off resistance, and threshold voltage.
        """
        return ".model SW SW(Ron={} Roff={} Vt={})\n\n".format(
            self.parameters.get("Ron", 1),
            self.parameters.get("Roff", 1e6),
            self.parameters.get("Vt", 0.5)
        )

    def component_netlist(self) -> str:
        """Build the ideal-switch fragment used inside a switched component.

        Returns:
            An SPICE instance line for the fixed-name component-level switch.
        """
        return f"S_switch {self.top_node} {self.bottom_node} {self.control_node} 0 SW\n"
