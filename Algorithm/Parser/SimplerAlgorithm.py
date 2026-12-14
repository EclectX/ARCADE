"""Parser for algorithm configurations in the SIMPLER JSON format."""

import numpy as np
import pathlib
import json
from Algorithm.MicroOperations.SET import SET
from Algorithm.MicroOperations.MAGIC_NOT import MAGIC_NOT
from Algorithm.MicroOperations.MAGIC_NOR2 import MAGIC_NOR2
from Algorithm.Algorithm import Algorithm


class SimplerAlgorithm(Algorithm):
    """Load a SIMPLER-format algorithm configuration and execution sequence.

    The configuration defines benchmark metadata, crossbar size, named inputs
    and outputs and operations used by the execution
    sequence.
    """

    def __init__(self, simpler_algorithm_path: pathlib.Path | str) -> None:
        """Initialize and load a SIMPLER algorithm from a JSON file.

        Args:
            simpler_algorithm_path: Path to the SIMPLER JSON configuration file.
        """
        super().__init__()
        self.from_simpler(simpler_algorithm_path)

    def from_simpler(self, simpler_algorithm_path: pathlib.Path | str) -> None:
        """Parse a SIMPLER configuration and populate this algorithm.

        Args:
            simpler_algorithm_path: Path to the SIMPLER JSON configuration file.

        Raises:
            FileNotFoundError: If the configuration file cannot be opened.
            json.JSONDecodeError: If the configuration is not valid JSON.
            KeyError: If a required configuration field is missing.
            ValueError: If a named input, output, or execution operation cannot
                be parsed.

        Returns:
            None. This method updates the instance with benchmark metadata,
            crossbar configuration, input and output mappings, initial state,
            and execution instructions.
        """

        with open(simpler_algorithm_path, "r") as f:
            simpler_algorithm = json.load(f)
        # Example of simpler_algorithm:
        # {
        #     "Benchmark": "half_adder_1bit_5",
        #     "Row size": 5,
        #     "Number of Gates": 5,
        #     "Inputs": "{A(0),B(1)}",
        #     "Outputs": "{S(4),Cout(2)}",
        #     "Number of Inputs": 2,
        #     "Number of outputs": 2,
        #     "Total cycles": 6,
        #     "Reuse cycles": 1,
        #     "Execution sequence": {
        #         "T0": "Initialization(Ron){'INIT_CYCLE(2)','INIT_CYCLE(3)','INIT_CYCLE(4)'}",
        #         "T1": "n4(4)=inv1{A(0)}",
        #         "T2": "n5(3)=inv1{B(1)}",
        #         "T3": "Cout(2)=nor2{n5(3),n4(4)}",
        #         "T4": "Initialization(Ron){n4(4),n5(3)}",
        #         "T5": "n7(3)=nor2{B(1),A(0)}",
        #         "T6": "S(4)=nor2{n7(3),Cout(2)}"
        #     }
        # }

        self.desc = simpler_algorithm["Benchmark"]
        self.name = self.desc  # Use benchmark name as name

        self.source = "SIMPLER Format Testinput (https://doi.org/10.1109/TCAD.2019.2931188)"

        # Identify indices of input and output columns from "Inputs": "{A(0),B(1)}" and "Outputs": "{S(4),Cout(2)}"
        # where A(0) means input A is at column 0, and B(1) means input B is at column 1
        inputs = []
        for input in simpler_algorithm["Inputs"].strip("{}").split(","):
            name, col = input.strip().split("(")
            col = int(col.strip(")"))
            inputs.append(col)
            self.inputs[name] = (0, col)

        outputs = []
        for output in simpler_algorithm["Outputs"].strip("{}").split(","):
            name, col = output.strip().split("(")
            col = int(col.strip(")"))
            outputs.append(col)
            self.outputs[name] = (0, col)

        # input map has "x" for every input column, rest is initialised to 0.
        # the crossbar shape is n_rows x row_size, where row_size is given by "Row size" in simpler_algorithm
        row_size = simpler_algorithm["Row size"]
        self.shape = (1, row_size)
        self.init_map = np.array([["x" if col in inputs else 0 for col in range(row_size)]])

        # output_idx is a 2D array which holds the coordinates of the output memristors in the crossbar.
        self.output_idx = np.array([[0, output] for output in outputs])

        # Algorithm instructions are defined in "Execution sequence" are either
        # - Initialization(Ron){'INIT_CYCLE(2)'} --> SET instruction in column 2 in all rows
        # or Initialization(Ron){n4(4),n5(3)} --> SET instruction in columns 4 and 3 in all rows
        # - n4(4)=inv1{A(0)} --> NOT instruction in column 4 with input from column 0 in all rows
        # - Cout(2)=nor2{n5(3),n4(4)} --> NOR instruction in column 2 with inputs from columns 3 and 4 in all rows
        self.instructions = []
        for _, instruction in simpler_algorithm["Execution sequence"].items():
            if instruction.startswith("Initialization"):
                # Remove ' from instruction as it is only used with INIT_CYCLE
                instruction = instruction.replace("'", "")
                # Extract columns from the instruction
                cols = instruction[instruction.find("{") + 1 : instruction.find("}")].split(",")
                cols = [int(col.strip().split("(")[1].strip(")")) for col in cols]
                self.instructions.append(SET(cols, rows=[0]))
            else:
                # Extract output column and input columns from the instruction
                output_col = int(instruction.split("=")[0].strip().split("(")[1].strip(")"))
                input_cols = instruction[instruction.find("{") + 1 : instruction.find("}")].split(",")
                input_cols = [int(col.strip().split("(")[1].strip(")")) for col in input_cols]
                if "inv" in instruction:
                    self.instructions.append(MAGIC_NOT(input_cols[0], output_col, rows=[0]))
                elif "nor" in instruction:
                    self.instructions.append(MAGIC_NOR2(input_cols, output_col, rows=[0]))
