# ARCADE

**Automated Circuit-Level Simulation and Analysis Framework for Memristive Logic-in-Memory Operations**

<p align="center">
  <img src="assets/ARCADE_Logo.svg" alt="ARCADE logo" width="400">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.14-blue" alt="Python 3.14">
  <img src="https://img.shields.io/badge/license-AGPL-green" alt="License AGPL">
</p>

ARCADE generates, executes, and analyzes memristive Logic-in-Memory (LiM)
algorithms at circuit level. It creates crossbar netlists, runs SPICE
simulations, validates results, and reports energy and output-quality metrics.

## Contents

- [Features](#features)
- [Repository Layout](#repository-layout)
- [Requirements](#requirements)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [Algorithm Formats](#algorithm-formats)
- [Configuration](#configuration)
- [CLI Reference](#cli-reference)
- [Analysis Outputs](#analysis-output)
- [DATE 2027 Experiments](#date-2027-experiments)
- [Extending ARCADE](#extending-arcade)
- [Contributing](#contributing)
- [Citation](#citation)
- [License](#license)
- [Contact](#contact)

## Features

- Automatic NxM memristor-crossbar netlist generation
- 1R and 1T1R circuit topologies
- Configurable row and column periphery
- SET, RESET, and stateful logic micro-instructions
- ILIM, ATOMIC, and SIMPLER algorithm parsing
- All-input, specified-input, and Monte Carlo input sweeps
- Memristor and initial-state variability
- Sequential or parallel SPICE simulation
- Per-step and per-device trace analysis
- Algorithm validation and failure classification
- Average energy and output-quality evaluation
- CSV, JSON, NumPy, and Plotly/Matplotlib result generation

## Repository Layout

```text
ARCADE/
├── Algorithm/
│   ├── Algorithm.py              # Base algorithm data model
│   ├── MicroOperations/          # LiM operations and ILIM definitions
│   └── Parser/                   # ILIM, ATOMIC, and SIMPLER parsers
├── Components/
│   ├── SPICE/                    # Memristor SPICE models
│   ├── Crossbar-related device classes
│   └── Voltage and switch components
├── Config/
│   ├── config.py                 # Configuration merge and loading
│   └── default_config.json       # Default simulation settings
├── DATE2027/
│   ├── Adder/                    # Adder optimization experiments
│   ├── ISCAS85/                  # ISCAS85 experiments
│   └── SETTEST/                  # Concurrent SET experiments
├── Examples/
│   ├── Algorithms/               # ILIM, ATOMIC, and SIMPLER examples
│   └── Configs/                  # Example experiment configurations
├── Pipeline/
│   ├── Pipeline.py               # Top-level simulation orchestration
│   └── Simulation.py             # LTspice execution
├── utils/                        # Metrics and utility functions
├── arcade_demo.ilim              # Demonstration algorithm
├── date2027.py                   # DATE 2027 experiment entry point
├── main.py                       # Command-line interface
└── requirements.txt
```

## Requirements

- Python 3.14
- LTspice installed and detectable by `spicelib`
- Windows, or Linux with an available Wine LTspice setup

The project is primarily developed and tested on Windows.

## Installation

Clone the repository and create a virtual environment:

```bash
git clone https://github.com/Firomaeor/ARCADE.git
cd ARCADE
python -m venv .venv
```

Activate the environment:

```powershell
# Windows PowerShell
.venv\Scripts\Activate.ps1
```

```bash
# Linux or macOS
source .venv/bin/activate
```

Install the dependencies:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Quick Start

Run the included demonstration algorithm and configuration:

```bash
python main.py arcade_demo.ilim --config demo_config.json --output output/demo
```

Generated netlists and result files are written to the selected output
directory. With no `--output` option, the default is `output/`. 
For every run a subdirectory with the current timestamp is created.

## Algorithm Formats

ARCADE supports three algorithm formats:

| Format | CLI type | File type |
|---|---|---|
| ILIM | `ILIM` | `.ilim` |
| ATOMIC | `ATOMIC` | `.json` |
| SIMPLER | `SIMPLER` | `.json` |

Example algorithm and configuration files are available in:

- [Examples/Algorithms/ILIM](Examples/Algorithms/ILIM/)
- [Examples/Algorithms/ATOMIC](Examples/Algorithms/ATOMIC/)
- [Examples/Algorithms/SIMPLER](Examples/Algorithms/SIMPLER/)
- [Examples/Configs](Examples/Configs/)

### ILIM Example

```text
// Metadata
Description={ARCADE Demo Algorithm}
Source={ARCADE Test Input}
Cycles={5}
Crossbar_size={(4, 3)}
Inputs={}
Outputs={}

// Algorithm Description
SET [0, 2] [0, 1, 2, 3]
MNOR2 0 1 2 [0, 1, 2, 3]
FOR2 0 2 1 [0, 1, 2, 3]
RSET [1] [0, 1, 2, 3]
IMPL 1 2 [0, 1, 2, 3]
```

Micro-instruction modules define the mnemonic, argument syntax, logical behavior,
and voltage configuration. `.T` selects a transposed instruction:

```text
MNOR2.T 0 1 2 [0]
```

For ATOMIC or SIMPLER inputs, pass `--type` explicitly:

```bash
python main.py Examples/Algorithms/ATOMIC/Serial_exact_seiler.json --type ATOMIC
python main.py Examples/Algorithms/SIMPLER/JSON_5_half_adder_1bit.json --type SIMPLER
```

## Configuration

The default configuration is [Config/default_config.json](Config/default_config.json).
Custom configuration files override matching entries recursively; omitted values
fall back to the defaults.

Important configuration sections include:

- `CIRCUIT.CROSSBAR`: dimensions, polarity, 1T1R mode, pull resistor, and memristor model
- `CIRCUIT.TIMINGS`: cycle, pulse, rise, and fall timing
- `CIRCUIT.VOLTAGES`: operation and isolation voltages
- `CIRCUIT.SWITCHING`: ideal or MOS switch model and parameters
- `SIMULATION.INPUTS`: ALL, MONTE_CARLO, or LIST input generation
- `SIMULATION.MODEL_VARIATION_TYPE`: NONE, SWEEP, or EACH
- `SIMULATION.PARALLEL`: parallel or sequential simulation
- `SIMULATION.SPICE`: LTspice timeout and relative tolerance
- `ANALYSIS.STATE_THRESHOLD`: memristor state acceptance threshold
- `PLOTTING`: plot and trace formatting

A minimal configuration override can be:

```json
{
    "CIRCUIT": {
        "CROSSBAR": {
            "NETLIST_NAME": "vteam",
            "1T1R": true,
            "PULL_RESISTOR": true,
            "PULL_RESISTANCE": 40000.0
        },
        "TIMINGS": {
            "T_CYCLE": 6e-05,
            "T_PULSE": 3e-05,
            "T_RISE": 1e-09,
            "T_FALL": 1e-09
        },
        "VOLTAGES": {
            "V_SET": 2,
            "V_RESET": -2,
            "V_IMPLY_COND": 0.9,
            "V_IMPLY_SET": 1
        }
    }
}
```

## CLI Reference

```bash
python main.py --help
```

Available arguments:

| Argument | Default | Description |
|---|---|---|
| `algorithm_path` | Required | ILIM or JSON algorithm file |
| `--type` | `ILIM` | `ILIM`, `ATOMIC`, or `SIMPLER` |
| `--config` | `Config/default_config.json` | JSON configuration file |
| `--output` | `output` | Root output directory |

Examples:

```bash
python main.py Examples/Algorithms/ILIM/magic_nor.ilim --config Config/default_config.json
python main.py Examples/Algorithms/ATOMIC/Serial_exact_seiler.json --type ATOMIC --config Examples/Configs/imply_knowm.json
python main.py Examples/Algorithms/SIMPLER/JSON_10_full_adder_1bit.json --type SIMPLER --output output/full-adder
```

## Analysis Output

Each run creates a timestamped or explicit output directory containing generated
netlists, simulation data, summaries, and plots. Depending on the configuration,
results may include:

- `netlist.net` and generated PWL files
- Input-sweep or Monte Carlo results
- Per-instruction voltage and state traces
- Average energy in picojoules
- Mean output quality
- Success and failure classifications
- JSON summaries and CSV/NumPy trace data

See the pipeline and configuration classes for the exact output layout.

## DATE 2027 Experiments

The [date2027.py](date2027.py) entry point lists the adder, ISCAS85, variance,
and concurrent SET experiments used for DATE 2027.

```bash
python date2027.py
```

The experiment calls are intentionally commented out in the entry point.
Uncomment one experiment at a time to run it, then inspect `output/`.

The experiment implementations are located in:

- [DATE2027/Adder](DATE2027/Adder/)
- [DATE2027/ISCAS85](DATE2027/ISCAS85/)
- [DATE2027/SETTEST](DATE2027/SETTEST/)

## Extending ARCADE

### New Micro-Instructions

Add a Python module under [Algorithm/MicroOperations](Algorithm/MicroOperations/)
and subclass `MicroInstruction`.

Each operation must define:

- A unique `mnemonic`
- A syntax regular expression
- `from_ilim`
- `logic`
- `get_voltages`
- `get_iso_voltage`

Subclasses are discovered and registered automatically when `Algorithm`
initializes. See [the micro-operation reference](Algorithm/MicroOperations/Readme.md)
for a complete template.

### New Memristor Models

Add a SPICE netlist under [Components/SPICE](Components/SPICE/) and set
`CIRCUIT.CROSSBAR.NETLIST_NAME` to the model name.

The subcircuit must expose a normalized state node and positive and negative
device terminals:

```spice
.SUBCKT model_name state vp vn
.param model_parameter=value
* model implementation
.ENDS model_name
```

See [the SPICE model guide](Components/SPICE/Readme.md) for parameter and
model conventions.

### New Circuit Components

Add or extend device implementations under [Components](Components/).
`Device` defines the base interface for subcircuits, instance netlists,
connections, extra nodes, and parameters.

## Contributing

**Contributions are welcome!**

1. Fork the repository.
2. Create a feature branch.
3. Commit your changes
4. Open a pull request

## Citation

If you use ARCADE in your research, please cite:

```bibtex
@inproceedings{Hinkel2027ARCADE,
  author    = {Hinkel, Peter Moritz and Seiler, Fabian and Taherinejad, Nima},
  title     = {{ARCADE}: Circuit-Level Simulation and Analysis EDA Framework for Memristive Logic-in-Memory},
  booktitle = {IEEE Design, Automation and Test in Europe Conference (DATE)},
  year      = {2027}
}
```


## License

ARCADE is licensed under the [GNU Affero General Public License v3](LICENSE).

## Contact

**Contributors**:
Moritz Hinkel, Fabian Seiler

**Maintainer:** Moritz Hinkel

**Email:** [peter.hinkel@ziti.uni-heidelberg.de](mailto:peter.hinkel@ziti.uni-heidelberg.de)

**Repository:** [EclectX/ARCADE](https://github.com/EclectX/ARCADE)
