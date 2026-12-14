from Algorithm.MicroOperations.MicroInstruction import MicroInstruction


class MAGIC_NOR3(MicroInstruction):
    mnemonic = "MNOR3"
    syntax = r"^\s*\d+\s+\d+\s+\d+\s+\d+\s*\[[\d,\s]+\]\s*$" # MNEMONIC col_in1 col_in2 col_in3 col_out [slice1,slice2,...]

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
        input_columns = [
            int(ilim_str.split()[0]),
            int(ilim_str.split()[1]),
            int(ilim_str.split()[2]),
        ]
        output_column = int(ilim_str.split()[3])
        rest = ilim_str.split(maxsplit=4)[4]  # Get the part of the string containing rows
        rows = [int(r) for r in rest.strip("[]").replace(",", " ").split()]
        return cls(input_columns, output_column, rows, transpose=tr)

    def logic(self, input_values: list[int], output_values: list[int]):
        # if output is 1, logic is NOR, else output is unchanged
        input_new = input_values
        output_new = (
            [int(not (input_values[0] or input_values[1] or input_values[2]))]
            if output_values[0] == 1
            else [output_values[0]]
        )
        return [input_new], [output_new]

    def get_voltages(self, op_config):
        voltages = super().get_voltages(op_config)
        voltages[f"{self.col_prefix}_{self.input_columns[0]}"] = self.sign * op_config["V_MAGIC_NOR"]
        voltages[f"{self.col_prefix}_{self.input_columns[1]}"] = self.sign * op_config["V_MAGIC_NOR"]
        voltages[f"{self.col_prefix}_{self.input_columns[2]}"] = self.sign * op_config["V_MAGIC_NOR"]
        voltages[f"{self.col_prefix}_{self.output_columns[0]}"] = self.sign * op_config["V_GND"]
        return voltages

    def get_iso_voltage(self, op_config):
        return self.sign * op_config["V_MAGIC_NOR"] * op_config["V_ISO_FACTOR"]
