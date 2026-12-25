"""Synthetic metadata checks only. No device, model, data file or network is used."""

from copy import deepcopy


# These profiles illustrate semantics, not deployable robot configurations.
# Camera keys are model slots. A slot's name need not describe its physical mount.
PROFILES = {
    "fr3": {
        "action_dim": 4,
        "arm_action": "absolute_hand_tcp_xyz_m_in_base",
        "action_source": "next_measured_state",
        "gripper_model": "franka_hand",
        "gripper_unit": "m",
        "increasing_gripper": "opens",
        "stats_id": "synthetic-fr3-train",
        "views": {
            "base_0_rgb": {"mount": "exterior_1", "rotations_deg": []},
            "wrist_0_rgb": {"mount": "wrist", "rotations_deg": [180]},
        },
    },
    "gen3": {
        "action_dim": 8,
        "arm_action": "absolute_joint_positions_rad",
        "action_source": "synthetic_position_target",
        "gripper_model": "robotiq_2f_85",
        "gripper_unit": "closure_ratio",
        "increasing_gripper": "closes",
        "stats_id": "synthetic-gen3-train",
        "views": {
            "base_0_rgb": {"mount": "exterior_1", "rotations_deg": []},
            "left_wrist_0_rgb": {"mount": "wrist", "rotations_deg": []},
            "right_wrist_0_rgb": {"mount": "exterior_2", "rotations_deg": []},
        },
    },
    "xarm6": {
        "action_dim": 7,
        "arm_action": "absolute_joint_positions_rad",
        "action_source": "next_measured_state",
        "gripper_model": "ufactory_g2",
        "gripper_unit": "closure_ratio",
        "increasing_gripper": "closes",
        "stats_id": "synthetic-xarm6-train",
        "views": {
            "exterior_1": {"mount": "exterior_1", "rotations_deg": []},
            "exterior_2": {"mount": "exterior_2", "rotations_deg": []},
        },
    },
}

# A single virtual clock and an arbitrary test window, not hardware limits.
CLOCK = "synthetic-clock"
NOW_MS = 1_000
MAX_AGE_MS = 100


def sample_for(name):
    sample = deepcopy(PROFILES[name])
    for view in sample["views"].values():
        view.update(clock=CLOCK, captured_ms=NOW_MS - 10, available_ms=NOW_MS - 5)
    return sample


def check(name, sample):
    """Return incompatible or missing field paths, never a motion authorization."""
    expected = PROFILES[name]
    if not isinstance(sample, dict):
        return ["sample"]
    issues = []
    for key, value in expected.items():
        if key != "views" and (type(sample.get(key)) is not type(value) or sample[key] != value):
            issues.append(key)
    views = sample.get("views")
    if not isinstance(views, dict) or views.keys() != expected["views"].keys():
        return issues + ["views"]
    for slot, camera in expected["views"].items():
        prefix = f"views.{slot}"
        view = views[slot]
        if not isinstance(view, dict):
            issues.append(prefix)
            continue
        for key, value in camera.items():
            if view.get(key) != value:
                issues.append(f"{prefix}.{key}")
        # Comparing capture times across unrelated clocks would be meaningless.
        if view.get("clock") != CLOCK:
            issues.append(f"{prefix}.clock")
            continue
        stamp, ready = view.get("captured_ms"), view.get("available_ms")
        if type(stamp) is not int or stamp < 0:
            issues.append(f"{prefix}.captured_ms")
        elif type(ready) is not int or ready < 0:
            issues.append(f"{prefix}.available_ms")
        elif stamp > NOW_MS:
            issues.append(f"{prefix}.future")
        elif ready < stamp:
            issues.append(f"{prefix}.clock_order")
        elif ready > NOW_MS:
            issues.append(f"{prefix}.late_arrival")
        elif NOW_MS - stamp > MAX_AGE_MS:
            issues.append(f"{prefix}.stale")
    return issues


def cases():
    for name in PROFILES:
        yield name, "matching metadata", sample_for(name), []

    for name, label, changes in [
        ("fr3", "next measurement mislabeled as command", {"action_source": "command"}),
        ("gen3", "8D velocity command in a position slot", {
            "arm_action": "joint_velocities_rad_s", "action_source": "command"
        }),
        ("xarm6", "wrong action dimension", {"action_dim": 8}),
        ("fr3", "millimetres instead of metres", {"gripper_unit": "mm"}),
        ("xarm6", "reversed gripper", {"increasing_gripper": "opens"}),
        ("gen3", "wrong normalization", {"stats_id": "synthetic-other-train"}),
    ]:
        yield name, label, {**sample_for(name), **changes}, list(changes)

    for name, slot, key, value, reason in [
        ("gen3", "right_wrist_0_rgb", "mount", "wrist", "mount"),
        ("xarm6", "exterior_2", "mount", "exterior_1", "mount"),
        ("fr3", "wrist_0_rgb", "rotations_deg", [180, 180], "rotations_deg"),
        ("fr3", "base_0_rgb", "clock", "unrelated-clock", "clock"),
        ("fr3", "base_0_rgb", "captured_ms", NOW_MS + 1, "future"),
        ("gen3", "left_wrist_0_rgb", "available_ms", NOW_MS + 1, "late_arrival"),
        ("xarm6", "exterior_1", "available_ms", NOW_MS - 20, "clock_order"),
        ("fr3", "base_0_rgb", "captured_ms", NOW_MS - MAX_AGE_MS - 1, "stale"),
    ]:
        sample = sample_for(name)
        sample["views"][slot][key] = value
        yield name, f"{slot}.{key}={value}", sample, [f"views.{slot}.{reason}"]

    sample = sample_for("fr3")
    del sample["action_source"]
    yield "fr3", "missing action source", sample, ["action_source"]


def main():
    print("Synthetic metadata demo only. No hardware or model validation.")
    failed = 0
    for name, label, sample, expected in cases():
        issues = check(name, sample)
        result = "REJECT " + ", ".join(issues) if issues else "MATCH"
        print(f"{name:6} | {label} -> {result}")
        if issues != expected:
            failed += 1
            print(f"  UNEXPECTED result, expected issues {expected}")
    print(f"Unexpected results: {failed}")
    return int(failed != 0)


if __name__ == "__main__":
    raise SystemExit(main())
