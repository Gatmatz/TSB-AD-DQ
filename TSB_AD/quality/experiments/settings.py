"""Experiment settings: the pollution sweeps, the detectors, and the `settings()` dict that `run_experiment.py` runs."""

from itertools import product
from pathlib import Path

from TSB_AD.quality import POLLUTION_TYPES
from TSB_AD.quality.enums import Applicability, CorruptionType
from TSB_AD.quality.experiments.enums.compound import compound_settings


# The types to run and their parameter grids; a type that is not here is not run. `applicability` (which points are
# polluted) is swept like the other parameters; without it, a type uses its default (`APPLICABILITY` in enums.py).
# A list of parameter sets instead of a grid runs exactly those sets: the ordering errors sweep one parameter at a
# time, and their full grid would be 60 settings instead of 18.
CORRUPTION_SETTINGS: dict[CorruptionType, dict[str, list] | list[dict]] = {
    CorruptionType.NOISE_SNR: {"snr_db": [30, 20, 10, 0, -10], "applicability": [Applicability.GLOBAL]},
    CorruptionType.SPIKE: {"multiplier": [3, 5, 10], "fraction": [0.01, 0.05, 0.2],
                           "applicability": [Applicability.NORMAL_ONLY]},
    CorruptionType.STUCK: {"fraction": [0.01, 0.05, 0.2], "stuck_blocks": [1, 5, 20],
                           "applicability": [Applicability.GLOBAL]},
    CorruptionType.POINT_MISSING: {
        "fraction": [0.05, 0.1, 0.2],
        "mechanism": ["MCAR", "MNAR_high", "MNAR_extreme"],
    },
    CorruptionType.BURST_MISSING: {"fraction": [0.05, 0.1, 0.2], "num_bursts": [1, 5, 10], "mechanism": ["MCAR", "MNAR_high", "MNAR_extreme"]},
    CorruptionType.GILBERT_ELLIOTT: {"a": [0.01, 0.05, 0.1], "b": [0.1, 0.25, 0.5]},
    # point swaps: distance sweep P1-P2-P7-P8-P3 (4, 32, 256, 2048 points, anywhere), intensity sweep P2-P4-P5; max_lag None: anywhere in the series
    CorruptionType.POINT_SWAP: [
        {"fraction": 0.05, "max_lag": 4},  # P1
        {"fraction": 0.05, "max_lag": 32},  # P2
        {"fraction": 0.05, "max_lag": None},  # P3
        {"fraction": 0.10, "max_lag": 32},  # P4
        {"fraction": 0.20, "max_lag": 32},  # P5
        {"fraction": 0.05, "max_lag": 256},  # P7: past most windows, bounded
        {"fraction": 0.05, "max_lag": 2048},  # P8: far, but bounded (None also grows with the series length)
        # {"fraction": 0.05, "max_lag": 1},  # P6 (optional)
    ],
    # segment swaps: distance sweep S1-S2-S8-S9-S3 (10, <=40, <=320, <=2560 points, anywhere), intensity sweep S1-S4-S5, length sweep S1-S7-S6. The lengths 10, 25 and 50
    # span the detectors' windows (find_length_rank on the 340 evaluation series: median 81, quartiles 24 and 125).
    # 100 is left out: an adjacent swap of two segments of 100 is the same event as a batch of 100 delayed by one (B1),
    # so it would mostly repeat B1 (not exactly: segments are not aligned to batches, and at 5% it makes half as many).
    CorruptionType.SEGMENT_SWAP: [
        {"fraction": 0.05, "segment_length": 10, "max_segment_lag": 1},  # S1
        {"fraction": 0.05, "segment_length": 10, "max_segment_lag": 4},  # S2
        {"fraction": 0.05, "segment_length": 10, "max_segment_lag": None},  # S3
        {"fraction": 0.10, "segment_length": 10, "max_segment_lag": 1},  # S4
        {"fraction": 0.20, "segment_length": 10, "max_segment_lag": 1},  # S5
        {"fraction": 0.05, "segment_length": 25, "max_segment_lag": 1},  # S7
        {"fraction": 0.05, "segment_length": 50, "max_segment_lag": 1},  # S6
        {"fraction": 0.05, "segment_length": 10, "max_segment_lag": 32},  # S8: 320 points, bounded
        {"fraction": 0.05, "segment_length": 10, "max_segment_lag": 256},  # S9: 2560 points, bounded
    ],
    # delays: D1 (single readings) compares the mechanism with P2. Delayed batches of 100 (IoTDB-Benchmark's batch
    # size): distance sweep B1-B2-B10-B3, intensity sweep B2-B7-B8; single readings D2-D1-D3-D4 (4, 32, 256, 2048 points) match P1-P2-P7-P8; B9 matches S2 (blocks of 10, <= 40 points). No min_batches: at segment_length 100 it would skip none
    # of the 340 evaluation series (the shortest has 1,000 points, 10 batches)
    CorruptionType.LATE_ARRIVAL: [
        {"segment_length": 1, "max_delay": 32, "fraction": 0.05},  # D1
        {"segment_length": 100, "max_delay": 1, "fraction": 0.05},  # B1
        {"segment_length": 100, "max_delay": 4, "fraction": 0.05},  # B2
        {"segment_length": 100, "max_delay": None, "fraction": 0.05},  # B3
        {"segment_length": 100, "max_delay": 4, "fraction": 0.10},  # B7
        {"segment_length": 100, "max_delay": 4, "fraction": 0.20},  # B8
        {"segment_length": 1, "max_delay": 4, "fraction": 0.05},  # D2
        {"segment_length": 1, "max_delay": 256, "fraction": 0.05},  # D3
        {"segment_length": 1, "max_delay": 2048, "fraction": 0.05},  # D4
        {"segment_length": 10, "max_delay": 4, "fraction": 0.05},  # B9: blocks of 10 moved <= 40 points, as S2 (swap vs delay)
        {"segment_length": 100, "max_delay": 32, "fraction": 0.05},  # B10: 3200 points, bounded
        # optional:
        # {"segment_length": 10, "max_delay": 1, "fraction": 0.05},  # B4
        # {"segment_length": 100, "max_delay": 1, "fraction": 0.10},  # B5
        # {"segment_length": 1000, "max_delay": 1, "fraction": 0.05, "min_batches": 10},  # B6: skips 131 of 340 series
    ],
    # CorruptionType.PERMUTATION_SWAP: {"num_permutations": [2, 8, 24]},
}

