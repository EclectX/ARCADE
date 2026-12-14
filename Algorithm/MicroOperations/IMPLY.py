from Algorithm.MicroOperations.MicroInstruction import MicroInstruction


class IMPLY(MicroInstruction):
    mnemonic = "IMPL"
    syntax = r"^\s*\d+\s+\d+\s*\[[\d,\s]+\]\s*$" # MNEMONIC col_in1 col_in2 [slice1,slice2,...]

    def __init__(self, input_columns: list[int], rows: list[int] = [0], transpose=False):
        super().__init__(input_columns, [], rows, transpose=transpose)

    @classmethod
    def from_ilim(cls, ilim_str: str, tr: bool) -> MicroInstruction:
        input_columns = [int(ilim_str.split()[0]), int(ilim_str.split()[1])]
        rest = ilim_str.split(maxsplit=2)[2]  # Get the part of the string containing rows
        rows = [int(r) for r in rest.strip("[]").replace(",", " ").split()]
        return cls(input_columns, rows, transpose=tr)

    def logic(self, input_values: list[int], output_values: list[int]):
        # a -> b is equivalent to !a OR b
        # a = antecedent, b = consequent
        input_new = [input_values[0], int((not input_values[0]) or input_values[1])]
        output_new = []
        return [input_new], [output_new]

    def get_voltages(self, op_config):
        voltages = super().get_voltages(op_config)
        voltages[f"{self.col_prefix}_{self.input_columns[0]}"] = self.sign * op_config["V_IMPLY_COND"]
        voltages[f"{self.col_prefix}_{self.input_columns[1]}"] = self.sign * op_config["V_IMPLY_SET"]
        for row in self.rows:
            voltages[f"res_{self.row_prefix}{row}_en"] = op_config["V_ENABLE"]
            voltages[f"res_{self.row_prefix}{row}_v"] = op_config["V_GND"]
        return voltages

    def get_iso_voltage(self, op_config):
        return self.sign * op_config["V_IMPLY_SET"] * op_config["V_ISO_FACTOR"]
