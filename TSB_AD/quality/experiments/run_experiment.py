"""Runs the experiments of `settings()` and stores the metrics in Postgres.

    python -m TSB_AD.quality.experiments.run_experiment --workers 8

First the clean baseline (`pollution = 'clean'`) of every dataset, then the pollutions, for every seed and detector.
N worker processes share the datasets, in a random order. Before running a pollution type of a dataset, a worker
claims it in Postgres, so several machines writing to the same database never run the same experiment.
A run that fails is stored in `errors` and the next one starts; runs already stored are skipped, so an interrupted
run can be started again. To run a subset from Python, edit the dict:

    config = settings()
    config["datasets"] = config["datasets"][:5]
    main(config, workers=4)
"""

import argparse
import os
import random
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from multiprocessing import get_context

from TSB_AD.quality.experiments.database import ResultStore
from TSB_AD.quality.experiments.enums.pollutions import MISSING_POLLUTIONS
from TSB_AD.quality.experiments.experiment import (CompoundSeries, LazySeries, PollutedSeries, SeriesUnavailable,
                                                   run_clean, run_polluted)
from TSB_AD.quality.experiments.settings import settings

_store = None  # each worker process keeps one database connection


def _init_worker():
    global _store
    _store = ResultStore()


def _imputations(config, kind) -> list:
    return config["imputations"] if kind in MISSING_POLLUTIONS else ["none"]


def _compound_imputations(config, steps) -> list:
    """The imputers of a compound setting: every imputer if one of its steps creates missing points, else "none"."""
    return config["imputations"] if any(step["kind"] in MISSING_POLLUTIONS for step in steps) else ["none"]


def run_dataset(config, name, clean):
    """The clean baseline (`clean`) or the pollutions of one dataset, for every seed, detector and imputer; each
    setting is polluted once per seed. Each pollution type of the dataset is claimed in Postgres first: one claimed by
    another worker, on this machine or another, is left to it."""
    series = LazySeries(name)
    try:
        if clean:
            with _store.claim(name, "clean") as claimed:
                if claimed:
                    for seed in config["seeds"]:
                        for detector in config["detectors"]:
                            run_clean(_store, series, detector, seed)
            return
        for kind, grid in config["pollutions"].items():
            with _store.claim(name, kind) as claimed:
                if not claimed:
                    continue
                for seed in config["seeds"]:
                    for params in grid:
                        polluted = PollutedSeries(series, kind, params, seed)
                        for imputation in _imputations(config, kind):
                            for detector in config["detectors"]:
                                run_polluted(_store, polluted, detector, imputation)
        if config.get("compound"):  # several pollutions in a row (enums/compound.py)
            with _store.claim(name, "compound") as claimed:
                if claimed:
                    for seed in config["seeds"]:
                        for steps in config["compound"]:
                            compound = CompoundSeries(series, steps, seed)
                            for imputation in _compound_imputations(config, steps):
                                for detector in config["detectors"]:
                                    run_polluted(_store, compound, detector, imputation)
    except SeriesUnavailable as e:  # the other datasets go on
        print(f"[error] {name}: {e}", flush=True)


def main(config=None, workers=1):
    from TSB_AD.quality import runtime

    config = config or settings()
    settings_count = sum(len(grid) * len(_imputations(config, kind)) for kind, grid in config["pollutions"].items())
    settings_count += sum(len(_compound_imputations(config, steps)) for steps in config.get("compound", []))
    runs = len(config["datasets"]) * len(config["seeds"]) * len(config["detectors"]) * (1 + settings_count)
    print(f"{len(config['datasets'])} datasets x {len(config['seeds'])} seeds x {config['detectors']} x "
          f"(clean + {settings_count} pollution settings) = {runs} runs, {workers} worker(s); "
          "one line per finished run, runs already stored are skipped silently", flush=True)

    runtime.setup()  # built once here, so the workers do not race to build it on first use
    ResultStore().close()  # tables created once here
    if workers > 1:  # one thread per process: N multi-threaded processes would oversubscribe the cores
        for variable in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS",
                         "NUMBA_NUM_THREADS"):  # numba (stumpy, MatrixProfile) ignores OMP_NUM_THREADS
            os.environ.setdefault(variable, "1")
    names = random.sample(config["datasets"], len(config["datasets"]))  # each machine in its own order
    with ProcessPoolExecutor(workers, mp_context=get_context("spawn"), initializer=_init_worker) as pool:
        list(pool.map(run_dataset, repeat(config), names, repeat(True)))  # first the clean baselines
        list(pool.map(run_dataset, repeat(config), names, repeat(False)))  # then the pollutions


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the experiments of settings.py and store them in Postgres.")
    parser.add_argument("--workers", type=int, default=1, help="parallel processes; each takes whole datasets (default 1)")
    main(workers=parser.parse_args().workers)
