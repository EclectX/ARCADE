# SPICE Models

This directory contains the SPICE netlist definitions for the memristive devices used in the generated circuit.

## Interface

All memristor models need to expose three nodes:

* Normalised internal state (s) for state/quality evaluation and validation
* Positive device terminal (Vp)
* Negative device terminal (Vn)

Model üarameter can be defined with the `.param` directive and require defaults. 
ARCADE will set them on the top-level netlist with values acquired from the simulation configuration (`SIMULATION/MODEL_PARAMETER`)

```
.SUBCKT <model name> s Vp Vn
.param <model parameter>
...
.ENDS <model name>
```

## VTEAM Model

SPICE Model based on:
S. Kvatinsky et al. Vteam: A general model for voltage-controlled memristors. IEEE Transactions on Circuits and Systems II: Express Briefs

```bibtex
@ARTICLE{Kvatinsky2015VTEAM,
  author={Kvatinsky, Shahar and Ramadan, Misbah and Friedman, Eby G. and Kolodny, Avinoam},
  journal={IEEE Transactions on Circuits and Systems II: Express Briefs}, 
  title={VTEAM: A General Model for Voltage-Controlled Memristors}, 
  year={2015},
  volume={62},
  number={8},
  pages={786-790}}
```

The defaults are selected to fit discrete [KNOWM Memristors](https://knowm.org/memristors/)

## MemSim+ Models

Realistic Models for Self-Directed Channel (SDC) and Electrochemical metallisation (ECM) Devices see:

```bibtex
@article{gulafshan2025realistic,
 title={Realistic behavioral model for ReRAMs capturing non-idealities},
 author={Gulafshan, Gulafshan and Hu, Hongrong and Raber-Radakovits, David and Vassallo, Luke and Marques, Gabriel Cadilha and Aghassi-Hagmann, Jasmin and Taherinejad, Nima},
 journal={Communications Materials},
 volume={6},
 number={1},
 pages={1--13},
 year={2025},
}
```