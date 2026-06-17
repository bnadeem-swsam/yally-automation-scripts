"""Shared loading/parametrization for scenario-driven tests.

Not a test module (no `test_` prefix) so pytest won't collect it directly.
"""
from pathlib import Path

import pytest

from core.scenario import load_scenarios

SCEN_DIR = Path(__file__).resolve().parent.parent / "data" / "scenarios"
ALL_SCENARIOS = load_scenarios(SCEN_DIR)


def _params_for_layer(layer: str):
    """Build pytest.param list for scenarios that run on the given layer.

    Each param is tagged with a marker named after the scenario's `area`
    (calendar/conversation/negative/security) so you can run e.g. -m conversation.
    """
    params = []
    for sc in ALL_SCENARIOS:
        if layer not in sc.get("layers", ["api"]):
            continue
        area = sc.get("area", "scenario")
        params.append(pytest.param(sc, id=sc["id"], marks=getattr(pytest.mark, area)))
    return params


API_PARAMS = _params_for_layer("api")
UI_PARAMS = _params_for_layer("ui")
