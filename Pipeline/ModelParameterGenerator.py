"""Generation of nominal and varied memristor model parameters."""

from itertools import product
import numpy as np
import logging as log

class ModelParameterGenerator:
    """Generate default, sampled, or sweeping model parameter dictionaries.

    The configured mean and standard deviation are used for parameters listed
    in ``MODEL_VARIATION_PARAMETERS``. Other model parameters remain at their
    configured mean values.
    """

    def __init__(self, config: dict):
        """Initialize the model parameter generator.

        Args:
            config: Simulation configuration containing ``MODEL_PARAMETER``,
                ``MODEL_VARIATION_PARAMETERS``, and
                ``MODEL_VARIATION_MAX_SIGMA``.

        Raises:
            ValueError: If a configured model parameter has no mean value.
        """
        self.config: dict = config
        
        self.parameter_config = self.config["SIMULATION"]["MODEL_PARAMETER"]
        self.max_sigma = self.config["SIMULATION"]["MODEL_VARIATION_MAX_SIGMA"]
        self.variation_config = self.config["SIMULATION"]["MODEL_VARIATION_PARAMETERS"]
        
        # Validate parameter configuration
        for param_name, param_info in self.parameter_config.items():
            if "mean" not in param_info:
                raise ValueError(f"Parameter {param_name} must have a 'mean' value.")
            if "std" not in param_info:
                # If std is not provided, default to 0 (no variation)
                param_info["std"] = 0

        
    def get_defaults(self) -> dict:           
        """Return the nominal mean value for every model parameter.

        Returns:
            A mapping of parameter names to their configured mean values.
        """
            
        parameters = {}
        
        for param_name, param_info in self.parameter_config.items():
            parameters[param_name] = param_info["mean"]
        
        return parameters

    def get_single_variation(self) -> dict:
        """Draw one bounded random value for each varied model parameter.

        Parameters included in ``MODEL_VARIATION_PARAMETERS`` are sampled from
        normal distributions. Parameters omitted from that list remain at their
        means. Sampled values are clamped to the configured maximum sigma range.

        Returns:
            A mapping of parameter names to nominal or sampled values.
        """
        
        parameters = {}
        for param_name, param_info in self.parameter_config.items():
            
            mean = param_info["mean"]
            std = param_info["std"]
            if param_name in self.variation_config:
                # draw exactly one value if the parameter is in the variation config
                value = np.random.normal(mean, std)
                
                # Ensure values are within a reasonable range (mean ± max_sig * std)
                min_val = mean - self.max_sigma * std
                max_val = mean + self.max_sigma * std
                value = max(min_val, min(max_val, value))
                parameters[param_name] = value
            else:
                parameters[param_name] = mean
        
        return parameters

    def get_sweep_combinations(self) -> list[dict]:
        """Generate Cartesian combinations for a parameter sweep.

        For each varied parameter, ``N`` samples are drawn from a normal
        distribution and bounded by the maximum sigma range. The generated
        values are sorted and combined with every value from the other varied
        parameters.

        Returns:
            A list of parameter dictionaries containing every generated
            Cartesian combination.
        """
        
        # Value list for each parameter based on mean, std, and size
        params = {}
        for param_name, param_info in self.parameter_config.items():
            mean = param_info["mean"]
            std = param_info["std"]
            if param_name in self.variation_config:
                # draw multiple values according to the variation config
                size = self.variation_config[param_name]
                values = sorted(np.random.normal(mean, std, size).tolist())
                
                # Ensure values are within a reasonable range (mean ± max_sig * std)
                min_val = mean - self.max_sigma * std
                max_val = mean + self.max_sigma * std
                values = [max(min_val, min(max_val, v)) for v in values]
                
                params[param_name] = values
            else:
                params[param_name] = [mean]
                
        # Generate all combinations of parameter values
        
        param_combinations = []
            
        for combination in product(*params.values()):
            param_values = combination
            param_dict = {param_name: value for (param_name, _), value in zip(params.items(), param_values)}
            param_combinations.append(param_dict)
            
        log.info(f"Parameters being swept: {list(params.keys())}")
        log.debug(f"Parameter values: {params}")      
        
        return param_combinations