"""Parser for algorithm configurations in ILIM text format."""

import numpy as np
import pathlib
import re

from Algorithm.Algorithm import Algorithm
from Algorithm.MicroOperations.MicroInstruction import MicroInstruction


class IlimAlgorithm(Algorithm):
    """Load an algorithm from an ILIM text file.

    An ILIM file contains metadata fields and a sequence of registered
    micro-instructions. The parser populates crossbar shape, input and output
    mappings, initial state, and instruction instances.
    """

    def __init__(self, ilim_path: pathlib.Path | str) -> None:
        """Initialize and load an ILIM algorithm from a text file.

        Args:
            ilim_path: Path to the ILIM file.
        """
        super().__init__()
        self.from_ilim(ilim_path)

    def from_ilim(self, ilim_path: pathlib.Path | str) -> None:
        """Parse an ILIM file and populate this algorithm.

        Args:
            ilim_path: Path to the ILIM file.

        Raises:
            FileNotFoundError: If the ILIM file cannot be opened.
            ValueError: If the file separator, crossbar size, or an instruction is invalid.

        Returns:
            None. This method updates the instance with parsed metadata,
            crossbar configuration, initial state, and instructions.
        """
        with open(ilim_path, "r") as f:
            ilim = f.read()

        # Example of ILIM format:
        # // Metadata
        # Name={seiler_ccmcc}
        # Description={seiler_ccmcc}
        # Source={https://doi.org/10.1109/CCMCC67628.2025.11380459}
        # Cycles={18}
        # Crossbar_size={(1, 6)}
        # Inputs={a=(0,0), b=(0,1), c=(0,2)}
        # Outputs={sum=(0,0), cout=(0,2)}
        # Init={[[x, x, x, 0, 0, 0]]}

        # // Algorithm Description
        # RESET [3, 4, 5] [0]
        # IMP 0 5  [0]
        # IMP 1 4  [0]
        # IMP 5 1  [0]
        # IMP 0 4  [0]
        # IMP 4 3  [0]
        # IMP 1 3  [0]
        # RESET [0, 1, 5] [0]
        # IMP 3 0  [0]
        # IMP 2 5  [0]
        # IMP 5 0  [0]
        # IMP 2 3  [0]
        # IMP 3 1  [0]
        # IMP 0 1  [0]
        # RESET [0, 2] [0]
        # IMP 1 0  [0]
        # IMP 4 2  [0]
        # IMP 3 2  [0]

        metadata, instructions = ilim.split("// Algorithm Description")

        # remove comments and empty lines from metadata and instructions
        metadata = "\n".join(
            line for line in metadata.splitlines() if line.strip() and not line.strip().startswith("//")
        )
        instructions = "\n".join(
            line for line in instructions.splitlines() if line.strip() and not line.strip().startswith("//")
        )

        # remove comments at end of lines in metadata and instructions
        metadata = "\n".join(line.split("}//")[0] for line in metadata.splitlines() if line.strip())
        instructions = "\n".join(line.split("//")[0] for line in instructions.splitlines() if line.strip())

        for line in metadata.splitlines():
            if line.startswith("Name="):
                self.name = line.split("=", 1)[1].strip("{} \n")
            elif line.startswith("Description="):
                self.desc = line.split("=", 1)[1].strip("{} \n")
            elif line.startswith("Source="):
                self.source = line.split("=", 1)[1].strip("{} \n")
            elif line.startswith("Inputs="):
                inputs_str = line.split("=", 1)[1].strip("{} \n")
                if inputs_str:
                    inputs_str = inputs_str.replace(" ", "")
                    # Match groups of the form name=(row,col) using regex. Name can have any character except =, and row and col are integers
                    matches = re.findall(r"([^=,]+)=\((\d+),(\d+)\)", inputs_str)
                    for name, row, col in matches:
                        self.inputs[name] = (int(row), int(col))
            elif line.startswith("Outputs="):
                outputs_str = line.split("=", 1)[1].strip("{} \n")
                if outputs_str:
                    outputs_str = outputs_str.replace(" ", "")
                    # Match groups of the form name=(row,col) using regex. Name can have any character except =, and row and col are integers
                    matches = re.findall(r"([^=,]+)=\((\d+),(\d+)\)", outputs_str)
                    for name, row, col in matches:
                        self.outputs[name] = (int(row), int(col))
            elif line.startswith("Crossbar_size="):
                crossbar_size_str = line.split("=", 1)[1].strip("{} \n")
                shape_parts = [int(x) for x in crossbar_size_str.strip("()").split(",")]
                if len(shape_parts) != 2:
                    raise ValueError(f"Crossbar_size must have exactly 2 elements, got: {shape_parts}")
                self.shape = (shape_parts[0], shape_parts[1])
            elif line.startswith("Init="):
                # Parse Init map from string. It is a 2D array represented as a string, for example: {[[x, x, x, 0, 0, 0]]}
                init_str = line.split("=", 1)[1].strip("{} \n")
                if init_str:
                    # Split the string into rows and then into individual elements
                    init_rows = [row.strip("[]").split(",") for row in init_str.split("], [")]
                    self.init_map = np.array([[cell.strip() for cell in row] for row in init_rows], dtype=object)

        # Use filename as name if name is not provided in ILIM
        if self.name is None:
            self.name = pathlib.Path(ilim_path).stem

        # set default init_map if not provided in ILIM (e.g. for older ILIM files)
        if np.asarray(self.init_map).size == 0:
            self.init_map = np.array(
                [
                    ["x" if (row, col) in self.inputs.values() else "0" for col in range(self.shape[1])]
                    for row in range(self.shape[0])
                ]
            )

        for line in instructions.splitlines():
            if not line.strip():
                continue
            instruction = self.inst_from_ilim(line)
            self.instructions.append(instruction)

        self.output_idx = np.array([[row, col] for name, (row, col) in self.outputs.items()])

    def inst_from_ilim(self, ilim_str: str) -> MicroInstruction:
        """Parse one ILIM instruction line into a micro-instruction instance.

        Args:
            ilim_str: Single ILIM instruction line containing a mnemonic and
                operation arguments.

        Raises:
            ValueError: If the instruction is empty, missing arguments, has an
                unknown mnemonic, or fails operation-specific syntax validation.

        Returns:
            The parsed MicroInstruction subclass instance.
        """

        # strip leading/trailing whitespace and newlines
        ilim_str = ilim_str.strip()

        # remove all whitespace > 1
        ilim_str = " ".join(ilim_str.split())

        # get mnemonic and rest of the string
        parts = ilim_str.split(maxsplit=1)
        mnemonic = parts[0]
        rest = parts[1] if len(parts) > 1 else ""

        if not mnemonic:
            raise ValueError("Empty ILIM instruction string")

        if not rest:
            raise ValueError(f"No arguments provided for instruction {ilim_str}")

        # check for transpose suffix
        tr = True if ".T" in mnemonic else False
        mnemonic = mnemonic.replace(".T", "")

        if mnemonic not in MicroInstruction.registry:
            raise ValueError(f"Unknown operation mnemonic: {mnemonic}")

        # Syntax checking for each instruction type
        MicroInstruction.registry[mnemonic].check_syntax(rest)

        # Call the from_ilim method of the corresponding MicroInstruction subclass
        return MicroInstruction.registry[mnemonic].from_ilim(rest, tr)
