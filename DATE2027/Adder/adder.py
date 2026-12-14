import pathlib
from .EnergyOptimisation import EnergyOptimisation
from .QualityOptimisation import QualityOptimisation
from Config.config import get_config

from .algorithms.adder_algorithms import (
    rohani_ccece,
    seiler_ccmcc,
    seiler_lascas,
    simpler_adder,
    kaushik_jetcas,
    talati_tnano_v2,
    felix_adder,
)

local_config_path = pathlib.Path(__file__).parent

knowm_config = get_config(local_config_path / "knowm_config.json")
memsim_sdc_config = get_config(local_config_path / "memsim_sdc_config.json")

magic_voltages = ["V_SET", "V_MAGIC_NOT", "V_MAGIC_NOR"]
imply_voltages = ["V_RESET", "V_IMPLY_COND", "V_IMPLY_SET"]
felix_voltages = ["V_SET", "V_RESET", "V_MAGIC_NOT", "V_FELIX_OR", "V_FELIX_MIN", "V_FELIX_NAND"]


def optimise_rohani_ccece_energy():
    energy_optimiser = EnergyOptimisation(knowm_config, rohani_ccece, imply_voltages)
    energy_optimiser.run()
    pass

def optimise_rohani_ccece_quality():
    quality_optimiser = QualityOptimisation(knowm_config, rohani_ccece, imply_voltages)
    quality_optimiser.run()
    pass

def optimise_seiler_ccmcc_energy():
    energy_optimiser = EnergyOptimisation(knowm_config, seiler_ccmcc, imply_voltages)
    energy_optimiser.run()
    pass

def optimise_seiler_ccmcc_quality():
    quality_optimiser = QualityOptimisation(knowm_config, seiler_ccmcc, imply_voltages)
    quality_optimiser.run()
    pass

def optimise_seiler_lascas_energy():
    energy_optimiser = EnergyOptimisation(knowm_config, seiler_lascas, imply_voltages)
    energy_optimiser.run()
    pass

def optimise_seiler_lascas_quality():
    quality_optimiser = QualityOptimisation(knowm_config, seiler_lascas, imply_voltages)
    quality_optimiser.run()
    pass

def optimise_simpler_adder_energy():
    energy_optimiser = EnergyOptimisation(knowm_config, simpler_adder, magic_voltages)
    energy_optimiser.run()
    pass

def optimise_simpler_adder_quality():
    quality_optimiser = QualityOptimisation(knowm_config, simpler_adder, magic_voltages)
    quality_optimiser.run()
    pass

def optimise_kaushik_jetcas_energy():
    energy_optimiser = EnergyOptimisation(knowm_config, kaushik_jetcas, magic_voltages)
    energy_optimiser.run()
    pass

def optimise_kaushik_jetcas_quality():
    quality_optimiser = QualityOptimisation(knowm_config, kaushik_jetcas, magic_voltages)
    quality_optimiser.run()
    pass

def optimise_talati_tnano_v2_energy():
    energy_optimiser = EnergyOptimisation(knowm_config, talati_tnano_v2, magic_voltages)
    energy_optimiser.run()
    pass

def optimise_talati_tnano_v2_quality():
    quality_optimiser = QualityOptimisation(knowm_config, talati_tnano_v2, magic_voltages)
    quality_optimiser.run()
    pass

def optimise_felix_adder_energy():
    energy_optimiser = EnergyOptimisation(memsim_sdc_config, felix_adder, felix_voltages)
    energy_optimiser.run()
    pass

def optimise_felix_adder_quality():
    quality_optimiser = QualityOptimisation(memsim_sdc_config, felix_adder, felix_voltages)
    quality_optimiser.run()
    pass

def test_adder():
    from Pipeline.Pipeline import Pipeline

    knowm_config_path = local_config_path / "knowm_config.json"
    knowm_config = get_config(knowm_config_path)

    mem_config_path = local_config_path / "memsim_sdc_config.json"
    memsim_sdc_config = get_config(mem_config_path)

    print("Rohani CCECE:")
    pipeline = Pipeline(knowm_config)
    pipeline.run(rohani_ccece)
    pipeline.print_results()

    print("Seiler CCMCC:")
    pipeline = Pipeline(knowm_config)
    pipeline.run(seiler_ccmcc)
    pipeline.print_results()

    print("Seiler LASCAS:")
    pipeline = Pipeline(knowm_config)
    pipeline.run(seiler_lascas)
    pipeline.print_results()

    print("Simpler Adder:")
    pipeline = Pipeline(knowm_config)
    pipeline.run(simpler_adder)
    pipeline.print_results()

    print("Kaushik JETCAS:")
    pipeline = Pipeline(knowm_config)
    pipeline.run(kaushik_jetcas)
    pipeline.print_results()

    print("Talati TNANO v2:")
    pipeline = Pipeline(knowm_config)
    pipeline.run(talati_tnano_v2)
    pipeline.print_results()

    print("Felix Adder:")
    pipeline = Pipeline(memsim_sdc_config)
    pipeline.run(felix_adder)
    pipeline.print_results()

