"""Read-only diagnostics capability and input-channel requirements."""

from . import load_catalog


VST_OPERATIONS = {
    "read_dtc": "vst_dlc_dtm1_menu",
    "clear_dtc": "vst_dlc_dtm1_menu",
    "confirm_input": {"A2": "vst_dlc_lh24_dtm2_inputs", "A6": "vst_dlc_ez116k_dtm2_inputs"},
    "cycle_actuators": "vst_dlc_dtm3_documented",
    "individual_actuator": "vst_dlc_target_extended_features",
    "read_numeric_data": "vst_dlc_target_extended_features",
    "write_data": "vst_dlc_target_extended_features",
    "high_speed": "vst_dlc_historical_high_speed",
}


def _records():
    return {record["id"]: record for domain in load_catalog().values() for record in domain["records"]}


def vst_capabilities():
    """Report this build's offline capabilities separately from target support."""
    records = _records()
    vehicle = records["vehicle_b230fb_owner_profile"]["value"]
    routing = records["wiring_1994_dlc_routes"]["value"]
    modules = []
    for socket, part in (("A2", vehicle["fuel_ecu"]), ("A6", vehicle["ignition_ecu"])):
        operations = []
        for name, evidence in VST_OPERATIONS.items():
            evidence_id = evidence[socket] if isinstance(evidence, dict) else evidence
            operations.append({
                "operation": name,
                "target_support": "UNKNOWN",
                "live_implementation": "UNSUPPORTED",
                "enabled": False,
                "reference_id": records[evidence_id]["id"],
            })
        modules.append({
            "ecu_part_number": part, "socket": socket, "schematic_terminal": routing[socket],
            "operations": operations,
        })
    return {
        "vehicle": vehicle,
        "modules": modules,
        "offline": {
            "historical_monitor_reference": "SUPPORTED",
            "decode_recorded_flash": "SUPPORTED",
            "replay_saved_capture": "SUPPORTED",
        },
        "safety": {
            "vehicle_connection_approved": False,
            "direct_gpio_connection_approved": False,
            "active_diagnostic_commands_enabled": False,
            "dtc_clear_enabled": False,
            "adapter_pin_mapping_verified": False,
            "electrical_validation_required": True,
        },
    }


def channel_requirements():
    """Expand the common design template for each documented channel candidate."""
    records = _records()
    template = records["electrical_safety_channel_validation_template"]["value"]
    candidates = records["electrical_safety_channel_candidates"]["value"]
    channels = []
    seen = set()
    for candidate in candidates:
        name = candidate["channel_id"]
        if name in seen or not candidate["evidence_ids"] or set(candidate["evidence_ids"]) - records.keys():
            raise ValueError(f"invalid channel or evidence reference: {name}")
        seen.add(name)
        channels.append({**template, **candidate})
    return {"vehicle_connection_approved": False, "channels": channels}
