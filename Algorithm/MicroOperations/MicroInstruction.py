"""Base classes and shared behavior for micro-instruction operations."""

import re

class MicroInstruction:
    """Represent a registered micro-instruction and its crossbar configuration.

    Subclasses define an operation mnemonic and implement the operation-specific
    parsing, logic, and voltage behavior. Subclasses are added to
    :attr:`registry` automatically when their ``mnemonic`` is defined.

    Attributes:
        registry: Mapping of mnemonics to registered MicroInstruction subclasses.
        mnemonic: Mnemonic used to identify the operation.
        syntax: Regular expression describing valid ILIM syntax for the operation.
    """

    registry: dict[str, type["MicroInstruction"]] = {}
    mnemonic: str = "MicroInstruction"
    syntax: str = ""

    def __init_subclass__(cls, **kwargs):
        """Initialize and register a MicroInstruction subclass.

        Args:
            **kwargs: Keyword arguments forwarded to the base class initializer.

        Raises:
            ValueError: If the subclass has no mnemonic or duplicates a
                registered mnemonic.
        """
        super().__init_subclass__(**kwargs)

        if not getattr(cls, "mnemonic", None):
            raise ValueError(f"Subclass {cls.__name__} must define an 'mnemonic' attribute.")

        if cls.mnemonic in MicroInstruction.registry:
            raise ValueError(
                f"Identifier '{cls.mnemonic}' is already registered for {MicroInstruction.registry[cls.mnemonic].__name__}."
            )

        MicroInstruction.registry[cls.mnemonic] = cls

    @classmethod
    def get_mnemonic(cls) -> str:
        """Return the mnemonic associated with this operation class.

        Returns:
            The operation mnemonic.
        """
        return cls.mnemonic

    def __init__(
        self,
        input_columns: list[int],
        output_columns: list[int] = [],
        rows: list[int] = [0],
        transpose=False,
    ):
        """Initialize a micro-instruction instance.

        Args:
            input_columns: Crossbar input column indices.
            output_columns: Crossbar output column indices.
            rows: Crossbar row or slice indices used by the operation.
            transpose: Whether the operation uses transposed row and column roles.
        """
        # self.operation = operation
        self.input_columns = input_columns
        self.output_columns = output_columns
        self.rows = rows

        self.tr = transpose
        self.sign = -1 if self.tr else 1

        self.is_bipolar = False

        self.output_init_state = None

        self.col_prefix = "c"
        self.row_prefix = "r"

        if self.tr:
            self.col_prefix = "r"
            self.row_prefix = "c"

        self.syntax = ""

    def __repr__(self):
        """Return an unambiguous representation of the instruction."""
        return (
            f"{self.mnemonic}{'.T' if self.tr else ''} {self.input_columns} -> {self.output_columns} slices={self.rows}"
        )

    def __str__(self):
        """Return the instruction's mnemonic and crossbar configuration."""
        return self.__repr__()

    def to_ilim(self):
        """Serialize the instruction to ILIM text.

        SET and RESET instructions use a bracketed row and column list format;
        all other operations use their inputs and optional output column followed
        by a bracketed row or slice list.

        Returns:
            The ILIM representation of this instruction.
        """
        mnemonic = self.mnemonic
        mnemonic += ".T" if self.tr else ""
        inputs = []
        if self.mnemonic in ["SET", "RSET"]:
            inputs.append(f"[{', '.join(map(str, self.input_columns))}]")
            output = ""
        else:
            inputs.extend([f"{col}" for col in self.input_columns])
            output = f"{self.output_columns[0]}" if len(self.output_columns) > 0 else ""

        s = f"[{', '.join(map(str, self.rows))}]" if self.rows else "[]"
        output_suffix = f" {output}" if output else ""
        return f"{mnemonic} {' '.join(inputs)}{output_suffix} {s}"

    @classmethod
    def from_ilim(cls, ilim_str: str, tr: bool) -> MicroInstruction:
        """Parse an ILIM instruction into an operation instance.

        Args:
            ilim_str: ILIM text for the operation.
            tr: Whether the operation is transposed.

        Raises:
            NotImplementedError: Always raised by the base implementation.

        Returns:
            A parsed MicroInstruction subclass instance.
        """
        raise NotImplementedError(f"Parsing from ILIM not implemented for {cls.mnemonic}")

    @classmethod
    def check_syntax(cls, ilim_str: str) -> None:
        """Validate ILIM text against the subclass syntax pattern.

        Args:
            ilim_str: ILIM text to validate.

        Raises:
            NotImplementedError: If the subclass does not define a syntax pattern.
            ValueError: If the text does not match the operation syntax.
        """
        if not cls.syntax:
            raise NotImplementedError(f"Syntax checking not implemented for {cls.mnemonic}")
        if not re.match(cls.syntax, ilim_str):
            raise ValueError(f"Invalid syntax for {cls.mnemonic}: {ilim_str}")

    def logic(self, input_values: list[int], output_values: list[int]):
        """Apply the operation's logical behavior to input and output values.

        Subclasses must override this method.

        Args:
            input_values: Current values of the input columns.
            output_values: Current values of the output columns.

        Raises:
            NotImplementedError: Always raised by the base implementation.

        Returns:
            The updated input and output values, in that order.
        """
        # Implement the logic for each operation here. This is a placeholder and should be overridden in subclasses if needed.
        raise NotImplementedError(f"Logic for operation {self.mnemonic} not implemented yet")

    def get_voltages(self, op_config):
        """Build the common driver and memory-enable voltage configuration.

        Args:
            op_config: Operation configuration containing voltage constants.

        Returns:
            A mapping from voltage-control names to configured values.
        """
        voltages = {}
        # Driver enable
        for col in self.input_columns + self.output_columns:
            voltages[f"{self.col_prefix}_{col}_en"] = op_config["V_ENABLE"]

        # Mem Enable
        for col in self.input_columns + self.output_columns:
            for row in self.rows:
                if not self.tr:
                    voltages[f"m_{row}_{col}"] = op_config["V_ENABLE"]
                else:
                    voltages[f"m_{col}_{row}"] = op_config["V_ENABLE"]
        return voltages

    def get_iso_voltage(self, op_config):
        """Return the operation-specific isolation voltage.

        Args:
            op_config: Operation configuration containing voltage constants.

        Raises:
            NotImplementedError: Always raised unless overridden by a subclass.

        Returns:
            The isolation voltage for this operation.
        """
        raise NotImplementedError(f"No ISO voltage defined for operation {self.mnemonic}")
