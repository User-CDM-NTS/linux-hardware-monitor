#!/usr/bin/env python3

from py3nvml import py3nvml as nvml
import glob
import csv
import os
import signal
import time
from datetime import datetime


LOG_FILE = os.path.expanduser("~/hardware_monitor_log.csv")
SAMPLE_INTERVAL = 1.0

running = True


# ==============================================================
# SIGNAL HANDLING
# ==============================================================

def stop_monitor(signum, frame):
    global running
    running = False


signal.signal(signal.SIGINT, stop_monitor)
signal.signal(signal.SIGTERM, stop_monitor)


# ==============================================================
# GENERAL HELPERS
# ==============================================================

def read_file(path):
    try:
        with open(path, "r") as f:
            return f.read().strip()
    except (FileNotFoundError, PermissionError, OSError):
        return None


def mean(values):
    if not values:
        return None

    return sum(values) / len(values)


def format_runtime(seconds):
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)

    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def format_clock(mhz):
    if mhz is None:
        return "N/A"

    if mhz >= 1000:
        return f"{mhz / 1000:.2f} GHz"

    return f"{mhz:.0f} MHz"


def format_value(value, unit="", decimals=1):
    if value is None:
        return "N/A"

    return f"{value:.{decimals}f}{unit}"


# ==============================================================
# STATISTICS
# ==============================================================

class Statistics:

    def __init__(self, window_seconds=300):
        self.window_seconds = window_seconds
        self.values = []

    def set_window(self, window_seconds):
        self.window_seconds = window_seconds
        self._trim()

    def add(self, value, timestamp=None):

        if value is None:
            return

        if timestamp is None:
            timestamp = time.monotonic()

        self.values.append((timestamp, value))

        self._trim(timestamp)

    def _trim(self, now=None):

        if now is None:
            now = time.monotonic()

        cutoff = now - self.window_seconds

        self.values = [
            (timestamp, value)
            for timestamp, value in self.values
            if timestamp >= cutoff
        ]

    @property
    def current(self):

        if not self.values:
            return None

        return self.values[-1][1]

    @property
    def minimum(self):

        if not self.values:
            return None

        return min(value for _, value in self.values)

    @property
    def maximum(self):

        if not self.values:
            return None

        return max(value for _, value in self.values)

    @property
    def average(self):

        if not self.values:
            return None

        return mean(
            [value for _, value in self.values]
        )

# ==============================================================
# CPU INFORMATION
# ==============================================================

def get_cpu_name():

    cpuinfo = read_file("/proc/cpuinfo")

    if not cpuinfo:
        return "Unknown CPU"

    for line in cpuinfo.splitlines():

        if line.startswith("model name"):

            parts = line.split(":", 1)

            if len(parts) == 2:
                return parts[1].strip()

    return "Unknown CPU"


def get_cpu_temps():

    temps = {}

    for label_file in glob.glob(
        "/sys/class/hwmon/*/temp*_label"
    ):

        label = read_file(label_file)

        if not label:
            continue

        input_file = label_file.replace(
            "_label",
            "_input"
        )

        value = read_file(input_file)

        if value is None:
            continue

        try:
            temperature = float(value) / 1000.0
        except ValueError:
            continue

        # AMD Ryzen / AMD systems
        if label in (
            "Tctl",
            "Tdie",
            "Tccd1",
            "Tccd2",
        ):
            temps[label] = temperature

        # Intel coretemp driver
        elif label.startswith("Package id"):
            temps["Package"] = temperature

        elif label.startswith("Core "):
            temps[label] = temperature

    return temps


def get_cpu_temperature():

    temps = get_cpu_temps()

    # AMD
    if "Tctl" in temps:
        return temps["Tctl"]

    if "Tdie" in temps:
        return temps["Tdie"]

    # Intel
    if "Package" in temps:
        return temps["Package"]

    # Fallback
    if temps:
        return max(temps.values())

    return None


def get_cpu_utilization():

    stat = read_file("/proc/stat")

    if not stat:
        return None

    first_line = stat.splitlines()[0]

    values = first_line.split()

    if len(values) < 5:
        return None

    try:
        user = int(values[1])
        nice = int(values[2])
        system = int(values[3])
        idle = int(values[4])

        total = user + nice + system + idle

        if total == 0:
            return None

        return ((total - idle) / total) * 100.0

    except ValueError:
        return None


_previous_cpu = None


def get_cpu_utilization_delta():

    global _previous_cpu

    stat = read_file("/proc/stat")

    if not stat:
        return None

    first_line = stat.splitlines()[0]
    values = first_line.split()

    if len(values) < 5:
        return None

    try:

        user = int(values[1])
        nice = int(values[2])
        system = int(values[3])
        idle = int(values[4])

        total = user + nice + system + idle

        current = (total, idle)

        if _previous_cpu is None:
            _previous_cpu = current
            return None

        previous_total, previous_idle = _previous_cpu

        total_delta = total - previous_total
        idle_delta = idle - previous_idle

        _previous_cpu = current

        if total_delta <= 0:
            return None

        return (
            (total_delta - idle_delta)
            / total_delta
        ) * 100.0

    except ValueError:
        return None


