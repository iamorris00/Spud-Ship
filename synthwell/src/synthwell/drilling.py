"""10 s drilling time series for the 8 1/2 in section (1900 m to 3000 m MD), SI-based units.

A small rig simulator, not a physics-grade one. What it plants (all documented in planted_defects.yaml):
  * A connection every stand (28.5 m). At each one the pumps stop and flow-out decays for about two minutes
    ("flowback at connections", ~0.35 m3 of pit gain, flow out > flow in with pumps off). NORMAL, not a kick.
  * About a dozen mud additions: pit volume steps up by 3 m3 with NO flow-out imbalance. NORMAL.
  * One kick-like event on penetrating the gas sand: drilling break, flow out > flow in with pumps ON,
    pit gain ~3 m3, flow check (flow continues with pumps off), shut-in, circulation at kill rate.
Channels: time_utc, bit_depth_m, hole_depth_m (MD from KB), wob_kn, rpm, torque_knm, rop_m_h,
hookload_kn, spp_kpa, flow_in_m3_min, flow_out_m3_min, pit_volume_m3.
"""
from __future__ import annotations

import math

import numpy as np

from .common import BIT_M, SHOE_MD, TD_MD, rng_for
from .geology import GeoModel

DT_S = 10.0
START_TIME = np.datetime64("2027-03-01T00:00:00")
STAND_M = 28.5
FLOW = 1.9               # m3/min while drilling
RPM = 120.0
KILL_FLOW = 0.8          # m3/min
SIDPP_KPA = 2100.0
PIT_START, PIT_LOW, MUD_ADD_M3 = 62.0, 56.0, 3.0
A_HOLE = math.pi / 4.0 * BIT_M ** 2
STEP_UP_M = 1.5          # bit lifted off bottom for a connection
DETECT_GAIN_M3 = 1.4     # pit gain at which the crew reacts to the kick

# mode -> (flow_in setpoint m3/min, rpm setpoint, weight on bit wanted?)
SETPOINTS = {
    "drill": (FLOW, RPM, True), "pickup": (FLOW, RPM, False), "pumpoff": (0.0, 0.0, False),
    "slips": (0.0, 0.0, False), "pumpon": (FLOW, RPM, False), "tag": (FLOW, RPM, True),
    "flowcheck": (0.0, 0.0, False), "shutin": (0.0, 0.0, False), "circulate": (KILL_FLOW, 0.0, False),
}
CONNECTION = [("pickup", 4), ("pumpoff", 6), ("slips", 12), ("pumpon", 6), ("tag", 6)]
CHANNELS = ["bit_depth_m", "hole_depth_m", "wob_kn", "rpm", "torque_knm", "rop_m_h", "hookload_kn",
            "spp_kpa", "flow_in_m3_min", "flow_out_m3_min", "pit_volume_m3"]
DECIMALS = {"bit_depth_m": 2, "hole_depth_m": 2, "wob_kn": 1, "rpm": 1, "torque_knm": 2, "rop_m_h": 1,
            "hookload_kn": 1, "spp_kpa": 0, "flow_in_m3_min": 3, "flow_out_m3_min": 3, "pit_volume_m3": 3}


def _lag(x: float, sp: float, tau_s: float) -> float:
    return x + (sp - x) * (1.0 - math.exp(-DT_S / tau_s))


