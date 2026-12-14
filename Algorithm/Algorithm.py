"""Base representation and common utilities for LiM algorithms."""

import numpy as np
import pathlib
import importlib
import pkgutil
from Algorithm import MicroOperations
from .MicroOperations.MicroInstruction import MicroInstruction


def load_all_micro_operations():
    """Discover and import every module in the MicroOperations package.

    Importing each operation module registers its MicroInstruction subclass
    with the shared operation registry.
    """
    # Iterate through all modules inside the 'MicroOperations' package
    for _, module_name, _ in pkgutil.iter_modules(MicroOperations.__path__):
        if module_name != "base":
            importlib.import_module(f"Algorithm.MicroOperations.{module_name}")
            

class Algorithm:
    """Base model for a crossbar algorithm and its execution data.

    Subclasses and parsers populate the metadata, crossbar shape, initial state,
    input/output mappings, and list of micro-instructions. Micro-operation
    modules are loaded automatically when the first instance is created.

    Attributes:
        is_loaded: Whether micro-operation modules have been imported.
        name: Optional algorithm name.
        desc: Optional algorithm description.
        source: Optional source or format reference.
        instructions: Ordered micro-instructions executed by the algorithm.
        inputs: Mapping of input names to row and column coordinates.
        outputs: Mapping of output names to row and column coordinates.
        init_map: Initial crossbar memristor state.
        shape: Crossbar dimensions as (rows, columns).
        output_idx: Array of output memristor coordinates.
        truth_table: Optional expected truth table used for verification.
    """
    
    is_loaded: bool = False  # Class variable to track if micro-operations have been loaded
    
    def __init__(self):
        """Initialize an empty algorithm and load registered operations."""
        
        if not Algorithm.is_loaded:
            load_all_micro_operations()
            Algorithm.is_loaded = True
            
        self.name: str | None = None
        self.desc: str | None = None
        self.source: str | None = None
        self.instructions: list[MicroInstruction] = []
        self.inputs: dict[str, tuple[int, int]] = {}
        self.outputs: dict[str, tuple[int, int]] = {}
        # for Input Sweep and initial state of memristors,
        # "x" means input,
        # "h" means high w (~ W_INIT_ON),
        # "l" means low w (~ W_INIT_OFF),
        # 1 means initial state is exactly 1 (=W_INIT_ON),
        # and 0 means initial state is 0 (=W_INIT_OFF).
        self.init_map: np.ndarray | list[np.ndarray] = np.array([[]])
        self.shape: tuple[int, int] = (0, 0)
        # For logic verification
        self.output_idx: np.ndarray | None = None
        self.truth_table: np.ndarray | None = None

    def from_parameters(
        self,
        name: str | None,
        desc: str | None,
        source: str | None,
        instructions: list[MicroInstruction],
        shape: tuple[int, int],
        init_map: np.ndarray | None,
        inputs: dict[str, tuple[int, int]] = {},
        outputs: dict[str, tuple[int, int]] = {},
        output_idx: np.ndarray | None = None,
        truth_table: np.ndarray | None = None,
    ):
        """Populate the algorithm from explicit parameter values.

        Args:
            name: Optional algorithm name.
            desc: Optional algorithm description.
            source: Optional source or format reference.
            instructions: Ordered micro-instructions executed by the algorithm.
            shape: Crossbar dimensions as (rows, columns).
            init_map: Initial crossbar memristor state.
            inputs: Mapping of input names to row and column coordinates.
            outputs: Mapping of output names to row and column coordinates.
            output_idx: Optional array of output memristor coordinates.
            truth_table: Optional truth table used for logic verification.

        Returns:
            None. This method updates the instance in place.
        """
        self.name = name
        self.desc = desc
        self.source = source
        self.shape = shape
        self.instructions = instructions
        self.inputs = inputs
        self.outputs = outputs
        self.init_map = init_map if init_map is not None else np.array([[]])
        self.output_idx = output_idx
        self.truth_table = truth_table

    def to_ilim(self, ilim_path: pathlib.Path | str | None = None):
        """Serialize the algorithm to ILIM text.

        Args:
            ilim_path: Optional path where the ILIM text should be written.

        Raises:
            OSError: If the ILIM file cannot be written.

        Returns:
            The complete serialized ILIM text.
        """
        lines = []
        # Metadata
        lines.append(f"// Metadata\n")
        lines.append(f"Description={{{self.desc}}}\n")
        lines.append(f"Source={{{self.source}}}\n")
        lines.append(f"Cycles={{{len(self.instructions)}}}\n")
        lines.append(f"Crossbar_size={{{self.shape}}}\n")
        lines.append(f"Inputs={{{', '.join(f'{name}=({row},{col})' for name, (row, col) in self.inputs.items())}}}\n")
        lines.append(f"Outputs={{{', '.join(f'{name}=({row},{col})' for name, (row, col) in self.outputs.items())}}}\n")

        # Algorithm instructions
        lines.append(f"\n// Algorithm Description\n")
        for instr in self.instructions:
            lines.append(f"{instr.to_ilim()}\n")

        if ilim_path is not None:
            with open(ilim_path, "w") as f:
                f.writelines(lines)
        return "".join(lines)

    def min_crossbar_size(self) -> tuple[int, int]:
        """Calculate the minimum crossbar dimensions required by instructions.

        Transposed instructions exchange their row and column requirements.

        Returns:
            A (rows, columns) tuple representing the minimum crossbar size.
        """
        max_row = 0
        max_col = 0

        for instr in self.instructions:
            rows = max(instr.rows) if instr.rows else -1
            cols = (
                max(instr.input_columns + instr.output_columns) if (instr.input_columns or instr.output_columns) else -1
            )
            if instr.tr:
                rows, cols = cols, rows  # Swap for transpose instructions
            max_row = max(max_row, rows)
            max_col = max(max_col, cols)
        return (max_row + 1, max_col + 1)

    def summary(self):
        """Print a human-readable summary of the algorithm."""
        print(f"Description: {self.desc}")
        print(f"Source: {self.source}")
        print(f"Shape: {self.shape}")
        print(f"Number of Inputs: {len(self.inputs)}")
        print(f"Inputs: {self.inputs}")
        print(f"Input Map:\n{self.init_map}")
        print(f"Number of Outputs: {len(self.outputs)}")
        print(f"Outputs: {self.outputs}")
        print(f"Number of Instructions: {len(self.instructions)}")
        types_count = {}
        for instr in self.instructions:
            instr_type = type(instr).__name__
            if instr_type not in types_count:
                types_count[instr_type] = 0
            types_count[instr_type] += 1
        print(f"Number of Instructions per type: {types_count}")

    def instructions_summary(self):
        """Print each instruction and its position in the instruction sequence."""
        for idx, instr in enumerate(self.instructions):
            print(f"Instruction {idx}: {instr}")