def get_cpu_frequency():

    value = read_file(
        "/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq"
    )

    if value is not None:

        try:
            return float(value) / 1_000_000.0

        except ValueError:
            pass

    return None


# ==============================================================
# CPU POWER
# ==============================================================

CPU_ENERGY_FILE = "/sys/class/powercap/intel-rapl:0/energy_uj"

_cpu_power_last_energy = None
_cpu_power_last_time = None


def get_cpu_power():

    global _cpu_power_last_energy
    global _cpu_power_last_time

    try:

        with open(CPU_ENERGY_FILE, "r") as f:
            energy_uj = int(f.read().strip())

        current_time = time.monotonic()

        # First reading establishes our baseline.
        if _cpu_power_last_energy is None:

            _cpu_power_last_energy = energy_uj
            _cpu_power_last_time = current_time

            return None

        energy_delta = (
            energy_uj
            - _cpu_power_last_energy
        )

        time_delta = (
            current_time
            - _cpu_power_last_time
        )

        # Save current reading for the next calculation.
        _cpu_power_last_energy = energy_uj
        _cpu_power_last_time = current_time

        if time_delta <= 0:
            return None

        # Energy is in microjoules.
        # Power = energy / time.
        #
        # 1 microjoule / second = 1 microwatt
        # Therefore divide by 1,000,000 for watts.

        power_w = (
            energy_delta
            / time_delta
            / 1_000_000.0
        )

        # Protect against an invalid counter reading.
        if power_w < 0:
            return None

        return power_w

    except (
        OSError,
        ValueError,
        TypeError
    ):

        return None

# ==============================================================
# GPU IDENTIFICATION
# ==============================================================

GPU_VENDOR_NVIDIA = "NVIDIA"
GPU_VENDOR_AMD = "AMD"
GPU_VENDOR_INTEL = "Intel"
GPU_VENDOR_UNKNOWN = "Unknown"


def get_gpu_pci_devices():

    devices = []

    for device_path in glob.glob(
        "/sys/class/drm/card*/device"
    ):

        vendor_file = os.path.join(
            device_path,
            "vendor"
        )

        device_file = os.path.join(
            device_path,
            "device"
        )

        vendor_id = read_file(vendor_file)
        device_id = read_file(device_file)

        if vendor_id is None:
            continue

        if device_id is None:
            continue

        devices.append(
            {
                "path": device_path,
                "vendor_id": vendor_id.lower(),
                "device_id": device_id.lower(),
            }
        )

    return devices


def get_gpu_vendor():

    devices = get_gpu_pci_devices()

    for device in devices:

        vendor_id = device["vendor_id"]

        if vendor_id == "0x10de":
            return GPU_VENDOR_NVIDIA

        if vendor_id == "0x1002":
            return GPU_VENDOR_AMD

        if vendor_id == "0x8086":
            return GPU_VENDOR_INTEL

    return GPU_VENDOR_UNKNOWN


def get_gpu_pci_info():

    devices = get_gpu_pci_devices()

    if not devices:
        return None

    return devices[0]

def get_gpu_name(gpu=None):

    vendor = get_gpu_vendor()

    # ----------------------------------------------------------
    # NVIDIA
    # ----------------------------------------------------------

    if vendor == GPU_VENDOR_NVIDIA and gpu is not None:

        try:

            name = nvml.nvmlDeviceGetName(gpu)

            if isinstance(name, bytes):
                name = name.decode()

            return name

        except Exception:
            pass

    # ----------------------------------------------------------
    # Linux DRM fallback
    # ----------------------------------------------------------

    pci_info = get_gpu_pci_info()

    if pci_info is None:
        return "Unknown GPU"

    device_path = pci_info["path"]

    # ----------------------------------------------------------
    # Device name
    # ----------------------------------------------------------

    for name_file in (
        "product_name",
        "product",
    ):

        name_path = os.path.join(
            device_path,
            name_file
        )

        name = read_file(name_path)

        if name:
            return name

    # ----------------------------------------------------------
    # Unknown GPU
    # ----------------------------------------------------------

    return "Unknown GPU"

def get_gpu_vram_capacity(gpu=None):

    vendor = get_gpu_vendor()

    # ----------------------------------------------------------
    # NVIDIA
    # ----------------------------------------------------------

    if vendor == GPU_VENDOR_NVIDIA:

        if gpu is None:
            try:
                gpu = nvml.nvmlDeviceGetHandleByIndex(0)
            except Exception:
                return None

        try:

            memory = nvml.nvmlDeviceGetMemoryInfo(gpu)

            return memory.total / (1024 ** 3)

        except Exception:

            return None

    # ----------------------------------------------------------
    # AMD
    # ----------------------------------------------------------

    if vendor == GPU_VENDOR_AMD:

        _, total = get_amd_vram_usage()

        return total

    # ----------------------------------------------------------
    # Intel
    # ----------------------------------------------------------

    if vendor == GPU_VENDOR_INTEL:

        return get_intel_vram_capacity()

    return None


