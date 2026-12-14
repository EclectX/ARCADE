"""Feasibility-aware voltage optimization for maximizing circuit quality."""

from Algorithm.Algorithm import Algorithm
import logging as log
from Config.config import OUTPUT_DIR
from Pipeline.Pipeline import Pipeline
import numpy as np

class QualityOptimisation:
    """Optimize selected circuit voltages to maximize simulated quality.

    Each candidate voltage vector is applied to the pipeline configuration and
    evaluated through a sweep of the supplied algorithm.
    """

    def __init__(self, config: dict, algorithm: Algorithm, optimise_voltages: list[str]):
        """Initialize a quality optimization run.

        Args:
            config: Circuit and pipeline configuration dictionary.
            algorithm: Algorithm to execute during each voltage sweep.
            optimise_voltages: Names of voltage settings to optimize.
        """
        self.config = config
        self.algorithm = algorithm
        self.optimise_voltages = optimise_voltages

        self.run_dir = OUTPUT_DIR / f"QualityOptimisation_{algorithm.name}"
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.log_dir = self.run_dir / "logs"
        self.log_dir.mkdir(parents=True, exist_ok=True)

        self.runno = 0

    def run(self):
        """Run quality optimization from the currently configured voltages."""

        initial_voltages = {v: self.config["CIRCUIT"]["VOLTAGES"][v] for v in self.optimise_voltages}

        print("Initial voltages:", initial_voltages)

        self.feasibility_aware_gradient_monotone(
            x0=np.array(list(initial_voltages.values())), eta=0.05, delta=0.01, alpha=0.5, epsilon=1e-5, K_max=100
        )

    def evaluate_quality(self, voltages) -> tuple[float, bool]:
        """Evaluate quality for one candidate voltage vector.

        Args:
            voltages: Candidate values corresponding to ``optimise_voltages``.

        Returns:
            A tuple containing mean total quality and whether the pipeline
            evaluation was successful. Unsuccessful sweeps return zero
            as their quality value.
        """
        # Update config with new voltages
        for v, val in zip(self.optimise_voltages, voltages):
            self.config["CIRCUIT"]["VOLTAGES"][v] = val

        run_dir = self.run_dir / f"QualityOptimisation_Run{self.runno}"
        run_dir.mkdir(parents=True, exist_ok=True)

        sweep = Pipeline(self.config, output_dir=run_dir)
        sweep.run(self.algorithm)
        sweep_results = sweep.get_results()
        if sweep_results is None:
            log.error(f"Run {self.runno}: No results returned from sweep.")
            self.runno += 1
            return 0, False
        success = sweep_results["success"]
        quality = sweep_results["total_quality_mean"]
        print(f"Run {self.runno}: Voltages: {voltages}, Success: {success}, Quality: {quality:.5f}")

        self.runno += 1
        return quality, success

    def feasibility_aware_gradient_monotone(
        self, x0, eta=0.1, delta=0.01, alpha=0.5, epsilon=1e-6, K_max=500, log=True
    ):
        """Maximize quality using finite differences and monotone backtracking.

        Args:
            x0: Initial numpy voltage vector.
            eta: Initial step size for monotone backtracking.
            delta: Initial finite-difference perturbation.
            alpha: Step-size and perturbation reduction factor.
            epsilon: Convergence threshold for the step norm.
            K_max: Maximum number of optimization iterations.
            log: Whether to record quality, step norm, gradient norm, and
                iterate history.

        Returns:
            A tuple containing the final voltage vector, final mean quality,
            and the optimization history dictionary.

        Raises:
            RuntimeError: If the current iterate becomes infeasible.
        """

        x_k = x0.copy()
        d = x_k.size
        k = 0

        history = {"energy": [], "step_norm": [], "grad_norm": [], "x": []}

        while k < K_max:
            eta_k = eta / (1 + 0.01 * k)
            delta_base = delta / (1 + 0.01 * k)

            E_k, success = self.evaluate_quality(x_k)
            if not success:
                raise RuntimeError("Current iterate became infeasible!")

            # ---- Gradient ----
            g = np.zeros(d)

            for i in range(d):
                delta_k = delta_base

                while True:
                    x_plus = x_k.copy()
                    x_minus = x_k.copy()

                    x_plus[i] += delta_k
                    x_minus[i] -= delta_k

                    E_plus, success_plus = self.evaluate_quality(x_plus)
                    E_minus, success_minus = self.evaluate_quality(x_minus)

                    if success_plus and success_minus:
                        g[i] = (E_plus - E_minus) / (2 * delta_k)
                        break

                    if success_plus:
                        g[i] = (E_plus - E_k) / delta_k
                        break

                    if success_minus:
                        g[i] = (E_k - E_minus) / delta_k
                        break

                    delta_k *= alpha
                    if delta_k < 1e-12:
                        g[i] = 0.0
                        break

            # ---- ASCENT direction ----
            direction = g

            # normalize (important for stability)
            norm = np.linalg.norm(direction)
            if norm < 1e-12:
                print("Gradient vanished.")
                break
            direction = direction / norm

            # ---- Monotone backtracking ----
            eta_try = eta_k

            while True:
                x_trial = x_k + eta_try * direction
                E_trial, success_trial = self.evaluate_quality(x_trial)

                if success_trial and E_trial > E_k:
                    break  # ACCEPT

                eta_try *= alpha

                if eta_try < 1e-12:
                    x_trial = x_k.copy()
                    E_trial = E_k
                    break

            # ---- Logging ----
            if log:
                history["energy"].append(E_k)
                history["step_norm"].append(np.linalg.norm(x_trial - x_k))
                history["grad_norm"].append(np.linalg.norm(g))
                history["x"].append(x_k.copy())

            print(f"Iter {k}: E={E_k:.6e}, |g|={np.linalg.norm(g):.3e}, step={np.linalg.norm(x_trial - x_k):.3e}")

            # ---- Convergence ----
            if np.linalg.norm(x_trial - x_k) < epsilon:
                x_k = x_trial
                break

            x_k = x_trial
            k += 1

        # ---- Final ----
        E_final, _ = self.evaluate_quality(x_k)

        # ---- Save ----
        x_hist = np.array(history["x"])
        energy_hist = np.array(history["energy"])

        np.save(self.log_dir / "x_history.npy", x_hist)
        np.save(self.log_dir / "energy_history.npy", energy_hist)
        np.savetxt(self.log_dir / "x_history.csv", x_hist, delimiter=",")
        np.savetxt(self.log_dir / "energy_history.csv", energy_hist, delimiter=",")

        return x_k, E_final, history
