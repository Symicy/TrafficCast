from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from trafficcast.control import AdaptiveControl
from trafficcast.messages import DIRECTIONS


@pytest.fixture
def connection():
    states = ("GrGr", "yryr", "rrrr", "rGrG", "ryry", "rrrr")
    durations = (30, 3, 2, 30, 3, 2)
    phases = [SimpleNamespace(state=state, duration=duration, next=())
              for state, duration in zip(states, durations)]
    logic = SimpleNamespace(programID="fixed", type=0, phases=phases)
    links = [((f"{direction}_in_0", "", ""),) for direction in DIRECTIONS]
    return SimpleNamespace(
        simulation=SimpleNamespace(getDeltaT=lambda: 1.0),
        trafficlight=SimpleNamespace(
            getProgram=lambda _: logic.programID,
            getAllProgramLogics=lambda _: (logic,),
            getControlledLinks=lambda _: links,
            setPhaseDuration=Mock(),
        ),
    )


@pytest.mark.parametrize("phase,ns,ew,green,reason", [
    (0, 3, 0, 40, "more_queued"),
    (0, 0, 3, 20, "less_queued"),
    (0, 2, 0, 30, "balanced"),
    (3, 3, 0, 20, "less_queued"),
    (3, 0, 3, 40, "more_queued"),
    (3, None, 9, 30, "missing_e2"),
])
def test_adaptive_decides_once_per_green_and_falls_back_with_missing_e2(
        connection, monkeypatch, phase, ns, ew, green, reason):
    log = Mock()
    monkeypatch.setattr("trafficcast.control.event", log)
    controller = AdaptiveControl(connection, "control-test")
    counts = dict(N=ns, S=0, E=ew, W=0)
    frame = {
        direction: dict(
            tls_phase=phase, phase_elapsed_s=1, sim_time_s=71, quality="degraded",
            lanes=(
                SimpleNamespace(status="ok", halting_count=1),
                SimpleNamespace(status="unavailable" if count is None else "ok",
                                halting_count=count),
            ),
        ) for direction, count in counts.items()
    }

    controller.update(frame)
    frame["N"]["phase_elapsed_s"] = 2
    controller.update(frame)
    for following in (phase + 1, phase + 2):
        frame["N"].update(tls_phase=following, phase_elapsed_s=1)
        controller.update(frame)

    connection.trafficlight.setPhaseDuration.assert_called_once_with("J0", green - 1)
    log.assert_called_once_with(
        "TLS_DECISION", run_id="control-test", tls_id="J0", tls_phase=phase, sim_time_s=71,
        green_axis="NS" if phase == 0 else "EW", queued_ns=None if ns is None else ns + 2,
        queued_ew=ew + 2, target_green_s=green, remaining_green_s=green - 1, reason=reason,
    )


def test_adaptive_rejects_an_incompatible_clearance_program(connection):
    logic, = connection.trafficlight.getAllProgramLogics("J0")
    logic.phases[2].duration = 1
    with pytest.raises(ValueError, match="programul static în șase faze"):
        AdaptiveControl(connection, "control-test")