# ==============================================================
# GENERIC GPU INFORMATION
# ==============================================================

def get_gpu_temperature_generic():

    vendor = get_gpu_vendor()

    if vendor == GPU_VENDOR_NVIDIA:

        return get_gpu_temperature(
            nvml.nvmlDeviceGetHandleByIndex(0)
        )

    elif vendor == GPU_VENDOR_AMD:

        return get_amd_gpu_temperature()

    elif vendor == GPU_VENDOR_INTEL:

        return get_intel_gpu_temperature()

    return None

def get_gpu_utilization_generic(gpu=None):

    vendor = get_gpu_vendor()

    if vendor == GPU_VENDOR_NVIDIA:

        if gpu is None:
            try:
                gpu = nvml.nvmlDeviceGetHandleByIndex(0)
            except Exception:
                return None

        return get_gpu_utilization(gpu)

    elif vendor == GPU_VENDOR_AMD:

        return get_amd_gpu_utilization()

    elif vendor == GPU_VENDOR_INTEL:

        return get_intel_gpu_utilization()

    return None

def get_gpu_power_generic(gpu=None):

    vendor = get_gpu_vendor()

    if vendor == GPU_VENDOR_NVIDIA:

        if gpu is None:
            try:
                gpu = nvml.nvmlDeviceGetHandleByIndex(0)
            except Exception:
                return None

        return safe_power(gpu)

    elif vendor == GPU_VENDOR_AMD:

        return get_amd_gpu_power()

    elif vendor == GPU_VENDOR_INTEL:

        return get_intel_gpu_power()

    return None

def get_gpu_clock_generic(gpu=None):

    vendor = get_gpu_vendor()

    if vendor == GPU_VENDOR_NVIDIA:

        if gpu is None:
            try:
                gpu = nvml.nvmlDeviceGetHandleByIndex(0)
            except Exception:
                return None

        return safe_clock(
            gpu,
            nvml.NVML_CLOCK_GRAPHICS
        )

    elif vendor == GPU_VENDOR_AMD:

        return get_amd_gpu_clock()

    elif vendor == GPU_VENDOR_INTEL:

        return None

    return None

def get_gpu_memory_clock_generic(gpu=None):

    vendor = get_gpu_vendor()

    if vendor == GPU_VENDOR_NVIDIA:

        if gpu is None:
            try:
                gpu = nvml.nvmlDeviceGetHandleByIndex(0)
            except Exception:
                return None

        return safe_clock(
            gpu,
            nvml.NVML_CLOCK_MEM
        )

    elif vendor == GPU_VENDOR_AMD:

        # AMD memory-clock support can be added
        # when we implement the corresponding
        # sysfs interface.
        return None

    elif vendor == GPU_VENDOR_INTEL:

        return None

    return None

def get_vram_usage_generic(gpu=None):

    vendor = get_gpu_vendor()

    # ----------------------------------------------------------
    # NVIDIA
    # ----------------------------------------------------------

    if vendor == GPU_VENDOR_NVIDIA:

        if gpu is None:
            try:
                gpu = nvml.nvmlDeviceGetHandleByIndex(0)
            except Exception:
                return None, None

        try:
            memory = nvml.nvmlDeviceGetMemoryInfo(gpu)

            used = memory.used / (1024 ** 3)
            total = memory.total / (1024 ** 3)

            return used, total

        except Exception:
            return None, None

    # ----------------------------------------------------------
    # AMD
    # ----------------------------------------------------------

    elif vendor == GPU_VENDOR_AMD:

        return get_amd_vram_usage()

    # ----------------------------------------------------------
    # Intel
    # ----------------------------------------------------------

    elif vendor == GPU_VENDOR_INTEL:

        return None, get_intel_vram_capacity()

    return None, None

        # ==============================================================
        # AMD GPU INFORMATION
        # ==============================================================

def get_amd_gpu_temperature():

    if get_gpu_vendor() != GPU_VENDOR_AMD:
        return None

    hwmon = get_gpu_hwmon_path()

    if hwmon is None:
        return None

    # amdgpu normally exposes edge temperature as temp1_input.
    value = read_file(
        os.path.join(
            hwmon,
            "temp1_input"
        )
    )

    if value is None:
        return None

    try:
        return float(value) / 1000.0
    except ValueError:
        return None


def get_amd_gpu_power():

    if get_gpu_vendor() != GPU_VENDOR_AMD:
        return None

    hwmon = get_gpu_hwmon_path()

    if hwmon is None:
        return None

    for filename in (
        "power1_average",
        "power1_input",
    ):

        value = read_file(
            os.path.join(
                hwmon,
                filename
            )
        )

        if value is not None:

            try:
                return float(value) / 1_000_000.0
            except ValueError:
                pass

    return None


