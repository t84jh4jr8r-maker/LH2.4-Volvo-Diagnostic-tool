"""Offline reader for the versioned synthetic ADC fixture. No transport or target calibration."""
import argparse
import json
from pathlib import Path
from statistics import median
import struct
import zlib

CHANNELS = ("lh4","lh9","lh18","lh20","lh21","lh35","d1","lh17")
PROFILES = {"na":"lab-v1/1994-940-FB-AW-935-175", "turbo":"lab-v1/1994-940-FT-comparison"}
PERIOD_US = 50
N_FRAMES = 636
START_US = 100
UNCERTAINTY_US = 56  # sample interval + bounded fixture jitter and channel offset
SAG_V = 0.8  # predeclared discrimination target for the synthetic fixture only
REVIEW_SAG_V = 0.30  # exploratory floor from the first synthetic holdout
SUPPLY_DROP = "load_correlated_supply_drop"
POSSIBLE_SUPPLY_DROP = "possible_load_correlated_supply_drop"
ADC_MAX = 4095


def metadata(topology):
    return {"schema":"rsr-adc-v1", "profile":PROFILES[topology], "evidence":"SIMULATED",
            "live_enabled":False, "calibration":"fixture-v1", "reference":"model-LH5",
            "rate_hz":20000, "period_us":PERIOD_US, "count":N_FRAMES, "start_us":START_US,
            "time_unit":"us", "unit":"V", "adc_max":ADC_MAX, "max_jitter_us":2,
            "channels":[{"id":k, "min_v":-20 if k=="lh18" else -8,
                         "max_v":60 if k=="lh18" else 24,"offset_us":i*0.5}
                        for i,k in enumerate(CHANNELS)]}


def checksum(frame):
    # seq, device time, reset marker, valid mask, saturation mask, eight unsigned ADC codes
    return zlib.crc32(struct.pack("<IQBBB8H", *frame[:5], *frame[5]))


def unpack(raw):
    head = raw["header"]
    profile = next((k for k in PROFILES if head==metadata(k)), None)
    if profile is None:
        raise ValueError("profile_or_calibration")
    frames = raw["frames"]
    if not isinstance(frames,list) or len(frames)!=N_FRAMES:
        raise ValueError("incomplete_window")
    channels = {k:[] for k in CHANNELS}
    times = []
    for i,frame in enumerate(frames):
        seq,t,reset,valid,clipped,counts,crc = frame
        if (type(seq) is not int or type(t) is not int or seq!=i or
                abs(t-(START_US+i*PERIOD_US))>head["max_jitter_us"]):
            raise ValueError("sequence_or_clock")
        if reset or valid!=255 or clipped or checksum(frame)!=crc:
            raise ValueError("reset_validity_saturation_or_crc")
        if len(counts)!=len(CHANNELS) or any(type(x) is not int or not 0<=x<=ADC_MAX for x in counts):
            raise ValueError("adc_code")
        times.append(t)
        for ch,count in zip(head["channels"],counts):
            channels[ch["id"]].append(ch["min_v"]+count*(ch["max_v"]-ch["min_v"])/ADC_MAX)
    return profile,times,channels


def segments(mask):
    start = None
    for i,flag in enumerate([*mask,False]):
        if flag and start is None:
            start = i
        if not flag and start is not None:
            yield start,i
            start = None


def features(t,v):
    """Only complete, guarded pulses in the uninterrupted run with D1 edges."""
    rpm = [x>2.5 for x in v["d1"]]
    rises = [i for i in range(1,len(t)) if rpm[i] and not rpm[i-1]]
    low = [x<1.4 for x in v["lh18"]]
    pulses = []
    diff = [a-b for a,b in zip(v["lh4"],v["lh9"])]
    for a,b in segments(low):
        # Four samples for baseline/recovery, two samples for switching-edge exclusion.
        if a<7 or b+7>len(t) or b-a<9:
            continue
        if min(v["lh18"][a-7:a-2]+v["lh18"][b+2:b+7])<3:
            continue
        if not any(r<=a and t[a]-t[r]<5000 for r in rises):
            continue
        if not any(r>=b and t[r]-t[b]<5000 for r in rises):
            continue
        before = median(diff[a-7:a-2])
        during = median(diff[a+2:b-2])
        after = median(diff[b+2:b+7])
        pulses.append({"on_us":t[a], "off_us":t[b], "sag_v":during-before,
                       "recovery_residual_v":after-before, "uncertainty_us":UNCERTAINTY_US,
                       "buffer_seq":[a-7,b+6]})
    return rises,pulses


