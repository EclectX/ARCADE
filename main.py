import argparse
import pathlib
import datetime


# Run ARCADE Pipeline from command line
# Usage:
# python main.py [-h] [--type {ILIM,ATOMIC,SIMPLER}] [--config CONFIG] [--output OUTPUT] algorithm_path

if __name__ == "__main__":
    
    parser = argparse.ArgumentParser(description="Run ARCADE Pipeline")
    parser.add_argument(
        "algorithm_path", type=pathlib.Path, help="Path to the algorithm file (.ilim)"
    )
    parser.add_argument(
        "--type",
        choices=["ILIM", "ATOMIC", "SIMPLER"],
        default="ILIM",
        help="Type of the algorithm. ILIM, ATOMIC, or SIMPLER (default: ILIM)",
    )
    parser.add_argument(
        "--config",
        type=pathlib.Path,
        default=pathlib.Path("Config/default_config.json"),
        help="Path to the configuration file (default: Config/default_config.json)",
    )
    parser.add_argument(
        "--output",
        type=pathlib.Path,
        default=pathlib.Path("output"),
        help="Output directory for results (default: output/)",
    )

    args = parser.parse_args()

    from Config.config import get_config
    from Pipeline.Pipeline import Pipeline

    # Load configuration
    config = get_config(args.config)
    
    
    # Load the algorithm based on the specified type and file extension
    if args.type == "ILIM" and args.algorithm_path.suffix == ".ilim":
        from Algorithm.Parser.IlimAlgorithm import IlimAlgorithm
        algorithm = IlimAlgorithm(args.algorithm_path)
    elif args.type == "ATOMIC" and args.algorithm_path.suffix == ".json":
        from Algorithm.Parser.AtomicAlgorithm import AtomicAlgorithm
        algorithm = AtomicAlgorithm(args.algorithm_path)
    elif args.type == "SIMPLER" and args.algorithm_path.suffix == ".json":
        from Algorithm.Parser.SimplerAlgorithm import SimplerAlgorithm
        algorithm = SimplerAlgorithm(args.algorithm_path)
    else:
        raise ValueError(
            f"Invalid algorithm type or file extension. Type: {args.type}, File: {args.algorithm_path}"
        )

    # Create a timestamped output directory
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    output_dir = args.output / timestamp
    output_dir.mkdir(parents=True, exist_ok=True)

    # Create and run the pipeline
    pipeline = Pipeline(config, output_dir=output_dir)
    pipeline.run(algorithm)

    # Print results
    pipeline.print_results()