def get_amd_gpu_clock():

    if get_gpu_vendor() != GPU_VENDOR_AMD:
        return None

    pci_info = get_gpu_pci_info()

    if pci_info is None:
        return None

    path = os.path.join(
        pci_info["path"],
        "pp_dpm_sclk"
    )

    data = read_file(path)

    if data is None:
        return None

    # Look for the currently active clock entry.
    for line in data.splitlines():

        if "*" in line:

            parts = line.split()

            for part in parts:

                if part.endswith("Mhz"):

                    try:
                        return float(
                            part.replace(
                                "Mhz",
                                ""
                            )
                        )
                    except ValueError:
                        pass

    return None

def get_amd_gpu_utilization():

    if get_gpu_vendor() != GPU_VENDOR_AMD:
        return None

    hwmon = get_gpu_hwmon_path()

    if hwmon is None:
        return None

    value = read_file(
        os.path.join(
            hwmon,
            "gpu_busy_percent"
        )
    )

    if value is None:
        return None

    try:
        return float(value)
    except ValueError:
        return None


def get_amd_vram_usage():

    if get_gpu_vendor() != GPU_VENDOR_AMD:
        return None, None

    pci_info = get_gpu_pci_info()

    if pci_info is None:
        return None, None

    path = pci_info["path"]

    used_file = os.path.join(
        path,
        "mem_info_vram_used"
    )

    total_file = os.path.join(
        path,
        "mem_info_vram_total"
    )

    used = read_file(used_file)
    total = read_file(total_file)

    try:

        used_gb = (
            float(used) / (1024 ** 3)
            if used is not None
            else None
        )

        total_gb = (
            float(total) / (1024 ** 3)
            if total is not None
            else None
        )

        return used_gb, total_gb

    except ValueError:

        return None, None

# ==============================================================
# INTEL GPU INFORMATION
# ==============================================================

def get_intel_gpu_utilization():

    if get_gpu_vendor() != GPU_VENDOR_INTEL:
        return None

    hwmon = get_gpu_hwmon_path()

    if hwmon is None:
        return None

    for filename in (
        "busy",
        "gpu_busy_percent",
    ):

        value = read_file(
            os.path.join(
                hwmon,
                filename
            )
        )

        if value is not None:

            try:
                return float(value)
            except ValueError:
                pass

    return None


def get_intel_gpu_temperature():

    if get_gpu_vendor() != GPU_VENDOR_INTEL:
        return None

    hwmon = get_gpu_hwmon_path()

    if hwmon is None:
        return None

    for filename in (
        "temp1_input",
        "temp2_input",
    ):

        value = read_file(
            os.path.join(
                hwmon,
                filename
            )
        )

        if value is not None:

            try:
                return float(value) / 1000.0
            except ValueError:
                pass

    return None


def get_intel_gpu_power():

    if get_gpu_vendor() != GPU_VENDOR_INTEL:
        return None

    hwmon = get_gpu_hwmon_path()

    if hwmon is None:
        return None

    for filename in (
        "power1_average",
        "power1_input",
    ):

        value = read_file(
            os.path.join(
                hwmon,
                filename
            )
        )

        if value is not None:

            try:
                return float(value) / 1_000_000.0
            except ValueError:
                pass

    return None

    # ----------------------------------------------------------
    # NVIDIA
    # ----------------------------------------------------------

    if vendor == GPU_VENDOR_NVIDIA and gpu is not None:

        try:

            memory = nvml.nvmlDeviceGetMemoryInfo(gpu)

            return memory.total / (1024 ** 3)

        except Exception:
            pass

    # ----------------------------------------------------------
    # AMD
    # ----------------------------------------------------------

    if vendor == GPU_VENDOR_AMD:

        pci_info = get_gpu_pci_info()

        if pci_info is not None:

            path = os.path.join(
                pci_info["path"],
                "mem_info_vram_total"
            )

            value = read_file(path)

            if value is not None:

                try:
                    return float(value) / (1024 ** 3)
                except ValueError:
                    pass

    # ----------------------------------------------------------
    # Intel
    # ----------------------------------------------------------

    if vendor == GPU_VENDOR_INTEL:

        pci_info = get_gpu_pci_info()

        if pci_info is not None:

            path = os.path.join(
                pci_info["path"],
                "mem_info_vram_total"
            )

            value = read_file(path)

            if value is not None:

                try:
                    return float(value) / (1024 ** 3)
                except ValueError:
                    pass

    return None

# ==============================================================
# NVIDIA GPU INFORMATION
# ==============================================================

def safe_power(gpu):

    try:
        return nvml.nvmlDeviceGetPowerUsage(gpu) / 1000.0

    except Exception:
        return None


def safe_clock(gpu, clock_type):

    try:
        return float(
            nvml.nvmlDeviceGetClockInfo(
                gpu,
                clock_type
            )
        )

    except Exception:
        return None


