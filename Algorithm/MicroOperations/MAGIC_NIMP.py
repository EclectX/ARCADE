from Algorithm.MicroOperations.MicroInstruction import MicroInstruction


class MAGIC_NIMP(MicroInstruction):
    mnemonic = "MNIMP"
    syntax = r"^\s*\d+\s+\d+\s+\d+\s+\[[\d,\s]+\]\s*$" # MNEMONIC col_in1 col_in2 col_out [slice1,slice2,...]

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
        self.output_init_state = 0
        
    @classmethod
    def from_ilim(cls, ilim_str: str, tr: bool) -> MicroInstruction:
        input_columns = [
            int(ilim_str.split()[0]),
            int(ilim_str.split()[1]),
        ]
        output_column = int(ilim_str.split()[2])
        rest = ilim_str.split(maxsplit=3)[3]  # Get the part of the string containing rows
        rows = [int(r) for r in rest.strip("[]").replace(",", " ").split()]
        return cls(input_columns, output_column, rows, transpose=tr)
    
    def logic(self, input_values: list[int], output_values: list[int]):
        # if output is 0, logic is NIMP, else output is unchanged
        # Not (a -> b) is equivalent to a AND (NOT b)
        # a = antecedent, b = consequent
        input_new = input_values
        output_new = [int(input_values[0] and not input_values[1])] if output_values[0] == 0 else [output_values[0]]
        return [input_new], [output_new]

    def get_voltages(self, op_config):
        voltages = super().get_voltages(op_config)
        voltages[f"{self.col_prefix}_{self.input_columns[0]}"] = self.sign * op_config["V_MAGIC_NIMP_ANT"]
        voltages[f"{self.col_prefix}_{self.input_columns[1]}"] = self.sign * op_config["V_MAGIC_NIMP_CONS"]
        voltages[f"{self.col_prefix}_{self.output_columns[0]}"] = self.sign * op_config["V_GND"]
        return voltages

    def get_iso_voltage(self, op_config):
        return self.sign * op_config["V_MAGIC_NIMP_ANT"] * op_config["V_ISO_FACTOR"]