def simulate(seed: int, traj, gas_top_md: float | None, spec=None, model: GeoModel | None = None) -> tuple[dict, dict]:
    """Return (columns, meta). columns include time_utc (datetime64[s]) and the CHANNELS arrays.

    spec (spec.WellSpec) sets shoe, TD, start time and whether the kick is planted; None = standalone SW-1.
    gas_top_md None (or spec.kick False) means no kick-like event."""
    rng = rng_for(seed, "drilling")
    model = model or GeoModel()
    shoe = SHOE_MD if spec is None else spec.shoe_md
    td = TD_MD if spec is None else spec.td_md
    t0 = START_TIME if spec is None else np.datetime64(spec.drill_start)
    plant_kick = gas_top_md is not None and (spec is None or spec.kick)
    kick_md = gas_top_md + 4.0 if plant_kick else np.inf
    flat = model.flat
    rows: list[tuple] = []
    S = dict(hole=shoe, bit=shoe, flow=0.0, rpm=0.0, wob=0.0, spp=0.0, hl=0.0, pit=PIT_START,
             balloon=0.0, influx=0.0, excess=0.0, wob_nom=90.0, ar=0.0, add_left=0.0, rop=0.0,
             mode="", i=0, shut_pit_drain=0.0)
    ev = {"connections": [], "mud_additions": [], "kick": {}}

    def stamp(name: str):
        return str(t0 + np.timedelta64(int(S["i"] * DT_S), "s"))

    def tick(mode: str, bit_target: float | None = None, steps_left: int = 1) -> None:
        if mode != S["mode"]:
            if mode == "pumpoff":
                S["balloon"] = 0.35       # flowback of compressed / ballooned mud
            elif mode == "pumpon":
                S["balloon"] = -0.30      # mud being taken back as pressure returns
            elif mode == "flowcheck":
                S["balloon"] = 0.30
            S["mode"] = mode
        f_sp, rpm_sp, wob_on = SETPOINTS[mode]
        if S["i"] % 60 == 0:
            S["wob_nom"] = float(np.clip(S["wob_nom"] + rng.normal(0, 3.0), 60.0, 120.0))
        S["flow"] = _lag(S["flow"], f_sp, 8.0)
        S["rpm"] = _lag(S["rpm"], rpm_sp, 12.0)
        S["wob"] = _lag(S["wob"], S["wob_nom"] if wob_on else 0.0, 15.0)
        if bit_target is not None:   # bit moves linearly to the target over the remaining steps
            S["bit"] += (bit_target - S["bit"]) / steps_left
        S["balloon"] *= math.exp(-DT_S / 60.0)

        b = S["bit"]
        bed = model.beds[int(model.bed_index(traj.tvd(b)) if flat else
                             model.bed_index(traj.tvd(b), traj.north_at(b), traj.east_at(b)))]
        S["ar"] = 0.98 * S["ar"] + 0.03 * rng.standard_normal()
        on_bottom = mode == "drill" and S["wob"] > 5.0
        rop_true = 0.0
        if on_bottom:
            rop_true = bed.rop_m_h * (S["wob"] / 90.0) ** 0.8 * (max(S["rpm"], 1.0) / RPM) ** 0.5 * math.exp(S["ar"])
            S["hole"] += rop_true * DT_S / 3600.0
            S["bit"] = S["hole"]
        S["rop"] = rop_true

        # kick influx (kick-like event): ramps while drilling, persists through the flow check
        if ev["kick"].get("armed"):
            if mode in ("drill", "pickup", "flowcheck"):
                S["influx"] = _lag(S["influx"], 0.30, 150.0)
            else:
                S["influx"] = 0.0
        shut = mode == "shutin"
        q_out = 0.0 if shut else S["flow"] + S["balloon"] + S["influx"]
        q_in = S["flow"]
        S["excess"] += (0.0 if shut else S["influx"]) * DT_S / 60.0
        S["pit"] += (q_out - q_in) * DT_S / 60.0 - S["rop"] * A_HOLE * DT_S / 3600.0
        if mode == "circulate":     # gas vented at the choke / degasser: simplified return to baseline
            drain = S["shut_pit_drain"]
            S["pit"] -= drain
            S["excess"] = max(0.0, S["excess"] - drain)
        if S["add_left"] > 0:       # mud addition from the mixing pit
            d = min(MUD_ADD_M3 / 18.0, S["add_left"])
            S["pit"] += d
            S["add_left"] -= d
        elif S["pit"] < PIT_LOW and mode == "drill":
            S["add_left"] = MUD_ADD_M3
            ev["mud_additions"].append(stamp("add"))

        spp_t = (14000.0 + 5.5 * (S["bit"] - shoe)) * (S["flow"] / FLOW) ** 1.8
        if mode == "circulate":
            spp_t += SIDPP_KPA
        if shut:
            spp_t = SIDPP_KPA
        spp_t -= 500.0 * S["influx"] / 0.30 * (S["flow"] / FLOW)   # light influx unloads the annulus
        S["spp"] = _lag(S["spp"], spp_t, 12.0)
        hl_off = 320.0 + 0.30 * S["bit"]
        S["hl"] = _lag(S["hl"], 300.0 if mode == "slips" else hl_off - S["wob"], 8.0)
        torque = 0.0
        if S["rpm"] > 5.0:
            torque = (3.0 + 0.0065 * (S["bit"] - shoe)) * (S["rpm"] / RPM) ** 0.3 + 0.05 * S["wob"]

        rows.append((
            min(S["bit"] + rng.normal(0, 0.01), S["hole"]), S["hole"], max(S["wob"] + rng.normal(0, 1.5), 0.0) if S["wob"] > 0.5 else abs(rng.normal(0, 0.2)),
            max(S["rpm"] + rng.normal(0, 1.0), 0.0) if S["rpm"] > 0.5 else 0.0,
            max(torque + rng.normal(0, 0.25), 0.0) if torque > 0 else abs(rng.normal(0, 0.05)),
            max(rop_true + rng.normal(0, 1.0), 0.0) if rop_true > 0 else 0.0,
            S["hl"] + rng.normal(0, 4.0), max(S["spp"] + rng.normal(0, 40.0), 0.0),
            max(S["flow"] + rng.normal(0, 0.008), 0.0), max(q_out + rng.normal(0, 0.012), 0.0),
            S["pit"] + rng.normal(0, 0.02),
        ))
        S["i"] += 1

    def run(mode: str, n: int, bit_target: float | None = None) -> None:
        for k in range(n):
            tick(mode, bit_target, n - k)

    # warm-up: pumps on, bit on bottom; settle the filters
    S["flow"], S["spp"], S["hl"] = FLOW, 14000.0, 320.0 + 0.30 * shoe
    run("tag", 12)
    kick_done = not plant_kick
    target = shoe + STAND_M
    while S["hole"] < td:
        while S["hole"] < min(target, td):
            tick("drill")
            if not kick_done and S["hole"] >= kick_md:
                kick_done = True
                k = ev["kick"]
                k.update(armed=True, onset=stamp("on"), hole_depth_md=round(S["hole"], 2), pit_start=S["pit"])
                while S["excess"] < DETECT_GAIN_M3:   # drilling continues until the crew sees the gain
                    tick("drill")
                k["detected"] = stamp("det")
                run("pickup", 4, S["hole"] - STEP_UP_M)
                k["flow_check_start"] = stamp("fc")
                run("flowcheck", 48)
                k["shut_in_start"] = stamp("si")
                k["pit_peak"] = S["pit"]
                run("shutin", 150)
                k["circulation_start"] = stamp("ci")
                S["shut_pit_drain"] = S["excess"] / 270.0
                run("circulate", 270)
                k["shut_in_end"] = stamp("end")
                k["armed"] = False
                S["influx"] = 0.0
                run("tag", 6, S["hole"])
        if S["hole"] >= td:
            break
        ev["connections"].append({"start": stamp("c"), "hole_depth_md": round(S["hole"], 2)})
        for mode, n in CONNECTION:
            if mode == "pickup":
                run(mode, n, S["hole"] - STEP_UP_M)
            elif mode == "tag":
                run(mode, n, S["hole"])
            else:
                run(mode, n)
        target = S["hole"] + STAND_M
    run("pickup", 6, S["hole"] - STEP_UP_M)   # off bottom at TD
    run("pumpoff", 12)

    arr = np.array(rows, dtype=float)
    cols = {name: np.round(arr[:, j], DECIMALS[name]) for j, name in enumerate(CHANNELS)}
    cols["time_utc"] = t0 + (np.arange(arr.shape[0]) * int(DT_S)).astype("timedelta64[s]")
    if not plant_kick:
        ev["kick"] = None
        return cols, ev
    k = ev["kick"]
    imb = cols["flow_out_m3_min"] - cols["flow_in_m3_min"]
    pumps_on = cols["flow_in_m3_min"] > 1.0
    k["max_flow_imbalance_pumps_on_m3_min"] = round(float(np.max(imb[pumps_on])), 3)
    k["max_flow_imbalance_m3_min"] = round(float(np.max(imb)), 3)
    k["gas_top_md"] = round(gas_top_md, 2)
    k.pop("armed", None)
    return cols, ev
