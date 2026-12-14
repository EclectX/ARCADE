from Algorithm.MicroOperations.MicroInstruction import MicroInstruction
import re

class SET(MicroInstruction):
    mnemonic = "SET"
    syntax = r"^\s*\[[\d,\s]+\]\s*\[[\d,\s]+\]\s*$"  # Example syntax: SET [col1,col2,...] [slice1,slice2,...]

    def __init__(self, input_columns: list[int], rows: list[int] = [0], transpose=False):
        super().__init__(input_columns, [], rows, transpose=transpose)
        # SET applies voltages to both rows and columns
        self.is_bipolar = True

    @classmethod
    def from_ilim(cls, ilim_str: str, tr: bool) -> MicroInstruction:
        # get input columns and slices
        # SET and RESET have format: MNEMONIC [col1,col2,...] [slice1,slice2,...]
        ilim_str = ilim_str.replace("] [", "][")  # ensure proper spacing

        parts = ilim_str.split("][")

        # remove brackets, replace comma with space and split at spaces
        input_str = parts[0].strip("[]").replace(",", " ")
        row_str = parts[1].strip("[]").replace(",", " ")

        input_columns = [int(x) for x in input_str.split()]
        rows = [int(r) for r in row_str.split()]

        return cls(input_columns, rows, transpose=tr)

    def logic(self, input_values: list[int], output_values: list[int]):
        return [1 for _ in input_values], []

    def get_voltages(self, op_config):
        voltages = super().get_voltages(op_config)
        for col in self.input_columns:
            voltages[f"{self.col_prefix}_{col}"] = self.sign * op_config["V_SET"]
        for row in self.rows:
            voltages[f"{self.row_prefix}_{row}_en"] = op_config["V_ENABLE"]
            voltages[f"{self.row_prefix}_{row}"] = op_config["V_GND"]
        return voltages

    def get_iso_voltage(self, op_config):
        return op_config["V_SET"] * op_config["V_ISO_FACTOR"]