def get_gpu_temperature(gpu):

    try:

        return float(
            nvml.nvmlDeviceGetTemperature(
                gpu,
                nvml.NVML_TEMPERATURE_GPU
            )
        )

    except Exception:
        return None


def get_gpu_utilization(gpu):

    try:

        utilization = nvml.nvmlDeviceGetUtilizationRates(
            gpu
        )

        return utilization.gpu

    except Exception:
        return None


def get_vram_utilization(gpu):

    try:

        utilization = nvml.nvmlDeviceGetUtilizationRates(
            gpu
        )

        return utilization.memory

    except Exception:
        return None


def get_vram_usage(gpu):

    try:

        memory = nvml.nvmlDeviceGetMemoryInfo(gpu)

        used = memory.used / (1024 ** 3)
        total = memory.total / (1024 ** 3)

        return used, total

    except Exception:
        return None, None


# ==============================================================
# TERMINAL DISPLAY
# ==============================================================


WIDTH = 78

HORIZONTAL = "─"
VERTICAL = "│"
TOP_LEFT = "┌"
TOP_RIGHT = "┐"
BOTTOM_LEFT = "└"
BOTTOM_RIGHT = "┘"
T_LEFT = "├"
T_RIGHT = "┤"
T_DOWN = "┬"
T_UP = "┴"
CROSS = "┼"


# ==============================================================
# OUTER BOX
# ==============================================================

TOP = TOP_LEFT + HORIZONTAL * WIDTH + TOP_RIGHT
BOTTOM = BOTTOM_LEFT + HORIZONTAL * WIDTH + BOTTOM_RIGHT
SEPARATOR = T_LEFT + HORIZONTAL * WIDTH + T_RIGHT


def boxed_line(text=""):

    text = str(text)

    if len(text) > WIDTH:
        text = text[:WIDTH]

    return (
        VERTICAL
        + text.ljust(WIDTH)
        + VERTICAL
    )


# ==============================================================
# DATA TABLE
# ==============================================================

LABEL_WIDTH = 30
VALUE_WIDTH = 15


def make_table_row(label, current, minimum, maximum):

    return (
        VERTICAL
        + label.ljust(LABEL_WIDTH)
        + VERTICAL
        + current.rjust(VALUE_WIDTH)
        + VERTICAL
        + minimum.rjust(VALUE_WIDTH)
        + VERTICAL
        + maximum.rjust(VALUE_WIDTH)
        + VERTICAL
    )


def make_table_header():

    return (
        VERTICAL
        + "".ljust(LABEL_WIDTH)
        + VERTICAL
        + "CURRENT".center(VALUE_WIDTH)
        + VERTICAL
        + "MIN".center(VALUE_WIDTH)
        + VERTICAL
        + "MAX".center(VALUE_WIDTH)
        + VERTICAL
    )


def make_table_separator():

    return (
        T_LEFT
        + HORIZONTAL * LABEL_WIDTH
        + CROSS
        + HORIZONTAL * VALUE_WIDTH
        + CROSS
        + HORIZONTAL * VALUE_WIDTH
        + CROSS
        + HORIZONTAL * VALUE_WIDTH
        + T_RIGHT
    )


def make_table_top_separator():

    return (
        T_LEFT
        + HORIZONTAL * LABEL_WIDTH
        + T_DOWN
        + HORIZONTAL * VALUE_WIDTH
        + T_DOWN
        + HORIZONTAL * VALUE_WIDTH
        + T_DOWN
        + HORIZONTAL * VALUE_WIDTH
        + T_RIGHT
    )


def make_table_bottom_separator():

    return (
        T_LEFT
        + HORIZONTAL * LABEL_WIDTH
        + T_UP
        + HORIZONTAL * VALUE_WIDTH
        + T_UP
        + HORIZONTAL * VALUE_WIDTH
        + T_UP
        + HORIZONTAL * VALUE_WIDTH
        + T_RIGHT
    )


def clear_screen():

    print("\033[2J\033[3J\033[H", end="")

