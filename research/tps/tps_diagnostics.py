"""Offline TPS observation helpers. Not an ECU fault authority or hardware driver."""
from math import isfinite
from typing import Optional

THRESHOLD_V = 1.2  # historical VST reference, not ECU comparator
TARGET = "1994_B230FB_935_175"

def _valid(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and isfinite(v)

def classify(v: Optional[float], *, uncertainty_v: float = 0.0) -> str:
    if not _valid(uncertainty_v) or uncertainty_v < 0:
        raise ValueError("uncertainty must be finite and nonnegative")
    if not _valid(v) or v < 0:
        return "UNKNOWN"
    if v + uncertainty_v < THRESHOLD_V:
        return "CLOSED_REFERENCE"
    if v - uncertainty_v > THRESHOLD_V:
        return "OPEN_REFERENCE"
    return "INDETERMINATE"

def observe(lh_v=None, ezk_v=None, *, wot_v=None, uncertainty_v=0.0,
            comparable=False, profile=TARGET):
    """comparable requires synchronized, valid references and powered ECU.
    A mismatch is an observation, not identification of a failed component.
    """
    if profile != TARGET:
        raise ValueError("unsupported profile")
    lh = classify(lh_v, uncertainty_v=uncertainty_v)
    ezk = classify(ezk_v, uncertainty_v=uncertainty_v)
    valid = {"CLOSED_REFERENCE", "OPEN_REFERENCE"}
    comparison = "NOT_EVALUABLE"
    if comparable and lh in valid and ezk in valid:
        comparison = "AGREE" if lh == ezk else "MISMATCH_CANDIDATE"
    return {"lh_idle": lh, "ezk_idle": ezk, "comparison": comparison,
            "wot_observation": classify(wot_v, uncertainty_v=uncertainty_v),
            "wot_missing_fault_enabled": False, "vehicle_verified": False,
            "hardware_connection_approved": False}

def loading_drop_v(source_v, source_ohm, input_ohm, channels=2):
    """Linear Thevenin model; excludes leakage, capacitance and faults."""
    if not all(_valid(x) for x in (source_v, source_ohm, input_ohm)):
        raise ValueError("finite numeric values required")
    if source_v < 0 or source_ohm < 0 or input_ohm <= 0:
        raise ValueError("invalid voltage or resistance")
    if type(channels) is not int or channels < 1:
        raise ValueError("positive channel count required")
    return source_v * source_ohm / (source_ohm + input_ohm / channels)
