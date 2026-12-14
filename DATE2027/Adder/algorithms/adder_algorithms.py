from Algorithm.Parser.IlimAlgorithm import IlimAlgorithm
import pathlib

adders_dir = pathlib.Path(__file__).parent

## FELIX

felix_adder = IlimAlgorithm(adders_dir / "felix_adder.ilim")

## IMPLY

seiler_lascas = IlimAlgorithm(adders_dir / "seiler_lascas.ilim")

rohani_ccece = IlimAlgorithm(adders_dir / "rohani_ccece.ilim")

seiler_ccmcc = IlimAlgorithm(adders_dir / "seiler_ccmcc.ilim")

## MAGIC

# SIMPLER ADDER

simpler_adder = IlimAlgorithm(adders_dir / "simpler_adder.ilim")

# Kaushik JETCAS Adder
kaushik_jetcas = IlimAlgorithm(adders_dir / "kaushik_jetcas.ilim")

# Talati TNANO Adder
talati_tnano_v2 = IlimAlgorithm(adders_dir / "talati_tnano_v2.ilim")