def display_live(
    runtime,
    cpu_name,
    cpu_temp,
    cpu_util,
    cpu_freq,
    cpu_power,
    cpu_temp_stats,
    cpu_util_stats,
    cpu_freq_stats,
    cpu_power_stats,
    gpu_name,
    gpu_temp,
    gpu_util,
    vram_used,
    vram_total,
    vram_util,
    gpu_power,
    gpu_clock,
    memory_clock,
    gpu_temp_stats,
    gpu_util_stats,
    vram_used_stats,
    vram_util_stats,
    gpu_power_stats,
    gpu_clock_stats,
    memory_clock_stats,
):

    clear_screen()

    print(TOP)
    print(boxed_line(
        "FEDORA HARDWARE MONITOR".center(WIDTH - 2)
    ))
    print(SEPARATOR)

    print(boxed_line(
        f"Runtime: {format_runtime(runtime)}"
    ))

    print(SEPARATOR)

    # ----------------------------------------------------------
    # CPU
    # ----------------------------------------------------------

    print(boxed_line("CPU"))
    print(SEPARATOR)

    print(boxed_line(
        f"Model: {cpu_name}"
    ))

    print(make_table_top_separator())

    print(make_table_header())
    print(make_table_separator())

    print(
        make_table_row(
            "Temperature",
            format_value(cpu_temp, "°C"),
            format_value(cpu_temp_stats.minimum, "°C"),
            format_value(cpu_temp_stats.maximum, "°C")
        )
    )

    print(
        make_table_row(
            "Utilization",
            format_value(cpu_util, "%", 0),
            format_value(cpu_util_stats.minimum, "%", 0),
            format_value(cpu_util_stats.maximum, "%", 0)
        )
    )

    print(
        make_table_row(
            "Frequency",
            format_value(cpu_freq, " GHz", 2),
            format_value(cpu_freq_stats.minimum, " GHz", 2),
            format_value(cpu_freq_stats.maximum, " GHz", 2)
        )
    )

    print(
        make_table_row(
            "Power",
            format_value(cpu_power, " W"),
            format_value(cpu_power_stats.minimum, " W"),
            format_value(cpu_power_stats.maximum, " W")
        )
    )

    print(make_table_bottom_separator())

    print(SEPARATOR)

    # ----------------------------------------------------------
    # GPU
    # ----------------------------------------------------------

    print(boxed_line("GRAPHICS CARD"))
    print(SEPARATOR)

    print(boxed_line(
        f"Model: {gpu_name}"
    ))

    print(make_table_top_separator())

    print(make_table_header())
    print(make_table_separator())

    print(
        make_table_row(
            "Temperature",
            format_value(gpu_temp, "°C", 0),
            format_value(gpu_temp_stats.minimum, "°C", 0),
            format_value(gpu_temp_stats.maximum, "°C", 0)
        )
    )

    print(
        make_table_row(
            "Utilization",
            format_value(gpu_util, "%", 0),
            format_value(gpu_util_stats.minimum, "%", 0),
            format_value(gpu_util_stats.maximum, "%", 0)
        )
    )

    current_vram = (
        f"{vram_used:.2f}/{vram_total:.0f} GB"
        if vram_used is not None
        else "N/A"
    )

    minimum_vram = (
        f"{vram_used_stats.minimum:.2f}/{vram_total:.0f} GB"
        if vram_used_stats.minimum is not None
        else "N/A"
    )

    maximum_vram = (
        f"{vram_used_stats.maximum:.2f}/{vram_total:.0f} GB"
        if vram_used_stats.maximum is not None
        else "N/A"
    )

    print(
        make_table_row(
            "VRAM Usage",
            current_vram,
            minimum_vram,
            maximum_vram
        )
    )

    print(
        make_table_row(
            "VRAM Utilization",
            format_value(vram_util, "%", 0),
            format_value(vram_util_stats.minimum, "%", 0),
            format_value(vram_util_stats.maximum, "%", 0)
        )
    )

    print(
        make_table_row(
            "Power",
            format_value(gpu_power, " W"),
            format_value(gpu_power_stats.minimum, " W"),
            format_value(gpu_power_stats.maximum, " W")
        )
    )

    print(
        make_table_row(
            "GPU Clock",
            format_clock(gpu_clock),
            format_clock(gpu_clock_stats.minimum),
            format_clock(gpu_clock_stats.maximum)
        )
    )

    print(
        make_table_row(
            "Memory Clock",
            format_clock(memory_clock),
            format_clock(memory_clock_stats.minimum),
            format_clock(memory_clock_stats.maximum)
        )
    )

    print(
        make_table_row(
            "Hotspot",
            "N/A",
            "N/A",
            "N/A"
        )
    )

    print(
        make_table_row(
            "VRAM Temperature",
            "N/A",
            "N/A",
            "N/A"
        )
    )

    print(make_table_bottom_separator())

    print(BOTTOM)

    print()
    print(
        "Sampling every 1 second • Press Ctrl+C to stop"
    )


# ==============================================================
# MAIN
# ==============================================================

