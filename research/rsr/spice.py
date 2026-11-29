"""Synthetic relay fixtures. All numerical electrical parameters are hypotheses in SI units."""
from ctypes import (CDLL, CFUNCTYPE, POINTER, Structure, c_char_p, c_double,
                    c_int, c_short, c_void_p)
from ctypes.util import find_library
from dataclasses import dataclass
import numpy as np


@dataclass(frozen=True)
class Fixture:
    topology: str = "na"
    fault: str = "normal"
    supply: float = 13
    source_r: float = 0.08
    series_r: float = 1.5
    injector_r: float = 15
    injector_l: float = 0.004
    bias: str = "pulldown"
    clamp: str = "avalanche"
    width_ms: float = 1.8
    suppression: str = "diode"


PINS = ("lh4", "lh9", "lh18", "lh20", "lh21", "lh35", "d1", "lh17")
ADC = tuple("adc"+k for k in PINS)
TRUTH = ("contactout", "feed", "pumpout", "arm", "gate")


def netlist(p):
    if p.topology not in {"na", "turbo"}:
        raise ValueError("unknown topology")
    na = p.topology == "na"
    f = p.fault
    key = "PWL(0 1 15m 1 15.02m 0)" if f in {"key_off", "welded"} else "1"
    rpm = "0" if f in {"no_rotation","crank_no_signal"} else "PULSE(0 5 .7m 5u 5u 1.5m 3.7m)"
    inj = "0" if f in {"fuel_cut","no_rotation","crank_no_signal","driver_open"} else (
        f"PULSE(0 5 2m 5u 5u {p.width_ms}m 5m)")
    rc = p.series_r if f in {"contact_r","multiple"} else 0.02
    rs = p.series_r if f == "socket_r" else 0.02
    rw = p.series_r if f == "wire_r" else 0.02
    if f == "contact_open":
        rc = 1e9
    supply = str(p.supply)
    if f in {"common_sag","crank_no_signal"}:
        supply = f"PWL(0 {p.supply} 10m {p.supply} 12m {p.supply-3} 20m {p.supply-3} 22m {p.supply})"
    command = "PWL(0 1 11m 1 11.02m 0 19m 0 19.02m 1)" if f == "ecu_reset" else "1"
    ground = "PWL(0 0 10m 0 10.02m 1.1 20m 1.1 20.02m 0)" if f == "ground_shift" else "0"
    bias = {"pullup":"lh4 22k", "pulldown":"lh17 22k", "leak":"lh17 10meg", "backfeed":"lh35 2.2k"}[p.bias]
    coil_hi, coil_lo = ("lh4","lh21") if na else ("lh9","0")
    switched = "moving" if f=="bounce" else "contactout"
    lines = [
        "RSR v1 synthetic fixture",
        ".options method=gear reltol=0.0002 abstol=1e-10",
        f"Vbat source 0 {supply}", f"Rsource source lh4 {p.source_r}",
        f"Vkey key 0 {key}", "Bign lh35 0 V=V(lh4)*V(key)",
        f"Vcmd command 0 {command}", "Bcmd req 0 V=5*V(key)*V(command)",
        f"Vground lh17 0 {ground}",  # 0 is the model LH5 reference
        "Ssystem lh21 lh17 req 0 drv", "R21 lh4 lh21 10k",
        "Bmain main_ctrl 0 V=V(lh4)-V(lh21)",
        f"Vrpm rpmwave 0 {rpm}", "Brpm d1 0 V=V(key)*V(command)*V(rpmwave)",
        f"Vinj injwave 0 {inj}", "Bgate gate 0 V=V(key)*V(command)*V(injwave)",
        "Sinj lh18 lh17 gate 0 drv", "Rdriverleak lh18 lh17 100meg", f"Rbias lh18 {bias}",
        "Vclamp rail lh17 36" if p.clamp=="avalanche" else "Rrail rail feed 0.01",
        "Dfly lh18 rail diode", "Dnegative lh17 lh18 diode", ".model diode D(Is=1n Rs=0.12)",
        ".model drv SW(Ron=0.07 Roff=1G Vt=2 Vh=0.15)",
        ".model contact SW(Ron=0.005 Roff=1G Vt=1 Vh=0.15)",
        ".model coilcontact SW(Ron=0.005 Roff=1G Vt=0.046 Vh=0.012)",
        f"Rwire lh4 presocket {rw}", f"Rsocket presocket precontact {rs}",
        f"Rcontact precontact blade {rc}",
        "Rclosed blade contactout 0.005" if f=="welded" else f"Srelay blade {switched} arm 0 coilcontact",
        f"Rcoil {coil_hi} winding {1e8 if f=='coil_open' else 85}", "Lcoil winding sense 40m",
        f"Vcoil sense {coil_lo} 0", "Bcoil drive_arm 0 V=I(Vcoil)", "Rlag drive_arm arm 1k", "Clag arm 0 0.3u",
        "Rhold contactout 0 20meg", "Rsystemload lh9 0 160",
        f"Dcoil {coil_lo} {coil_hi} diode" if p.suppression=="diode" else f"Rdamp {coil_hi} {coil_lo} 680",
    ]
    if na:
        lines.append("R9 contactout lh9 "+("1G" if f=="lh9_open" else "0.02"))
    else:
        lines.extend(["Smain lh4 mainfeed main_ctrl 0 contact",
                      "Rmain mainfeed lh9 "+("1G" if f=="main_open" else "0.02")])
    if f == "bounce":
        lines.extend(["Vbounce bounce 0 PWL(0 5 14m 5 14.01m 0 14.30m 0 14.31m 5 14.49m 5 14.50m 0 15m 0 15.01m 5)",
                      "Sbounce moving contactout bounce 0 contact"])
    lines.append("Rbranch contactout feed "+("1G" if f == "feed_open" else "0.02"))
    bank = "feed"
    if not na:
        bank = "ballast_in"
        lines.append("Rballastlead feed ballast_in "+("1G" if f=="ballast_common_open" else "0.02"))
    for n in range(4):
        resistance = 1e8 if f=="one_injector" and n==0 else p.injector_r*(1+n*0.006)
        lines.extend([f"Rb{n} {bank} i{n} {0.01 if na else 5.5}", f"Rinj{n} i{n} j{n} {resistance}",
                      f"Linj{n} j{n} lh18 {p.injector_l}"])
    pump = "0" if f in {"pump_request_off","multiple"} else "V(req)"
    for ch in PINS:
        lines.extend([f"Rtop{ch} {ch} adc{ch} 900k", f"Rbottom{ch} adc{ch} 0 100k",
                      f"Cfilter{ch} adc{ch} 0 100p"])
    lines.extend([f"Bpump pc 0 V={pump}", "Spumpdriver lh20 lh17 pc 0 drv", "Rpumpcoil lh9 lh20 100",
                  "Bpumparm pact 0 V=V(lh9)-V(lh20)", "Spumpcontact lh4 pblade pact 0 contact",
                  "Rpcontact pblade pumpout "+("1G" if f=="pump_open" else "0.02"),
                  "Rpump pumpout 0 6", "Cinj lh18 lh17 1n",
                  ".save time "+" ".join(f"v({x})" for x in (*PINS,*TRUTH,*ADC)),
                  ".tran 10u 32m 0 20u", ".end"])
    return "\n".join(lines)+"\n"


