"""
VOLVO 940 LH 2.4 - Windows PC Monitor
Protocol: LH24 v2.0 over USB Serial, 115200 baud
Dependency: pyserial

Install:
    py -m pip install pyserial

Run:
    py lh24_pc_monitor.py

This is a first functional receiver/logger UI. It does not claim to diagnose
faults automatically. It records raw values and flags for later analysis.
"""

import csv
import queue
import threading
import time
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    serial = None
    list_ports = None

BAUD = 115200
PROTOCOL_HEADER = "#LH24,2,115200"
FIELD_NAMES = [
    "sequence", "timestamp_ms", "maf_mV", "ect_mV",
    "o2_mV", "rpm", "flags"
]

FLAG_NAMES = {
    0x01: "RPM not valid / stale",
    0x02: "Sampling schedule overrun",
}


class LH24Monitor:
    def __init__(self, root):
        self.root = root
        self.root.title("VOLVO 940 GL - LH 2.4 Diagnostic Monitor v2.0")
        self.root.geometry("940x650")
        self.root.minsize(780, 560)

        self.serial_port = None
        self.reader_thread = None
        self.stop_event = threading.Event()
        self.rx_queue = queue.Queue()
        self.csv_file = None
        self.csv_writer = None
        self.csv_path = None
        self.connected = False
        self.header_seen = False
        self.last_sequence = None
        self.received_count = 0
        self.bad_lines = 0
        self.session_start = None
        self.history = {"maf": [], "ect": [], "o2": [], "rpm": []}
        self.max_points = 180

        self._build_ui()
        self.refresh_ports()
        self.root.after(100, self.process_queue)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def _build_ui(self):
        top = ttk.Frame(self.root, padding=10)
        top.pack(fill="x")

        ttk.Label(top, text="COM port:").pack(side="left")
        self.port_var = tk.StringVar()
        self.port_combo = ttk.Combobox(top, textvariable=self.port_var, width=14, state="readonly")
        self.port_combo.pack(side="left", padx=(5, 8))

        ttk.Button(top, text="Refresh", command=self.refresh_ports).pack(side="left")
        self.connect_btn = ttk.Button(top, text="Connect", command=self.connect)
        self.connect_btn.pack(side="left", padx=8)

        self.status_var = tk.StringVar(value="Disconnected")
        ttk.Label(top, textvariable=self.status_var).pack(side="right")

        values = ttk.Frame(self.root, padding=(10, 0, 10, 8))
        values.pack(fill="x")
        self.value_vars = {}
        cards = [
            ("RPM", "rpm", " rpm"),
            ("MAF", "maf", " V"),
            ("ECT", "ect", " V"),
            ("O2", "o2", " V"),
        ]
        for title, key, suffix in cards:
            frame = ttk.LabelFrame(values, text=title, padding=10)
            frame.pack(side="left", fill="both", expand=True, padx=4)
            var = tk.StringVar(value="—")
            self.value_vars[key] = (var, suffix)
            ttk.Label(frame, textvariable=var, font=("Segoe UI", 20, "bold")).pack()

        info = ttk.Frame(self.root, padding=(10, 0, 10, 6))
        info.pack(fill="x")
        self.info_var = tk.StringVar(value="Waiting for device.")
        ttk.Label(info, textvariable=self.info_var).pack(side="left")
        self.record_btn = ttk.Button(info, text="Start CSV Recording", command=self.toggle_record, state="disabled")
        self.record_btn.pack(side="right")

        graph_frame = ttk.LabelFrame(self.root, text="Recent signal history (scaled display)", padding=8)
        graph_frame.pack(fill="both", expand=True, padx=10, pady=6)
        self.canvas = tk.Canvas(graph_frame, background="#101820", highlightthickness=0, height=300)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _e: self.draw_graph())

        bottom = ttk.Frame(self.root, padding=10)
        bottom.pack(fill="x")
        self.diag_var = tk.StringVar(value="No diagnostic assessment yet.")
        ttk.Label(bottom, textvariable=self.diag_var, wraplength=900).pack(anchor="w")

        footer = ttk.Frame(self.root, padding=(10, 0, 10, 10))
        footer.pack(fill="x")
        self.stats_var = tk.StringVar(value="Samples: 0 | Invalid lines: 0")
        ttk.Label(footer, textvariable=self.stats_var).pack(side="left")
        ttk.Label(footer, text="Read-only logger • LH24 protocol v2.0").pack(side="right")

    def refresh_ports(self):
        if list_ports is None:
            self.status_var.set("pyserial not installed")
            return
        ports = [p.device for p in list_ports.comports()]
        self.port_combo["values"] = ports
        if ports and self.port_var.get() not in ports:
            self.port_var.set(ports[0])

    def connect(self):
        if serial is None:
            messagebox.showerror("Missing dependency", "Install pyserial:\npy -m pip install pyserial")
            return
        port = self.port_var.get().strip()
        if not port:
            messagebox.showwarning("Select port", "Select the Arduino COM port first.")
            return
        try:
            self.serial_port = serial.Serial(port, BAUD, timeout=0.25)
            # Opening a Nano serial port commonly resets the board.
            self.header_seen = False
            self.stop_event.clear()
            self.reader_thread = threading.Thread(target=self.reader_loop, daemon=True)
            self.reader_thread.start()
            self.connected = True
            self.connect_btn.configure(text="Disconnect", command=self.disconnect)
            self.record_btn.configure(state="normal")
            self.status_var.set(f"Connected to {port}; waiting for LH24 header")
        except Exception as exc:
            messagebox.showerror("Serial connection failed", str(exc))

    def disconnect(self):
        self.stop_event.set()
        self.connected = False
        if self.serial_port:
            try:
                self.serial_port.close()
            except Exception:
                pass
        self.serial_port = None
        self.connect_btn.configure(text="Connect", command=self.connect)
        self.record_btn.configure(state="disabled")
        self.status_var.set("Disconnected")
        self.close_recording()

    def reader_loop(self):
        while not self.stop_event.is_set():
            try:
                raw = self.serial_port.readline()
                if not raw:
                    continue
                line = raw.decode("ascii", errors="replace").strip()
                if line:
                    self.rx_queue.put(line)
            except Exception as exc:
                self.rx_queue.put(("ERROR", str(exc)))
                break

    def process_queue(self):
        try:
            while True:
                item = self.rx_queue.get_nowait()
                if isinstance(item, tuple) and item[0] == "ERROR":
                    self.status_var.set("Serial read error: " + item[1])
                    continue
                self.process_line(item)
        except queue.Empty:
            pass
        self.root.after(100, self.process_queue)

    def process_line(self, line):
        if line.startswith("#LH24,"):
            if line != PROTOCOL_HEADER:
                self.status_var.set("Unsupported device/protocol: " + line)
                return
            self.header_seen = True
            self.status_var.set("Connected • LH24 protocol v2.0")
            return

        if line.startswith("#"):
            return

        parts = line.split(",")
        if len(parts) != 8 or parts[0] != "D":
            self.bad_lines += 1
            self.update_stats()
            return

        try:
            row = {
                "sequence": int(parts[1]),
                "timestamp_ms": int(parts[2]),
                "maf_mV": int(parts[3]),
                "ect_mV": int(parts[4]),
                "o2_mV": int(parts[5]),
                "rpm": int(parts[6]),
                "flags": int(parts[7]),
            }
        except ValueError:
            self.bad_lines += 1
            self.update_stats()
            return

        if not self.header_seen:
            self.status_var.set("Data received without recognized LH24 v2.0 header")
            return

        self.received_count += 1
        if self.last_sequence is not None:
            expected = (self.last_sequence + 1) & 0xFFFFFFFF
            if row["sequence"] != expected:
                self.status_var.set(
                    f"Sequence discontinuity: expected {expected}, received {row['sequence']}"
                )
        self.last_sequence = row["sequence"]

        maf = row["maf_mV"] / 1000.0
        ect = row["ect_mV"] / 1000.0
        o2 = row["o2_mV"] / 1000.0
        rpm = row["rpm"]

        self.value_vars["rpm"][0].set(f"{rpm:,}")
        self.value_vars["maf"][0].set(f"{maf:.3f}")
        self.value_vars["ect"][0].set(f"{ect:.3f}")
        self.value_vars["o2"][0].set(f"{o2:.3f}")

        self.history["maf"].append(maf)
        self.history["ect"].append(ect)
        self.history["o2"].append(o2)
        self.history["rpm"].append(rpm)
        for key in self.history:
            self.history[key] = self.history[key][-self.max_points:]

        if self.csv_writer:
            self.csv_writer.writerow([
                row["sequence"], row["timestamp_ms"], row["maf_mV"],
                row["ect_mV"], row["o2_mV"], row["rpm"], row["flags"]
            ])
            self.csv_file.flush()

        self.update_diagnostic_text(row)
        self.update_stats()
        self.draw_graph()

    def update_diagnostic_text(self, row):
        flags = row["flags"]
        messages = [name for bit, name in FLAG_NAMES.items() if flags & bit]
        if messages:
            self.diag_var.set("DATA QUALITY NOTICE: " + "; ".join(messages))
        else:
            self.diag_var.set(
                "No firmware quality flags. This is not a declaration that the engine is fault-free."
            )

    def update_stats(self):
        self.stats_var.set(
            f"Samples: {self.received_count} | Invalid lines: {self.bad_lines}"
        )

    def toggle_record(self):
        if self.csv_writer:
            self.close_recording()
            self.record_btn.configure(text="Start CSV Recording")
            return

        default_name = "LH24_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".csv"
        path = filedialog.asksaveasfilename(
            title="Save LH24 session",
            defaultextension=".csv",
            initialfile=default_name,
            filetypes=[("CSV files", "*.csv")]
        )
        if not path:
            return
        try:
            self.csv_path = Path(path)
            self.csv_file = self.csv_path.open("w", newline="", encoding="utf-8")
            self.csv_writer = csv.writer(self.csv_file)
            self.csv_writer.writerow(FIELD_NAMES)
            self.record_btn.configure(text="Stop CSV Recording")
            self.status_var.set("Recording: " + str(self.csv_path))
        except Exception as exc:
            self.close_recording()
            messagebox.showerror("CSV error", str(exc))

    def close_recording(self):
        if self.csv_file:
            try:
                self.csv_file.close()
            except Exception:
                pass
        self.csv_file = None
        self.csv_writer = None
        if hasattr(self, "record_btn"):
            self.record_btn.configure(text="Start CSV Recording")

    def draw_graph(self):
        c = self.canvas
        c.delete("all")
        w = max(c.winfo_width(), 10)
        h = max(c.winfo_height(), 10)
        left, right, top, bottom = 48, w - 12, 18, h - 28
        c.create_text(12, 12, anchor="nw", fill="#d8e2ea",
                      text="Recent samples • each trace independently normalized")
        for i in range(5):
            y = top + (bottom - top) * i / 4
            c.create_line(left, y, right, y, fill="#34434f")
        colors = {
            "maf": "#4db6ff", "ect": "#57d6a0",
            "o2": "#ffca66", "rpm": "#e58cff"
        }
        for key, data in self.history.items():
            if len(data) < 2:
                continue
            lo, hi = min(data), max(data)
            if hi - lo < 1e-9:
                hi = lo + 1.0
            points = []
            for i, val in enumerate(data):
                x = left + (right - left) * i / max(len(data) - 1, 1)
                y = bottom - (bottom - top) * (val - lo) / (hi - lo)
                points.extend((x, y))
            c.create_line(*points, fill=colors[key], width=2, smooth=False)
            c.create_text(right - 4, top + 14 * list(colors).index(key),
                          anchor="e", fill=colors[key], text=key.upper())

    def close(self):
        self.disconnect()
        self.root.destroy()


def main():
    root = tk.Tk()
    LH24Monitor(root)
    root.mainloop()


if __name__ == "__main__":
    main()
