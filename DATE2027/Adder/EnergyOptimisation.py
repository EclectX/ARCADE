"""Feasibility-aware voltage optimization for minimizing circuit energy."""

from Algorithm.Algorithm import Algorithm
import logging as log
from Config.config import OUTPUT_DIR
from Pipeline.Pipeline import Pipeline
import numpy as np


class EnergyOptimisation:
    """Optimize selected circuit voltages to minimize simulated energy.

    Each candidate voltage vector is applied to the pipeline configuration and
    evaluated through a sweep of the supplied algorithm.
    """

    def __init__(self, config: dict, algorithm: Algorithm, optimise_voltages: list[str]):
        """Initialize an energy optimization run.

        Args:
            config: Circuit and pipeline configuration dictionary.
            algorithm: Algorithm to execute during each voltage sweep.
            optimise_voltages: Names of voltage settings to optimize.
        """
        self.config = config
        self.algorithm = algorithm
        self.optimise_voltages = optimise_voltages
        self.run_dir = OUTPUT_DIR / f"EnergyOptimisation_{algorithm.name}"
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.log_dir = self.run_dir / "logs"
        self.log_dir.mkdir(parents=True, exist_ok=True)

        self.runno = 0

    def run(self):
        """Run optimization from the currently configured voltage values.

        The starting point is the first value in ``optimise_voltages`` order.
        Optimization uses a fixed initial step size and maximum iteration count.
        """

        initial_voltages = {v: self.config["CIRCUIT"]["VOLTAGES"][v] for v in self.optimise_voltages}

        print("Initial voltages:", initial_voltages)

        self.feasibility_aware_gradient_direction_bias(
            x0=np.array(list(initial_voltages.values())), eta=0.05, delta=0.01, alpha=0.5, epsilon=1e-5, K_max=100
        )

    def evaluate_energy(self, voltages) -> tuple[float, bool]:
        """Evaluate energy for one candidate voltage vector.

        Args:
            voltages: Candidate values corresponding to ``optimise_voltages``.

        Returns:
            A tuple containing normalized energy in microjoules and whether the
            pipeline evaluation was successful. Unsuccessful sweeps return
            positive infinity as the energy.
        """
        # Update config with new voltages
        for v, val in zip(self.optimise_voltages, voltages):
            self.config["CIRCUIT"]["VOLTAGES"][v] = val

        run_dir = self.run_dir / f"EnergyOptimisation_Run{self.runno}"
        run_dir.mkdir(parents=True, exist_ok=True)

        sweep = Pipeline(self.config, output_dir=run_dir)
        sweep.run(self.algorithm)
        sweep_results = sweep.get_results()
        if sweep_results is None:
            log.error(f"Run {self.runno}: No results returned from sweep.")
            self.runno += 1
            return np.inf, False
        success = sweep_results["success"]
        energy = sweep_results["average_energy_pJ"]
        print(f"Run {self.runno}: Voltages: {voltages}, Success: {success}, Energy (pJ): {energy:.2f}")

        self.runno += 1
        # Convert to microjoules for better numerical stability in optimization
        return energy / 1e6, success

    def feasibility_aware_gradient_direction_bias(
        self, x0, eta=0.1, delta=0.01, alpha=0.5, epsilon=1e-6, K_max=500, log=True
    ):
        """Minimize energy using feasibility-aware finite-difference gradients.

        Args:
            x0: Initial numpy voltage vector.
            eta: Initial step size for boundary line search.
            delta: Initial finite-difference perturbation.
            alpha: Step-size and perturbation reduction factor.
            epsilon: Convergence threshold for the step norm.
            K_max: Maximum number of optimization iterations.
            log: Whether to record energy, step norm, gradient norm, and iterate history.

        Returns:
            A tuple containing the final voltage vector, its final energy in
            microjoules, and the optimization history dictionary.

        Raises:
            RuntimeError: If the current iterate becomes infeasible.
        """

        x_k = x0.copy()
        d = x_k.size
        k = 0

        history = {"energy": [], "step_norm": [], "grad_norm": [], "x": []}

        # ---- NEW: boundary line search ----
        def find_boundary_step(x_k, direction, eta_init):
            """Find a feasible step length near the boundary of the feasible region."""
            lam_low = 0.0
            lam_high = eta_init

            # Expand until infeasible
            while True:
                x_high = x_k + lam_high * direction
                _, success = self.evaluate_energy(x_high)

                if not success:
                    break
                lam_high *= 2.0
                if lam_high > 1e6:  # safety cap
                    return eta_init

            # Bisection
            for _ in range(30):
                lam_mid = 0.5 * (lam_low + lam_high)
                x_mid = x_k + lam_mid * direction

                _, success = self.evaluate_energy(x_mid)

                if success:
                    lam_low = lam_mid
                else:
                    lam_high = lam_mid

            return lam_low

        # ---- MAIN LOOP ----
        while k < K_max:
            eta_k = eta / (1 + 0.01 * k)
            delta_base = delta / (1 + 0.01 * k)

            E_k, success = self.evaluate_energy(x_k)
            if not success:
                raise RuntimeError("Current iterate became infeasible!")

            g = np.zeros(d)

            # ---- Gradient computation ----
            for i in range(d):
                delta_k = delta_base

                while True:
                    x_plus = x_k.copy()
                    x_minus = x_k.copy()

                    x_plus[i] += delta_k
                    x_minus[i] -= delta_k

                    E_plus, success_plus = self.evaluate_energy(x_plus)
                    E_minus, success_minus = self.evaluate_energy(x_minus)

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

            # ---- NEW STEP LOGIC ----
            direction = -g

            if np.linalg.norm(direction) < 1e-12:
                print("Gradient vanished.")
                break

            # Normalize direction (important for stable line search)
            direction = direction / np.linalg.norm(direction)

            lam_star = find_boundary_step(x_k, direction, eta_k)

            # Take slightly smaller step for safety
            lam_star *= 0.95

            x_trial = x_k + lam_star * direction
            E_trial, _ = self.evaluate_energy(x_trial)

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

        # ---- Final evaluation ----
        E_min, success_final = self.evaluate_energy(x_k)

        # ---- Convert history ----
        x_hist = np.array(history["x"])
        energy_hist = np.array(history["energy"])

        # --- Save history to files ---
        np.save(self.log_dir / "x_history.npy", x_hist)
        np.save(self.log_dir / "energy_history.npy", energy_hist)
        np.savetxt(self.log_dir / "x_history.csv", x_hist, delimiter=",")
        np.savetxt(self.log_dir / "energy_history.csv", energy_hist, delimiter=",")

        return x_k, E_min, history
