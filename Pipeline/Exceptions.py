
# Simulation Failed Exception
class SimFailedException(Exception):
    def __init__(self, message="Simulation failed due to an error or timed out."):
        self.message = message
        super().__init__(self.message)

