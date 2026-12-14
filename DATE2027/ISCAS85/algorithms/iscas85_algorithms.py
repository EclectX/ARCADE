from Algorithm.Parser.IlimAlgorithm import IlimAlgorithm
import pathlib

adders_dir = pathlib.Path(__file__).parent

# v2 -> limited number of parallel inits


simpler_c17 = IlimAlgorithm(adders_dir / "simpler_c17.ilim")

simpler_c432 = IlimAlgorithm(adders_dir / "simpler_c432.ilim")

simpler_c499 = IlimAlgorithm(adders_dir / "simpler_c499.ilim")

simpler_c499_v2 = IlimAlgorithm(adders_dir / "simpler_limited_c499.ilim")

simpler_c880 = IlimAlgorithm(adders_dir / "simpler_c880.ilim")

simpler_c880_v2 = IlimAlgorithm(adders_dir / "simpler_limited_c880.ilim")

simpler_c1355 = IlimAlgorithm(adders_dir / "simpler_c1355.ilim")

simpler_c1355_v2 = IlimAlgorithm(adders_dir / "simpler_limited_c1355.ilim")

simpler_c1908 = IlimAlgorithm(adders_dir / "simpler_c1908.ilim")

simpler_c1908_v2 = IlimAlgorithm(adders_dir / "simpler_limited_c1908.ilim")

simpler_c3540 = IlimAlgorithm(adders_dir / "simpler_c3540.ilim")

simpler_C6288 = IlimAlgorithm(adders_dir / "simpler_c6288.ilim")
