"""Memristor device backed by a SPICE model netlist."""

from Components.Device import Device
import pathlib

MODEL_DIR = pathlib.Path(__file__).resolve().parent / "SPICE"


class Memristor(Device):
    """Represent a memristor instance using a configured SPICE model.

    Instance parameters are combined with configuration-level model parameters,
    and the model subcircuit is loaded from the Components/SPICE directory.
    """

    def __init__(
        self, name: str, config: dict, parameters: dict = {"w_init": 0}
    ) -> None:
        """Initialize a memristor and load its configured model.

        Args:
            name: SPICE instance name.
            config: Circuit configuration containing the crossbar model name
                and optional instance model parameters.
            parameters: Initial instance parameters, including initial state.

        Raises:
            FileNotFoundError: If the configured model netlist file does not exist.
            KeyError: If required crossbar configuration fields are missing.
        """
        self.name = name
        self.model_name = config["CIRCUIT"]["CROSSBAR"]["NETLIST_NAME"]
        self.model_path = MODEL_DIR / f"{self.model_name}.net"
        if not self.model_path.exists():
            raise FileNotFoundError(f"Model netlist not found: {self.model_path}")
        self.parameters = parameters
        self.config = config
        if self.config is not None:
            self.parameters.update(self.config.get("INSTANCE_MODEL_PARAMETER", {}))
        self.extra_nodes = ["state"]
        super().__init__()

    def subcircuit(self) -> str:
        """Read and return the memristor model subcircuit.

        Returns:
            The model netlist text with a trailing separator.
        """
        with open(self.model_path, "r") as f:
            return f.read() + "\n\n"

    def connect(self, nodeList: list) -> None:
        """Assign the memristor top and bottom nodes.

        Node order is reversed when the crossbar configuration places polarity
        at the bottom rather than the top.

        Args:
            nodeList: Two nodes in top-node, bottom-node order.
        """
        if self.config["CIRCUIT"]["CROSSBAR"]["POLARITY_TOP_UP"]:
            self.top_node = nodeList[0]
            self.bottom_node = nodeList[1]
        else:
            self.top_node = nodeList[1]
            self.bottom_node = nodeList[0]

    def netlist(self) -> str:
        """Build the SPICE instance line for this memristor.

        Returns:
            A SPICE subcircuit call containing state, top, bottom, model, and
            instance parameters.
        """
        params = ", ".join([f"{key}={value}" for key, value in self.parameters.items()])
        if params:
            params = f" params: {params}"
        return f"X{self.name} {self.name}_state {self.top_node} {self.bottom_node} {self.model_name}{params}\n"

    def component_netlist(self) -> str:
        """Build the memristor fragment used inside a switched component.

        Returns:
            A component SPICE subcircuit call followed by parameter definitions.
        """
        params = ", ".join([f"{key}={{{key}}}" for key in self.parameters.keys()])
        if params:
            params = f" params: {params}"
        lines = []
        lines.append(
            f"X_mem state {self.top_node} {self.bottom_node} {self.model_name} {params}\n"
        )
        for param, value in self.parameters.items():
            lines.append(f".param {param}={value}\n")
        return "".join(lines)

    def get_extra_nodes(self) -> list:
        """Return the memristor's state-node name.

        Returns:
            A list containing ``"state"``.
        """
        return self.extra_nodes

    def get_parameters(self) -> dict:
        """Return the memristor instance parameters.

        Returns:
            A mapping of parameter names to values.
        """
        return self.parameters
