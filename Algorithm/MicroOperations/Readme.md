# Adding a Custom Micro-Instruction

This directory contains the built-in `MicroInstruction` implementations used by
ARCADE. The instructions are discovered automatically when the `Algorithm`
class loads the package.

This README is a reference template for adding a new operation.

## 1. Create a Python Module

Create a new file in this directory, such as
`Algorithm/MicroOperations/CUSTOM_NOR.py`.

Every operation must subclass `MicroInstruction` and define a unique
`mnemonic`.

```python
from Algorithm.MicroOperations.MicroInstruction import MicroInstruction


class CUSTOM_NOR(MicroInstruction):
    mnemonic = "CNOR"
    syntax = r"^\s*\d+\s+\d+\s+\d+\s*\[[\d,\s]+\]\s*$"

    def __init__(
        self,
        input_columns: list[int],
        output_column: int,
        rows: list[int] = [0],
        transpose=False,
    ):
        super().__init__(
            input_columns,
            [output_column],
            rows,
            transpose=transpose,
        )
        self.output_init_state = 1

    @classmethod
    def from_ilim(cls, ilim_str: str, tr: bool) -> MicroInstruction:
        parts = ilim_str.split(maxsplit=3)
        input_columns = [int(parts[0]), int(parts[1])]
        output_column = int(parts[2])
        rows = [
            int(row)
            for row in parts[3].strip("[]").replace(",", " ").split()
        ]
        return cls(input_columns, output_column, rows, transpose=tr)

    def logic(
        self,
        input_values: list[int],
        output_values: list[int],
    ):
        input_new = input_values
        if output_values[0] == 1:
            output_new = [
                int(not (input_values[0] or input_values[1]))
            ]
        else:
            output_new = [output_values[0]]
        return [input_new], [output_new]

    def get_voltages(self, op_config):
        voltages = super().get_voltages(op_config)
        voltages[f"{self.col_prefix}_{self.input_columns[0]}"] = (
            self.sign * op_config["V_CUSTOM_NOR"]
        )
        voltages[f"{self.col_prefix}_{self.input_columns[1]}"] = (
            self.sign * op_config["V_CUSTOM_NOR"]
        )
        voltages[f"{self.col_prefix}_{self.output_columns[0]}"] = (
            op_config["V_GND"]
        )
        return voltages

    def get_iso_voltage(self, op_config):
        return (
            self.sign
            * op_config["V_CUSTOM_NOR"]
            * op_config["V_ISO_FACTOR"]
        )
```

## Required Class Data

| Member | Purpose |
|---|---|
| `mnemonic` | Unique ILIM name used to identify the operation, such as `CNOR`. |
| `syntax` | Regular expression validated against the text after the mnemonic. |
| `__init__` | Converts operation arguments into base crossbar fields. |
| `from_ilim` | Parses the operation arguments from ILIM text. |
| `logic` | Calculates the operation's logical result. |
| `get_voltages` | Builds the operation-specific SPICE voltage configuration. |
| `get_iso_voltage` | Returns the operation isolation voltage. |

## Automatic Registration

`MicroInstruction.__init_subclass__` automatically registers every subclass:

```python
MicroInstruction.registry["CNOR"] = CUSTOM_NOR
```

Registration occurs when the module is imported. `Algorithm.__init__` discovers
and imports all Python modules in `MicroOperations`, so a new `.py` file is
normally loaded automatically.

The mnemonic must be unique and non-empty. Duplicate or missing mnemonics raise
`ValueError`.

## ILIM Syntax

The ILIM parser separates the mnemonic from the remaining arguments before
calling `check_syntax` and `from_ilim`:

```text
CNOR 0 1 2 [0]
```

For this example:

- `0` and `1` are input columns.
- `2` is the output column.
- `[0]` contains the selected row or slice indices.
- `.T` is added for a transposed instruction: `CNOR.T 0 1 2 [0]`

The `syntax` expression should describe only the argument text, not the
mnemonic. Keep bracketed row parsing in `from_ilim` consistent with the syntax
expression.

The base `to_ilim` implementation can be used for normal operations with input
columns, optional output columns, and rows. Override `to_ilim` only when the
operation has a custom text format, such as SET and RESET.

## Constructor Fields

Call `super().__init__` with:

```python
super().__init__(
    input_columns,
    output_columns,
    rows,
    transpose=transpose,
)
```

- `input_columns`: columns read or modified by the operation.
- `output_columns`: output or destination columns.
- `rows`: selected rows or slices.
- `transpose`: swaps column and row prefixes and reverses `sign`.

Set these optional fields when appropriate:

```python
self.output_init_state = 1
self.is_bipolar = True
```

- `output_init_state` defines the initial output state expected by `logic`.
- `is_bipolar` indicates that the operation applies voltages to both rows and
  columns.

## Implementing `logic`

`logic` receives:

- `input_values`: current values for `input_columns`.
- `output_values`: current values for `output_columns`.

It must return two lists:

```python
return updated_input_values, updated_output_values
```

Both lists must contain integer values. Leave inputs unchanged unless the
operation modifies them. A no-output operation returns `[]` for updated outputs.

Existing operations commonly change the output state only when `output_values[0] == self.output_init_state`, because some operations require correctly initialized outputs.

Example:

```python
def logic(self, input_values, output_values):
    input_new = input_values
    output_new = (
        [int(not (input_values[0] or input_values[1]))]
        if output_values[0] == 1
        else [output_values[0]]
    )
    return [input_new], [output_new]
```

## Implementing Voltages

Start `get_voltages` with the common configuration:

```python
voltages = super().get_voltages(op_config)
```

This adds enable voltages for input and output columns and enables the selected
memory locations. Add operation-specific keys afterward.

Column controls use:

```text
c_<column>_en
c_<column>
r_<row>_en
r_<row>
```

For a transposed operation, `col_prefix` and `row_prefix` are swapped by the
base class, and `sign` becomes `-1`.

`op_config` keys are configuration-defined voltage constants. Add a required
voltage key to the relevant circuit configuration before using the instruction.

```python
def get_voltages(self, op_config):
    voltages = super().get_voltages(op_config)
    voltages[f"{self.col_prefix}_{self.input_columns[0]}"] = (
        self.sign * op_config["V_CUSTOM_NOR"]
    )
    return voltages
```

`get_iso_voltage` should use the operation voltage and isolation factor:

```python
def get_iso_voltage(self, op_config):
    return (
        self.sign
        * op_config["V_CUSTOM_NOR"]
        * op_config["V_ISO_FACTOR"]
    )
```

## Using the Instruction

Once the module exists and is loaded, it is available in ILIM files:

```text
CNOR 0 1 2 [0]
```

It can also be constructed directly:

```python
instruction = CUSTOM_NOR([0, 1], 2, rows=[0])
```

Run an ILIM parser through `IlimAlgorithm` or construct the operation directly
from Python. Unknown mnemonics are rejected unless the subclass module has been
imported and registered.