def main():

    global running

    nvml.nvmlInit()

    try:

        gpu = nvml.nvmlDeviceGetHandleByIndex(0)

        gpu_name = nvml.nvmlDeviceGetName(gpu)

        if isinstance(gpu_name, bytes):
            gpu_name = gpu_name.decode()

        cpu_name = get_cpu_name()

        # ------------------------------------------------------
        # Statistics
        # ------------------------------------------------------

        cpu_temp_stats = Statistics()
        cpu_util_stats = Statistics()
        cpu_freq_stats = Statistics()
        cpu_power_stats = Statistics()

        gpu_temp_stats = Statistics()
        gpu_util_stats = Statistics()
        vram_used_stats = Statistics()
        vram_util_stats = Statistics()
        gpu_power_stats = Statistics()
        gpu_clock_stats = Statistics()
        memory_clock_stats = Statistics()

        # ------------------------------------------------------
        # CSV
        # ------------------------------------------------------

        log_exists = os.path.exists(LOG_FILE)

        log_file = open(
            LOG_FILE,
            "a",
            newline=""
        )

        writer = csv.writer(log_file)

        if not log_exists:

            writer.writerow([
                "timestamp",
                "gpu_temp_c",
                "vram_used_gb",
                "vram_total_gb",
                "gpu_util_percent",
                "vram_util_percent",
                "gpu_power_w",
                "gpu_clock_mhz",
                "memory_clock_mhz",
                "cpu_tctl_c",
                "cpu_util_percent",
                "cpu_frequency_ghz",
                "cpu_power_w"
            ])

            log_file.flush()

        # ------------------------------------------------------
        # Runtime
        # ------------------------------------------------------

        start_time = time.monotonic()
        sample_count = 0

        try:

            while running:

                sample_start = time.monotonic()

                timestamp = datetime.now().isoformat(
                    timespec="seconds"
                )

                # ------------------------------------------------
                # GPU
                # ------------------------------------------------

                gpu_temp = get_gpu_temperature(gpu)
                gpu_util = get_gpu_utilization(gpu)
                vram_util = get_vram_utilization(gpu)

                vram_used, vram_total = get_vram_usage(gpu)

                gpu_power = safe_power(gpu)

                gpu_clock = safe_clock(
                    gpu,
                    nvml.NVML_CLOCK_GRAPHICS
                )

                memory_clock = safe_clock(
                    gpu,
                    nvml.NVML_CLOCK_MEM
                )

                # ------------------------------------------------
                # CPU
                # ------------------------------------------------

                cpu_temp = get_cpu_temperature()

                cpu_util = get_cpu_utilization_delta()

                cpu_freq = get_cpu_frequency()

                cpu_power = get_cpu_power()

                # ------------------------------------------------
                # Statistics
                # ------------------------------------------------

                cpu_temp_stats.add(cpu_temp)
                cpu_util_stats.add(cpu_util)
                cpu_freq_stats.add(cpu_freq)
                cpu_power_stats.add(cpu_power)

                gpu_temp_stats.add(gpu_temp)
                gpu_util_stats.add(gpu_util)
                vram_used_stats.add(vram_used)
                vram_util_stats.add(vram_util)
                gpu_power_stats.add(gpu_power)
                gpu_clock_stats.add(gpu_clock)
                memory_clock_stats.add(memory_clock)

                sample_count += 1

                # ------------------------------------------------
                # CSV
                # ------------------------------------------------

                writer.writerow([
                    timestamp,

                    "" if gpu_temp is None
                    else f"{gpu_temp:.1f}",

                    "" if vram_used is None
                    else f"{vram_used:.3f}",

                    "" if vram_total is None
                    else f"{vram_total:.3f}",

                    "" if gpu_util is None
                    else f"{gpu_util:.0f}",

                    "" if vram_util is None
                    else f"{vram_util:.0f}",

                    "" if gpu_power is None
                    else f"{gpu_power:.3f}",

                    "" if gpu_clock is None
                    else f"{gpu_clock:.0f}",

                    "" if memory_clock is None
                    else f"{memory_clock:.0f}",

                    "" if cpu_temp is None
                    else f"{cpu_temp:.3f}",

                    "" if cpu_util is None
                    else f"{cpu_util:.3f}",

                    "" if cpu_freq is None
                    else f"{cpu_freq:.4f}",

                    "" if cpu_power is None
                    else f"{cpu_power:.3f}"
                ])

                log_file.flush()

                # ------------------------------------------------
                # Live display
                # ------------------------------------------------

                runtime = time.monotonic() - start_time

                display_live(
                    runtime,

                    cpu_name,
                    cpu_temp,
                    cpu_util,
                    cpu_freq,
                    cpu_power,

                    cpu_temp_stats,
                    cpu_util_stats,
                    cpu_freq_stats,
                    cpu_power_stats,

                    gpu_name,
                    gpu_temp,
                    gpu_util,
                    vram_used,
                    vram_total,
                    vram_util,
                    gpu_power,
                    gpu_clock,
                    memory_clock,

                    gpu_temp_stats,
                    gpu_util_stats,
                    vram_used_stats,
                    vram_util_stats,
                    gpu_power_stats,
                    gpu_clock_stats,
                    memory_clock_stats
                )

                # ------------------------------------------------
                # Maintain 1-second sampling
                # ------------------------------------------------

                elapsed = time.monotonic() - sample_start

                sleep_time = SAMPLE_INTERVAL - elapsed

                if sleep_time > 0:
                    time.sleep(sleep_time)

        finally:

            log_file.close()

        # ======================================================
        # FINAL STATISTICS
        # ======================================================

        clear_screen()

        print(TOP)
        print(boxed_line(
            "FEDORA HARDWARE MONITOR — FINAL STATISTICS"
            .center(WIDTH - 2)
        ))
        print(BOTTOM)

        print()

        print(f"Samples collected: {sample_count}")
        print(f"Runtime: {format_runtime(time.monotonic() - start_time)}")
        print()

        # ------------------------------------------------------
        # CPU
        # ------------------------------------------------------

        print("CPU")
        print(HORIZONTAL * WIDTH)

        print(f"Model: {cpu_name}")
        print()

        print(
            f"Temperature : Current {format_value(cpu_temp_stats.current, '°C')} "
            f"| Min {format_value(cpu_temp_stats.minimum, '°C')} "
            f"| Max {format_value(cpu_temp_stats.maximum, '°C')} "
            f"| Mean {format_value(cpu_temp_stats.average, '°C')}"
        )

        print(
            f"Utilization : Current {format_value(cpu_util_stats.current, '%', 1)} "
            f"| Min {format_value(cpu_util_stats.minimum, '%', 1)} "
            f"| Max {format_value(cpu_util_stats.maximum, '%', 1)} "
            f"| Mean {format_value(cpu_util_stats.average, '%', 1)}"
        )

        print(
            f"Frequency   : Current {format_value(cpu_freq_stats.current, ' GHz', 2)} "
            f"| Min {format_value(cpu_freq_stats.minimum, ' GHz', 2)} "
            f"| Max {format_value(cpu_freq_stats.maximum, ' GHz', 2)} "
            f"| Mean {format_value(cpu_freq_stats.average, ' GHz', 2)}"
        )

        print(
            f"Power       : Current {format_value(cpu_power_stats.current, ' W')} "
            f"| Min {format_value(cpu_power_stats.minimum, ' W')} "
            f"| Max {format_value(cpu_power_stats.maximum, ' W')} "
            f"| Mean {format_value(cpu_power_stats.average, ' W')}"
        )

        print()

        # ------------------------------------------------------
        # GPU
        # ------------------------------------------------------

        print("GRAPHICS CARD")
        print(HORIZONTAL * WIDTH)

        print(f"Model: {gpu_name}")
        print()

        print(
            f"Temperature : Current {format_value(gpu_temp_stats.current, '°C', 1)} "
            f"| Min {format_value(gpu_temp_stats.minimum, '°C', 1)} "
            f"| Max {format_value(gpu_temp_stats.maximum, '°C', 1)} "
            f"| Mean {format_value(gpu_temp_stats.average, '°C', 1)}"
        )

        print(
            f"Utilization : Current {format_value(gpu_util_stats.current, '%', 1)} "
            f"| Min {format_value(gpu_util_stats.minimum, '%', 1)} "
            f"| Max {format_value(gpu_util_stats.maximum, '%', 1)} "
            f"| Mean {format_value(gpu_util_stats.average, '%', 1)}"
        )

        print(
            f"VRAM Usage  : Current {format_value(vram_used_stats.current, ' GB', 2)} "
            f"| Min {format_value(vram_used_stats.minimum, ' GB', 2)} "
            f"| Max {format_value(vram_used_stats.maximum, ' GB', 2)} "
            f"| Mean {format_value(vram_used_stats.average, ' GB', 2)}"
        )

        print(
            f"VRAM Util.  : Current {format_value(vram_util_stats.current, '%', 1)} "
            f"| Min {format_value(vram_util_stats.minimum, '%', 1)} "
            f"| Max {format_value(vram_util_stats.maximum, '%', 1)} "
            f"| Mean {format_value(vram_util_stats.average, '%', 1)}"
        )

        print(
            f"Power       : Current {format_value(gpu_power_stats.current, ' W')} "
            f"| Min {format_value(gpu_power_stats.minimum, ' W')} "
            f"| Max {format_value(gpu_power_stats.maximum, ' W')} "
            f"| Mean {format_value(gpu_power_stats.average, ' W')}"
        )

        print(
            f"GPU Clock   : Current {format_clock(gpu_clock_stats.current)} "
            f"| Min {format_clock(gpu_clock_stats.minimum)} "
            f"| Max {format_clock(gpu_clock_stats.maximum)} "
            f"| Mean {format_clock(gpu_clock_stats.average)}"
        )

        print(
            f"Memory Clock: Current {format_clock(memory_clock_stats.current)} "
            f"| Min {format_clock(memory_clock_stats.minimum)} "
            f"| Max {format_clock(memory_clock_stats.maximum)} "
            f"| Mean {format_clock(memory_clock_stats.average)}"
        )

        print()
        print("Hotspot temperature : N/A")
        print("VRAM temperature    : N/A")

        print()
        print(HORIZONTAL * WIDTH)
        print(f"Raw data saved to: {LOG_FILE}")
        print(HORIZONTAL * WIDTH)

    finally:

        nvml.nvmlShutdown()


if __name__ == "__main__":
    main()
