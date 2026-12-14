"""Top-level pipeline orchestration for ARCADE algorithm simulations."""

from Pipeline.ModelVarianceSweep import ModelVarianceSweep
from Pipeline.Plotting import Plotter

from Algorithm.Algorithm import Algorithm

import pathlib

from Config.config import OUTPUT_DIR


class Pipeline:
    """Run model-variation simulations and optional result plotting.

    The pipeline delegates simulation work to `ModelVarianceSweep`, optionally
    creates plots, stores aggregate results, and writes a text summary.
    """

    def __init__(self, config: dict, output_dir: pathlib.Path = OUTPUT_DIR):
        """Initialize a pipeline output location.

        Args:
            config: Circuit and simulation configuration.
            output_dir: Directory for generated netlists, traces, summaries,
                and plots.
        """
        self.config = config
        self.results = None
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def run(self, algorithm: Algorithm):
        """Execute the configured model-variation and input sweeps.

        Args:
            algorithm: Algorithm to evaluate.

        Writes:
            Aggregate results to ``results.txt`` and a JSON report through the
            model-variation sweep. Enabled plotting is written below
            ``output_dir``.
        """

        sweep = ModelVarianceSweep(self.output_dir, self.config)

        sweep.run(algorithm)

        if self.config["PLOTTING"]["enable"]:
            pl = Plotter(self.config, self.output_dir, algorithm)
            pl.run()

        self.results = sweep.get_results()

        # print results to text file
        with open(self.output_dir / "results.txt", "w") as f:
            for key, value in self.results.items():
                f.write(f"{key:<50}: {value}\n")

    def get_results(self):
        """Return the aggregate pipeline summary.

        Returns:
            The latest aggregate result dictionary, or ``None`` if `run` has
            not completed yet.
        """
        return self.results

    def print_results(self):
        """Print each aggregate pipeline result line to standard output.

        If the pipeline has not been run, a notice is printed instead.
        """
        if self.results is None:
            print("No results available. Please run the pipeline first.")
            return

        for key, value in self.results.items():
            print(f"{key:<50}: {value}")