class Vector(Structure):
    _fields_ = [("name",c_char_p), ("type",c_int), ("flags",c_short),
                ("real",POINTER(c_double)), ("complex",c_void_p), ("length",c_int)]


class Simulator:
    """Synchronous shared ngspice, one instance per process."""
    def __init__(self):
        lib = find_library("ngspice")
        if not lib:
            raise RuntimeError("libngspice is required")
        self.lib = CDLL(lib)
        self.log = []
        callback = CFUNCTYPE(c_int, c_char_p, c_int, c_void_p)
        def capture(message, _id, _user):
            self.log.append(message.decode(errors="replace"))
            return 0
        self.callback = callback(capture)
        self.lib.ngSpice_Init.argtypes = [callback, *([c_void_p]*6)]
        self.lib.ngSpice_Circ.argtypes = [POINTER(c_char_p)]
        self.lib.ngSpice_Command.argtypes = [c_char_p]
        self.lib.ngGet_Vec_Info.argtypes = [c_char_p]
        self.lib.ngGet_Vec_Info.restype = POINTER(Vector)
        if self.lib.ngSpice_Init(self.callback, None, None, None, None, None, None):
            raise RuntimeError("ngspice init failed")

    def run(self, deck):
        self.log.clear()
        data = [line.encode() for line in deck.splitlines()]
        encoded = (c_char_p*(len(data)+1))(*data,None)
        if self.lib.ngSpice_Circ(encoded) or self.lib.ngSpice_Command(b"run"):
            raise RuntimeError("\n".join(self.log))
        def read(name):
            vec = self.lib.ngGet_Vec_Info(name.encode())
            if not vec or not vec.contents.real or vec.contents.length<2:
                raise RuntimeError(f"missing {name}: {self.log[-8:]}")
            return np.ctypeslib.as_array(vec.contents.real,shape=(vec.contents.length,)).copy()
        try:
            result = {k:read(k) for k in ("time",*PINS,*TRUTH,*ADC)}
            t = result["time"]
            if (t[-1] < 0.032-1e-10 or np.any(np.diff(t)<=0) or
                    any(len(v)!=len(t) or not np.isfinite(v).all() for v in result.values())):
                raise RuntimeError(f"incomplete transient: {self.log[-12:]}")
            return result
        finally:
            self.lib.ngSpice_Command(b"destroy all")
            self.lib.ngSpice_Command(b"remcirc")
