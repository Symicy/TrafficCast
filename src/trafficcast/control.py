"""Controlul local al duratei verdelui, folosind staționările detectate de E2."""

import math

from traci.constants import TRAFFICLIGHT_TYPE_STATIC

from .tracing import event


JUNCTION = "J0"
GREEN_AXES = {0: ("N", "S"), 3: ("E", "W")}
FIXED_GREEN_S = 30


class AdaptiveControl:
    def __init__(self, connection, run_id):
        self.trafficlight = connection.trafficlight
        self.step_length = connection.simulation.getDeltaT()
        self.run_id = run_id
        self.previous_phase = None
        self._validate_program()

    def _validate_program(self):
        tls = self.trafficlight
        active = tls.getProgram(JUNCTION)
        logic = next((item for item in tls.getAllProgramLogics(JUNCTION)
                      if item.programID == active), None)
        if (logic is None or logic.type != TRAFFICLIGHT_TYPE_STATIC
                or tuple(phase.duration for phase in logic.phases) != (FIXED_GREEN_S, 3, 2) * 2
                or any(phase.next not in ((), ((index + 1) % 6,))
                       for index, phase in enumerate(logic.phases))):
            raise ValueError(f"--control adaptive cere programul static în șase faze pentru {JUNCTION}")
        for duration in (2, 3):
            steps = duration / self.step_length
            if not math.isclose(steps, round(steps)):
                raise ValueError("--control adaptive cere un pas compatibil cu fazele de 3 s și 2 s")

        controlled_links = tls.getControlledLinks(JUNCTION)
        for phase, axis in GREEN_AXES.items():
            green, yellow, all_red = (item.state for item in logic.phases[phase:phase + 3])
            if (len(green) != len(controlled_links) or set(green) - set("rGg")
                    or yellow != green.translate(str.maketrans("Gg", "yy"))
                    or all_red != "r" * len(green)):
                raise ValueError(f"Stări semaforice incompatibile cu --control adaptive la {JUNCTION}")
            served = {incoming.rsplit("_in_", 1)[0]
                      for signal, links in zip(green, controlled_links)
                      if signal in "Gg" for incoming, _, _ in links}
            if served != set(axis):
                raise ValueError(f"Axa fazei {phase} este incompatibilă cu --control adaptive la {JUNCTION}")

    @staticmethod
    def _queued(frame, axis):
        lanes = [lane for direction in axis for lane in frame[direction]["lanes"]]
        if any(lane.status != "ok" for lane in lanes):
            return None
        return sum(lane.halting_count for lane in lanes)

    def update(self, frame):
        reading = frame["N"]
        phase = reading["tls_phase"]
        if phase == self.previous_phase:
            return
        self.previous_phase = phase
        elapsed = reading["phase_elapsed_s"]
        if phase not in GREEN_AXES or elapsed > self.step_length:
            return

        north_south = self._queued(frame, GREEN_AXES[0])
        east_west = self._queued(frame, GREEN_AXES[3])
        duration = FIXED_GREEN_S
        reason = "missing_e2"
        if north_south is not None and east_west is not None:
            difference = north_south - east_west if phase == 0 else east_west - north_south
            if difference >= 3:
                duration, reason = 40, "more_queued"
            elif difference <= -3:
                duration, reason = 20, "less_queued"
            else:
                reason = "balanced"

        remaining = duration - elapsed
        # TraCI primește durata rămasă, măsurătorile E2 vin după primul pas al fazei.
        self.trafficlight.setPhaseDuration(JUNCTION, remaining)
        event("TLS_DECISION", run_id=self.run_id, tls_id=JUNCTION, tls_phase=phase,
              sim_time_s=reading["sim_time_s"], green_axis="".join(GREEN_AXES[phase]),
              queued_ns=north_south, queued_ew=east_west, target_green_s=duration,
              remaining_green_s=remaining, reason=reason)
