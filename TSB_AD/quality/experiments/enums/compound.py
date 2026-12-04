"""The compound experiments: several pollutions applied one after the other (`TSB_AD.quality.pollute_steps`), added to
the run by `settings()`.

Every `*.json` file in `experiments/compound/` is one experiment; to leave one out, move its file out of the folder:

    {
      "id": "NM1",
      "steps": [
        {"kind": "white_noise", "params": {"snr_db": 20, "applicability": "global"}},
        {"kind": "point_missing", "params": {"fraction": 0.05, "mechanism": "MCAR"}}
      ]
    }

The steps run top-down; `kind` is a pollution name and `params` its `pollute` parameters. Put sensor errors first, then
the transmission errors; missing points are then imputed as for the single pollutions (every imputer of IMPUTATIONS).
The first step uses the run's seed, so it is the same pollution as the single run with that setting; the others use
other seeds (`pollute_steps`).

A result row of a compound run has `pollution = "compound"`, `params = {"steps": [...]}` and
`applicability = "per_step"` (each step keeps its own `applicability` in its params). The id is not stored:
`config_id(pollution, params)` finds it. Write whole numbers as ints in the steps (20, not 20.0), so the run key is the
same before and after the database (store.py normalizes only top-level params).
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path

COMPOUND_DIR = Path(__file__).resolve().parents[1] / "compound"


def steps_key(params) -> str:
    """The steps of a result row's params (a dict or its JSON text) as sorted JSON."""
    if isinstance(params, str):
        params = json.loads(params)
    return json.dumps(params.get("steps"), sort_keys=True)


def _whole_floats(value) -> list:
    if isinstance(value, dict):
        return [w for v in value.values() for w in _whole_floats(v)]
    if isinstance(value, (list, tuple)):
        return [w for v in value for w in _whole_floats(v)]
    return [value] if isinstance(value, float) and value.is_integer() else []


@cache
def _by_key() -> dict[str, dict]:
    """{steps_key: config} of the files in COMPOUND_DIR, in file-name order; raises on a file without exactly `id` and
    `steps`, a duplicate id or steps, an invalid step or a whole float in the steps."""
    from TSB_AD.quality import _check_params
    from TSB_AD.quality.enums import POLLUTION_TYPES, Applicability

    by_key, ids = {}, set()
    for path in sorted(COMPOUND_DIR.glob("*.json")):
        config = json.loads(path.read_text())
        if set(config) != {"id", "steps"}:
            raise ValueError(f"{path.name}: expected the keys 'id' and 'steps', got {sorted(config)}")
        if config["id"] in ids:
            raise ValueError(f"{path.name}: duplicate compound id {config['id']!r}")
        ids.add(config["id"])
        for step in config["steps"]:
            if step["kind"] not in POLLUTION_TYPES:
                raise ValueError(f"{path.name}: unknown pollution {step['kind']!r}")
            params = dict(step["params"])
            applicability = params.pop("applicability", None)
            if applicability is not None:
                Applicability(applicability)
            _check_params(step["kind"], params)
        if _whole_floats(config["steps"]):
            raise ValueError(f"{path.name}: write whole numbers as ints in the steps (the run key needs it)")
        key = steps_key(config)
        if key in by_key:
            raise ValueError(f"{path.name}: same steps as {by_key[key]['id']}")
        by_key[key] = config
    return by_key


def config_id(pollution: str, params) -> str | None:
    """The id of a result row's (pollution, params), or None."""
    config = _by_key().get(steps_key(params)) if pollution == "compound" else None
    return config and config["id"]


def compound_settings() -> list[list[dict]]:
    """The steps of every file, in file-name order (`settings()["compound"]`)."""
    return [json.loads(json.dumps(config["steps"])) for config in _by_key().values()]  # copies: the cache stays intact
