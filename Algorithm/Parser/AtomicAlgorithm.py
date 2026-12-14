"""Parser for algorithm configurations in the ATOMIC format."""

import numpy as np
import pathlib
import json
from Algorithm.MicroOperations.RESET import RESET
from Algorithm.MicroOperations.IMPLY import IMPLY
from Algorithm.Algorithm import Algorithm


class AtomicAlgorithm(Algorithm):
    """Load an ATOMIC-format algorithm configuration and instruction sequence.

    The configuration identifies the memristors, inputs, outputs, and external
    algorithm instruction file. Instruction lines beginning with ``F`` become
    RESET operations, while lines beginning with ``I`` become IMPLY operations.
    """

    def __init__(self, atomic_conf_path: pathlib.Path | str) -> None:
        """Initialize and load an ATOMIC algorithm from a configuration file.

        Args:
            atomic_conf_path: Path to the ATOMIC JSON configuration file.

        Raises:
            ValueError: If the configuration or referenced instruction file is invalid.
            FileNotFoundError: If the configuration file cannot be opened.
            json.JSONDecodeError: If the configuration is not valid JSON.
            
        Returns:
            None. This method populates the instance's algorithm metadata, crossbar
            shape, input/output mappings, initial state, and instructions.
        """
        super().__init__()
        self.from_atomic(atomic_conf_path)

    def from_atomic(self, atomic_conf_path: pathlib.Path | str) -> None:
        """Parse an ATOMIC configuration and populate this algorithm.

        Args:
            atomic_conf_path: Path to the ATOMIC JSON configuration file.

        Raises:
            ValueError: If the algorithm key or referenced instruction file is missing.
            KeyError: If required configuration fields are absent.
            json.JSONDecodeError: If the configuration is not valid JSON.

        Returns:
            None. This method updates the instance's algorithm metadata, crossbar
            shape, input/output mappings, initial state, and instructions.
        """
        # Example of atomic config:
        # {
        #     "topology": "Serial",
        #     "algorithm": "exact_seiler.txt",
        #     "memristors": ["a", "b", "c", "w1", "w2", "w3"],
        #     "inputs": ["a", "b", "c"],
        #     "work": ["w1", "w2", "w3"],
        #     "outputs": ["a", "b", "c"],
        #     "switches": ["a_sw", "b_sw", "c_sw", "w1_sw", "w2_sw", "w3_sw"],
        #     "steps": 20,
        #     "output_states": {"a":    [0, 0, 0, 0, 1, 1, 1, 1],
        #                         "sum":  [0, 1, 1, 0, 1, 0, 0, 1],
        #                         "cout": [0, 0, 0, 1, 0, 1, 1, 1]}
        # }

        with open(atomic_conf_path, "r") as f:
            atomic_config = json.load(f)

        if not atomic_config.get("algorithm", None):
            raise ValueError(
                f"Atomic config must contain 'algorithm' key with the path to the algorithm instructions file."
            )

        algorithm_path = pathlib.Path(atomic_conf_path).parent / atomic_config["algorithm"]
        if not algorithm_path.exists():
            raise ValueError(f"Algorithm instructions file {algorithm_path} does not exist.")

        with open(algorithm_path, "r") as f:
            atomic_instructions = f.read()

        self.desc = atomic_config["algorithm"].split(".")[0]
        self.name = self.desc  # Use algorithm filename (without extension) as name

        self.source = "ATOMIC Format Testinput (https://doi.org/10.1109/SMACD65553.2025.11092103)"

        self.inputs = {input: (0, atomic_config["memristors"].index(input)) for input in atomic_config["inputs"]}
        self.outputs = {
            f"out{idx}": (0, atomic_config["memristors"].index(output))
            for idx, output in enumerate(atomic_config["outputs"])
        }

        self.shape = (1, len(atomic_config["memristors"]))

        # input map has "x" for every input column, rest is initialised to 0.
        # For example, if there are 3 inputs and 6 memristors, then input map is:
        # [("x", "x", "x", 0, 0, 0)]
        self.init_map = np.array(
            [["x" if memristor in atomic_config["inputs"] else 0 for memristor in atomic_config["memristors"]]]
        )
        self.output_idx = np.array(
            [[0, atomic_config["memristors"].index(output)] for output in atomic_config["outputs"]]
        )

        # Example of atomic_instructions:
        # F3,4,5  # False(w1,w2, w3)
        # I0,3    # w1 = ~a
        # I1,4    # w2 = ~b
        # I3,1    # b' = ~a -> b = X
        # I0,4    # w2' = a -> ~b = Y
        # F3      # False(w1)
        # I2,3    # w1' = ~c
        # I4,2    # c' = w2' -> ~c = Z
        # I1,5    # w3' = ~X
        # I4,5    # w3'' = Y -> ~X
        # I5,3    # w1'' = (Y -> ~X) -> ~c = H
        # F5      # w3 = 0
        # I2,5    # w3' = ~Z
        # I1,5    # w3'' = X -> ~Z = F
        # I1,2    # c' = X -> Z = G
        # F1      # b = 0
        # I3,1    # b' = ~H
        # I2,1    # b'' = F -> ~H = SUM
        # F2      # c = 0
        # I5,2    # ~F

        # Parse atomic_instructions and convert to list of MicroInstructions
        # Everything after # is a comment and should be ignored
        # Instructions are of the form:
        # - F3,4,5  # False(w1,w2, w3) --> RESET instruction in columns 3, 4, and 5 in all rows
        # - I0,3    # w1 = ~a --> NOT instruction in column 3 with input from column 0 in all rows
        # - F can have any number of columns, I has exactly 2 columns
        self.instructions = []
        for line in atomic_instructions.splitlines():
            line = line.split("#")[0].strip()  # Remove comments and whitespace
            if not line:
                continue  # Skip empty lines
            parts = line.split()
            if parts[0].startswith("F"):
                cols = [int(col.strip()) for col in parts[0][1:].split(",")]
                self.instructions.append(RESET(cols, rows=[0]))
            elif parts[0].startswith("I"):
                input_col, output_col = [int(col.strip()) for col in parts[0][1:].split(",")]
                self.instructions.append(IMPLY([input_col, output_col], rows=[0]))