# The PyPOTS imputers that fill the missing points of point_missing, burst_missing and gilbert_elliott, each with its
# default settings (`cleaning.py`); each one is a separate run, the pollution is shared. Names: `pypots.imputation`
# classes in lower case, e.g. saits, lerp, locf, mean, median. A learned one that needs more than `n_steps` also needs
# its required parameters in `enums/imputations.py`.
IMPUTATIONS = ["saits", "lerp"]

EVA_LIST = Path(__file__).resolve().parent / "lists" / "TSB-AD-U-Eva_under100k.csv"  # the series to run (header + file names)
DETECTORS = ["Sub_PCA", "MatrixProfile", "IForest", "LOF", "HYDRA"]  # names from TSB-AD's detector pools; each runs with its tuned hyperparameters

SEEDS = [48608, 72078, 4286]  # seeds for the pollution and the detectors; each run is repeated with every seed

def eva_dataset_list() -> list[str]:
    """Dataset names (file stems) in `EVA_LIST`, in file order."""
    with EVA_LIST.open() as f:
        return [Path(line.strip()).stem for line in f.readlines()[1:] if line.strip()]


def sweep(grid: dict[str, list] | list[dict]) -> list[dict]:
    """All parameter combinations of a grid; a list of parameter sets as it is."""
    if isinstance(grid, list):
        return [dict(params) for params in grid]
    return [dict(zip(grid, combo)) for combo in product(*grid.values())]


def settings() -> dict:
    """The dict `run_experiment.py` runs; edit it to run a subset.

    `datasets`: names of the series in `EVA_LIST`, read from MinIO (`data/PERF/<name>.csv`). `pollutions`: `{type: [parameters, ...]}` from
    `CORRUPTION_SETTINGS` (only its types). `compound`: the steps of the
    JSON files in `compound/` (`enums/compound.py`); `[]` runs none. `seeds`: every run is repeated once per seed. `imputations`: `IMPUTATIONS`.
    """
    return {
        "datasets": eva_dataset_list(),
        "detectors": list(DETECTORS),
        "pollutions": {kind: sweep(CORRUPTION_SETTINGS[type_]) for kind, type_ in POLLUTION_TYPES.items()
                       if type_ in CORRUPTION_SETTINGS},
        "compound": compound_settings(),
        "seeds": list(SEEDS),
        "imputations": list(IMPUTATIONS),
    }