def event_order(first_us,second_us):
    """Order closed time intervals, using the fixture timing bound for scalar edges."""
    first_start, first_end = (first_us if isinstance(first_us, (tuple, list)) else
                              (first_us - UNCERTAINTY_US, first_us + UNCERTAINTY_US))
    second_start, second_end = (second_us if isinstance(second_us, (tuple, list)) else
                                 (second_us - UNCERTAINTY_US, second_us + UNCERTAINTY_US))
    if first_start > first_end or second_start > second_end:
        raise ValueError("event interval begins after it ends")
    if first_end < second_start:
        return "first_before_second"
    if second_end < first_start:
        return "second_before_first"
    return "overlap"


def analyze(raw):
    result = {"status":"INSUFFICIENT_DATA", "findings":[], "pulses":[],
              "evidence":"SOFTWARE_TESTED", "live_enabled":False}
    try:
        profile,t,v = unpack(raw)
    except (KeyError,ValueError,TypeError,IndexError,OverflowError,struct.error) as exc:
        result["reason"] = str(exc)
        return result

    def record(kind,a,b):
        result["findings"].append({"kind":kind, "interval_us":[t[a],t[b]],
                                   "uncertainty_us":UNCERTAINTY_US,
                                   "buffer_seq":[max(a-7,0),min(b+7,len(t)-1)]})

    for key,mask in (
        ("reference_shift",[abs(x)>0.4 for x in v["lh17"]]),
        ("ignition_low_or_key_off",[x<6 for x in v["lh35"]]),
        ("system_request_released",[x>4 for x in v["lh21"]]),
    ):
        for a,b in segments(mask):
            if b-a>=4:
                record(key,a,b-1)
    if result["findings"]:
        result["reason"] = "changing_operating_or_reference_state"
        return result
    if min(v["lh4"])<7:
        result["reason"] = "unqualified_supply"
        return result
    rises,pulses = features(t,v)
    if len(rises)<3:
        result["reason"] = "rotation_signal_unqualified"
        return result
    # Account for pump control voltage only when its coil supply is observable.
    for a,b in segments([x>4 and y>6 for x,y in zip(v["lh20"],v["lh9"])]):
        if b-a>=4:
            record("pump_control_voltage_high",a,b-1)
    for a,b in segments([x<2 and y<1.5 for x,y in zip(v["lh9"],v["lh21"])]):
        if b-a>=4:
            record("lh9_low_with_lh21_low",a,b-1)
    result["pulses"] = pulses
    if profile!="na":
        result["reason"] = "turbo_rsr_inference_locked"
        return result
    if len(pulses)<3:
        result["reason"] = "insufficient_qualified_pulses"
        return result
    recovered = [p for p in pulses if abs(p["recovery_residual_v"]) < 0.35]
    repeated = [p for p in recovered if p["sag_v"] > SAG_V]
    finding_kind = SUPPLY_DROP
    if len(repeated) < 3:
        repeated = [p for p in recovered if p["sag_v"] > REVIEW_SAG_V]
        finding_kind = POSSIBLE_SUPPLY_DROP
    if len(repeated)>=3:
        for p in repeated:
            result["findings"].append({"kind":finding_kind,
                                       "interval_us":[p["on_us"],p["off_us"]],
                                       "uncertainty_us":UNCERTAINTY_US,"buffer_seq":p["buffer_seq"]})
    result["status"] = "FIXTURE_WINDOW_EVALUATED"
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture",type=Path)
    args = parser.parse_args()
    print(json.dumps(analyze(json.loads(args.capture.read_text())),indent=2))
