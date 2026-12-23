#!/usr/bin/env python3

import sys
import os
import time

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QLabel,
    QComboBox,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QFrame,
)

import hardware_monitor_dev as hardware_monitor

from sensor_client import Sensor


class HardwareMonitor(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("Linux Hardware Monitor")
        self.resize(900, 780)

        self.start_time = time.monotonic()

        self.cpu_temp_stats = hardware_monitor.Statistics()
        self.cpu_util_stats = hardware_monitor.Statistics()
        self.cpu_freq_stats = hardware_monitor.Statistics()
        self.cpu_power_stats = hardware_monitor.Statistics()

        self.gpu_temp_stats = hardware_monitor.Statistics()
        self.gpu_util_stats = hardware_monitor.Statistics()
        self.vram_used_stats = hardware_monitor.Statistics()
        self.gpu_power_stats = hardware_monitor.Statistics()
        self.gpu_clock_stats = hardware_monitor.Statistics()
        self.memory_clock_stats = hardware_monitor.Statistics()

        # ------------------------------------------------------
        # NVIDIA GPU
        # ------------------------------------------------------

        self.gpu_vendor = hardware_monitor.get_gpu_vendor()
        self.gpu = None
        if self.gpu_vendor == hardware_monitor.GPU_VENDOR_NVIDIA and hardware_monitor.nvml is None:
            self.gpu_vendor = hardware_monitor.GPU_VENDOR_UNKNOWN
        if self.gpu_vendor == hardware_monitor.GPU_VENDOR_NVIDIA:
            try:
                hardware_monitor.nvml.nvmlInit()
                self.gpu = hardware_monitor.nvml.nvmlDeviceGetHandleByIndex(0)
            except (hardware_monitor.nvml.NVMLError, OSError):
                self.gpu_vendor = hardware_monitor.GPU_VENDOR_UNKNOWN

        # ======================================================
        # MAIN WINDOW
        # ======================================================

        central_widget = QWidget()
        main_layout = QVBoxLayout()

        main_layout.setContentsMargins(20, 0, 20, 20)
        main_layout.setSpacing(6)

        # ======================================================
        # TITLE
        # ======================================================

        title = QLabel("LINUX HARDWARE MONITOR")

        title.setAlignment(Qt.AlignCenter)

        title.setStyleSheet(
            """
            QLabel {
                font-size: 20px;
                font-weight: bold;
                margin-top: 0px;
                margin-bottom: 0px;
            }
            """
        )

        main_layout.addWidget(title)

        # ======================================================
        # RUNTIME / MEAN INTERVAL
        # ======================================================

        info_layout = QHBoxLayout()

        # ------------------------------------------------------
        # Runtime
        # ------------------------------------------------------

        self.runtime_label = QLabel("Runtime: 00:00:00")

        self.runtime_label.setAlignment(Qt.AlignCenter)

        self.runtime_label.setStyleSheet(
            """
            QLabel {
                font-size: 13px;
            }
            """
        )

        # ------------------------------------------------------
        # Mean Interval
        # ------------------------------------------------------

        mean_label = QLabel("Mean Interval:")

        mean_label.setStyleSheet(
            """
            QLabel {
                font-size: 13px;
            }
            """
        )

        self.mean_window_combo = QComboBox()

        self.mean_window_combo.addItems(
            [
                "1 minute",
                "5 minutes",
                "10 minutes",
                "30 minutes",
            ]
        )

        self.mean_window_combo.setCurrentText("5 minutes")

        self.mean_window_combo.currentTextChanged.connect(
            self.change_mean_interval
        )

        self.mean_window_combo.setFixedWidth(130)

        # ------------------------------------------------------
        # Layout
        # ------------------------------------------------------

        info_layout.addStretch(2)

        info_layout.addWidget(self.runtime_label)

        info_layout.addSpacing(70)

        info_layout.addStretch(1)

        info_layout.addWidget(mean_label)

        info_layout.addSpacing(2)

        info_layout.addWidget(self.mean_window_combo)

        info_layout.addStretch(1)

        main_layout.addLayout(info_layout)

        # ======================================================
        # CPU TITLE
        # ======================================================

        cpu_title = QLabel("CPU")

        cpu_title.setAlignment(Qt.AlignCenter)

        cpu_title.setStyleSheet(
            """
            QLabel {
                font-size: 17px;
                font-weight: bold;
                margin-top: 2px;
                margin-bottom: -8px;
            }
            """
        )

        main_layout.addWidget(cpu_title)

        # ======================================================
        # CPU PANEL
        # ======================================================

        cpu_panel = QFrame()
        cpu_panel.setFrameShape(QFrame.StyledPanel)
        cpu_panel.setFrameShadow(QFrame.Plain)

        cpu_layout = QGridLayout()

        cpu_layout.setContentsMargins(15, 15, 15, 15)
        cpu_layout.setHorizontalSpacing(20)
        cpu_layout.setVerticalSpacing(8)

        # ------------------------------------------------------
        # CPU model
        # ------------------------------------------------------

        model_label = QLabel("Model:")

        self.cpu_model = QLabel("Detecting...")

        self.cpu_model.setWordWrap(True)

        cpu_layout.addWidget(model_label, 0, 0)
        cpu_layout.addWidget(self.cpu_model, 0, 1, 1, 4)

        # ------------------------------------------------------
        # Column headers
        # ------------------------------------------------------

        headers = [
            "",
            "CURRENT",
            "MIN",
            "MAX",
            "MEAN",
        ]

        for column, text in enumerate(headers):

            label = QLabel(text)
            label.setAlignment(Qt.AlignCenter)

            if text:
                label.setStyleSheet(
                    """
                    QLabel {
                        font-weight: bold;
                    }
                    """
                )

            cpu_layout.addWidget(label, 1, column)

        # ------------------------------------------------------
        # CPU data labels
        # ------------------------------------------------------

        self.cpu_temperature = QLabel("N/A")
        self.cpu_temperature_min = QLabel("N/A")
        self.cpu_temperature_max = QLabel("N/A")
        self.cpu_temperature_mean = QLabel("N/A")

        self.cpu_utilization = QLabel("N/A")
        self.cpu_utilization_min = QLabel("N/A")
        self.cpu_utilization_max = QLabel("N/A")
        self.cpu_utilization_mean = QLabel("N/A")

        self.cpu_frequency = QLabel("N/A")
        self.cpu_frequency_min = QLabel("N/A")
        self.cpu_frequency_max = QLabel("N/A")
        self.cpu_frequency_mean = QLabel("N/A")

        self.cpu_power = QLabel("N/A")
        self.cpu_power.setToolTip("N/A means the package counter or optional sensor service is unavailable.")
        self.cpu_frequency.setToolTip("Mean reported clock across readable online logical CPUs.")
        self.power_sensor = Sensor("cpu")
        self.cpu_power_min = QLabel("N/A")
        self.cpu_power_max = QLabel("N/A")
        self.cpu_power_mean = QLabel("N/A")

        # ------------------------------------------------------
        # CPU rows
        # ------------------------------------------------------

        self.add_cpu_row(
            cpu_layout,
            2,
            "Temperature",
            [
                self.cpu_temperature,
                self.cpu_temperature_min,
                self.cpu_temperature_max,
                self.cpu_temperature_mean,
            ],
        )

        self.add_cpu_row(
            cpu_layout,
            3,
            "Utilization",
            [
                self.cpu_utilization,
                self.cpu_utilization_min,
                self.cpu_utilization_max,
                self.cpu_utilization_mean,
            ],
        )

        self.add_cpu_row(
            cpu_layout,
            4,
            "Avg frequency",
            [
                self.cpu_frequency,
                self.cpu_frequency_min,
                self.cpu_frequency_max,
                self.cpu_frequency_mean,
            ],
        )

        self.add_cpu_row(
            cpu_layout,
            5,
            "Power",
            [
                self.cpu_power,
                self.cpu_power_min,
                self.cpu_power_max,
                self.cpu_power_mean,
            ],
        )

        # ------------------------------------------------------
        # Column sizing
        # ------------------------------------------------------

        cpu_layout.setColumnStretch(0, 2)
        cpu_layout.setColumnStretch(1, 2)
        cpu_layout.setColumnStretch(2, 2)
        cpu_layout.setColumnStretch(3, 2)
        cpu_layout.setColumnStretch(4, 2)

        cpu_panel.setLayout(cpu_layout)

        main_layout.addWidget(cpu_panel)

        # ======================================================
        # GRAPHICS CARD TITLE
        # ======================================================

        gpu_title = QLabel("GRAPHICS CARD")

        gpu_title.setAlignment(Qt.AlignCenter)

        gpu_title.setStyleSheet(
            """
            QLabel {
                font-size: 17px;
                font-weight: bold;
                margin-top: 8px;
                margin-bottom: -8px;
            }
            """
        )

        main_layout.addWidget(gpu_title)

        # ======================================================
        # GPU PANEL
        # ======================================================

        gpu_panel = QFrame()
        gpu_panel.setFrameShape(QFrame.StyledPanel)
        gpu_panel.setFrameShadow(QFrame.Plain)

        gpu_layout = QGridLayout()

        gpu_layout.setContentsMargins(15, 15, 15, 15)
        gpu_layout.setHorizontalSpacing(20)
        gpu_layout.setVerticalSpacing(8)

        # ------------------------------------------------------
        # GPU model
        # ------------------------------------------------------

        gpu_model_label = QLabel("Model:")

        self.gpu_model = QLabel("Detecting...")

        self.gpu_model.setWordWrap(True)

        gpu_layout.addWidget(
            gpu_model_label,
            0,
            0,
        )

        gpu_layout.addWidget(
            self.gpu_model,
            0,
            1,
            1,
            4,
        )

        # ------------------------------------------------------
        # Column headers
        # ------------------------------------------------------

        gpu_headers = [
            "",
            "CURRENT",
            "MIN",
            "MAX",
            "MEAN",
        ]

        for column, text in enumerate(gpu_headers):

            label = QLabel(text)
            label.setAlignment(Qt.AlignCenter)

            if text:
                label.setStyleSheet(
                    """
                    QLabel {
                        font-weight: bold;
                    }
                    """
                )

            gpu_layout.addWidget(
                label,
                1,
                column,
            )

        # ------------------------------------------------------
        # GPU data labels
        # ------------------------------------------------------

        self.gpu_temperature = QLabel("N/A")
        self.gpu_temperature_min = QLabel("N/A")
        self.gpu_temperature_max = QLabel("N/A")
        self.gpu_temperature_mean = QLabel("N/A")

        self.gpu_utilization = QLabel("N/A")
        self.gpu_utilization_min = QLabel("N/A")
        self.gpu_utilization_max = QLabel("N/A")
        self.gpu_utilization_mean = QLabel("N/A")

        self.vram_usage = QLabel("N/A")
        self.vram_usage_min = QLabel("N/A")
        self.vram_usage_max = QLabel("N/A")
        self.vram_usage_mean = QLabel("N/A")

        self.gpu_power = QLabel("N/A")
        self.gpu_power_min = QLabel("N/A")
        self.gpu_power_max = QLabel("N/A")
        self.gpu_power_mean = QLabel("N/A")

        self.gpu_clock = QLabel("N/A")
        self.gpu_clock_min = QLabel("N/A")
        self.gpu_clock_max = QLabel("N/A")
        self.gpu_clock_mean = QLabel("N/A")

        self.memory_clock = QLabel("N/A")
        self.memory_clock_min = QLabel("N/A")
        self.memory_clock_max = QLabel("N/A")
        self.memory_clock_mean = QLabel("N/A")

        # ------------------------------------------------------
        # GPU rows
        # ------------------------------------------------------

        self.add_cpu_row(
            gpu_layout,
            2,
            "Temperature",
            [
                self.gpu_temperature,
                self.gpu_temperature_min,
                self.gpu_temperature_max,
                self.gpu_temperature_mean,
            ],
        )

        self.extra_temps = []
        self.gpu_stream = Sensor("gpu")
        if self.gpu_vendor == hardware_monitor.GPU_VENDOR_NVIDIA:
            for row, name in enumerate(("GPU Hotspot", "VRAM Temperature"), 3):
                labels = [QLabel("N/A") for _ in range(4)]
                self.add_cpu_row(gpu_layout, row, name, labels)
                self.extra_temps.append((hardware_monitor.Statistics(), labels))

        self.add_cpu_row(
            gpu_layout,
            5,
            "Utilization",
            [
                self.gpu_utilization,
                self.gpu_utilization_min,
                self.gpu_utilization_max,
                self.gpu_utilization_mean,
            ],
        )

        self.add_cpu_row(
            gpu_layout,
            6,
            "VRAM Usage",
            [
                self.vram_usage,
                self.vram_usage_min,
                self.vram_usage_max,
                self.vram_usage_mean,
            ],
        )

        self.add_cpu_row(
            gpu_layout,
            7,
            "Power",
            [
                self.gpu_power,
                self.gpu_power_min,
                self.gpu_power_max,
                self.gpu_power_mean,
            ],
        )

        self.add_cpu_row(
            gpu_layout,
            8,
            "GPU Clock",
            [
                self.gpu_clock,
                self.gpu_clock_min,
                self.gpu_clock_max,
                self.gpu_clock_mean,
            ],
        )

        self.add_cpu_row(
            gpu_layout,
            9,
            "Memory Clock",
            [
                self.memory_clock,
                self.memory_clock_min,
                self.memory_clock_max,
                self.memory_clock_mean,
            ],
        )

        # ------------------------------------------------------
        # Column sizing
        # ------------------------------------------------------

        gpu_layout.setColumnStretch(0, 2)
        gpu_layout.setColumnStretch(1, 2)
        gpu_layout.setColumnStretch(2, 2)
        gpu_layout.setColumnStretch(3, 2)
        gpu_layout.setColumnStretch(4, 2)

        gpu_panel.setLayout(gpu_layout)

        main_layout.addWidget(gpu_panel)

        # ======================================================
        # MAIN LAYOUT
        # ======================================================

        central_widget.setLayout(main_layout)

        self.setCentralWidget(central_widget)

        # ======================================================
        # TIMER
        # ======================================================

        self.timer = QTimer()

        self.timer.timeout.connect(
            self.update_monitor
        )

        self.timer.start(1000)

        self.update_monitor()

    # ==========================================================
    # CHANGE MEAN INTERVAL
    # ==========================================================

    def closeEvent(self, event):
        self.timer.stop()
        self.power_sensor.close()
        self.gpu_stream.close()
        super().closeEvent(event)

    def change_mean_interval(self, text):

        intervals = {
            "1 minute": 60,
            "5 minutes": 300,
            "10 minutes": 600,
            "30 minutes": 1800,
        }

        seconds = intervals.get(text, 300)

        self.cpu_temp_stats.set_window(seconds)
        self.cpu_util_stats.set_window(seconds)
        self.cpu_freq_stats.set_window(seconds)
        self.cpu_power_stats.set_window(seconds)
        for stats in (self.gpu_temp_stats, self.gpu_util_stats, self.vram_used_stats,
                      self.gpu_power_stats, self.gpu_clock_stats, self.memory_clock_stats):
            stats.set_window(seconds)
        for stats, _ in getattr(self, "extra_temps", []):
            stats.set_window(seconds)

    # ==========================================================
    # ADD CPU ROW
    # ==========================================================

    def add_cpu_row(
        self,
        layout,
        row,
        name,
        labels,
    ):

        name_label = QLabel(name)

        layout.addWidget(
            name_label,
            row,
            0,
        )

        for column, label in enumerate(labels, start=1):

            label.setAlignment(
                Qt.AlignCenter
            )

            layout.addWidget(
                label,
                row,
                column,
            )

    # ==========================================================
    # UPDATE MONITOR
    # ==========================================================

    def update_monitor(self):

        runtime = (
            time.monotonic()
            - self.start_time
        )

        hours = int(
            runtime // 3600
        )

        minutes = int(
            (runtime % 3600) // 60
        )

        seconds = int(
            runtime % 60
        )

        self.runtime_label.setText(
            f"Runtime: "
            f"{hours:02d}:"
            f"{minutes:02d}:"
            f"{seconds:02d}"
        )

        # ------------------------------------------------------
        # CPU model
        # ------------------------------------------------------

        self.cpu_model.setText(
            hardware_monitor.get_cpu_name()
        )

        # ------------------------------------------------------
        # GPU model
        # ------------------------------------------------------

        gpu_name = hardware_monitor.get_gpu_name(self.gpu)
        vram_capacity = hardware_monitor.get_gpu_vram_capacity(self.gpu)

        if gpu_name is None:
            gpu_name = "Unknown GPU"

        if vram_capacity is not None:

            self.gpu_model.setText(
                f"{gpu_name} — {vram_capacity:.0f} GiB VRAM"
            )

        else:

            self.gpu_model.setText(
                gpu_name
            )

        # ------------------------------------------------------
        # Current CPU values
        # ------------------------------------------------------

        cpu_temp = (
            hardware_monitor
            .get_cpu_temperature()
        )

        cpu_util = (
            hardware_monitor
            .get_cpu_utilization_delta()
        )

        cpu_freq = (
            hardware_monitor
            .get_cpu_frequency()
        )

        sample_timestamp = time.monotonic()
        cpu_power = hardware_monitor.get_cpu_power()
        power_fresh = True
        if cpu_power is None and hardware_monitor.power_status != "Waiting":
            (cpu_power,), power_fresh = self.power_sensor.poll(sample_timestamp)

        self.cpu_temp_stats.add(
            cpu_temp,
            sample_timestamp
        )

        self.cpu_util_stats.add(
            cpu_util,
            sample_timestamp
        )

        self.cpu_freq_stats.add(
            cpu_freq,
            sample_timestamp
        )

        self.cpu_power_stats.add(
            cpu_power if power_fresh else None,
            sample_timestamp
        )


        # ------------------------------------------------------
        # Current GPU values
        # ------------------------------------------------------
        if self.gpu_vendor == hardware_monitor.GPU_VENDOR_NVIDIA:

            gpu_temp = (
                hardware_monitor
                .get_gpu_temperature_generic()
            )

            gpu_util = (
                hardware_monitor
                .get_gpu_utilization_generic(
                    self.gpu
                )
            )

            vram_used, vram_total = (
                hardware_monitor
                .get_vram_usage_generic(
                    self.gpu
                )
            )

            gpu_power = (
                hardware_monitor
                .get_gpu_power_generic(
                    self.gpu
                )
            )

            gpu_clock = (
                hardware_monitor
                .get_gpu_clock_generic(
                    self.gpu
                )
            )

            memory_clock = (
                hardware_monitor
                .get_gpu_memory_clock_generic(
                    self.gpu
                )
            )

        elif self.gpu_vendor == hardware_monitor.GPU_VENDOR_AMD:

            gpu_temp = (
                hardware_monitor
                .get_amd_gpu_temperature()
            )

            gpu_util = (
                hardware_monitor
                .get_amd_gpu_utilization()
            )


            vram_used, vram_total = (
                hardware_monitor
                .get_amd_vram_usage()
            )

            gpu_power = (
                hardware_monitor
                .get_amd_gpu_power()
            )

            gpu_clock = (
                hardware_monitor
                .get_amd_gpu_clock()
            )

            memory_clock = None

        elif self.gpu_vendor == hardware_monitor.GPU_VENDOR_INTEL:

            gpu_temp = (
                hardware_monitor
                .get_intel_gpu_temperature()
            )

            gpu_util = (
                hardware_monitor
                .get_intel_gpu_utilization()
            )


            vram_used = None
            vram_total = None

            gpu_power = (
                hardware_monitor
                .get_intel_gpu_power()
            )

            gpu_clock = None
            memory_clock = None

        else:

            gpu_temp = None
            gpu_util = None
            vram_used = None
            vram_total = None
            gpu_power = None
            gpu_clock = None
            memory_clock = None

        # ------------------------------------------------------
        # Update GPU statistics
        # ------------------------------------------------------

        if self.extra_temps:
            readings, fresh = self.gpu_stream.poll(sample_timestamp)
        else:
            readings, fresh = (), False
        for (stats, labels), value in zip(self.extra_temps, readings):
            stats.add(value if fresh else None, sample_timestamp)
            for label, number in zip(labels, (value, stats.minimum, stats.maximum, stats.average)):
                label.setText("N/A" if number is None else f"{number:.1f} °C")

        self.gpu_temp_stats.add(
            gpu_temp,
            sample_timestamp
        )

        self.gpu_util_stats.add(
            gpu_util,
            sample_timestamp
        )

        self.vram_used_stats.add(
            vram_used,
            sample_timestamp
        )

        self.gpu_power_stats.add(
            gpu_power,
            sample_timestamp
        )

        self.gpu_clock_stats.add(
            gpu_clock,
            sample_timestamp
        )

        self.memory_clock_stats.add(
            memory_clock,
            sample_timestamp
        )

        # ------------------------------------------------------
        # Current temperature
        # ------------------------------------------------------

        if cpu_temp is not None:

            self.cpu_temperature.setText(
                f"{cpu_temp:.1f} °C"
            )

        else:

            self.cpu_temperature.setText(
                "N/A"
            )

        # ------------------------------------------------------
        # Temperature Min / Max
        # ------------------------------------------------------

        if self.cpu_temp_stats.minimum is not None:

            self.cpu_temperature_min.setText(
                f"{self.cpu_temp_stats.minimum:.1f} °C"
            )

            self.cpu_temperature_max.setText(
                f"{self.cpu_temp_stats.maximum:.1f} °C"
            )

        else:

            self.cpu_temperature_min.setText("N/A")
            self.cpu_temperature_max.setText("N/A")

        # ------------------------------------------------------
        # Current utilization
        # ------------------------------------------------------

        if cpu_util is not None:

            self.cpu_utilization.setText(
                f"{cpu_util:.1f} %"
            )

        else:

            self.cpu_utilization.setText(
                "N/A"
            )

        # ------------------------------------------------------
        # Utilization Min / Max
        # ------------------------------------------------------

        if self.cpu_util_stats.minimum is not None:

            self.cpu_utilization_min.setText(
                f"{self.cpu_util_stats.minimum:.1f} %"
            )

            self.cpu_utilization_max.setText(
                f"{self.cpu_util_stats.maximum:.1f} %"
            )

        else:

            self.cpu_utilization_min.setText("N/A")
            self.cpu_utilization_max.setText("N/A")

        # ------------------------------------------------------
        # Current frequency
        # ------------------------------------------------------

        if cpu_freq is not None:

            self.cpu_frequency.setText(
                f"{cpu_freq:.2f} GHz"
            )

        else:

            self.cpu_frequency.setText(
                "N/A"
            )
        # ------------------------------------------------------
        # Frequency Min / Max
        # ------------------------------------------------------

        if self.cpu_freq_stats.minimum is not None:

            minimum_freq = self.cpu_freq_stats.minimum
            maximum_freq = self.cpu_freq_stats.maximum

            self.cpu_frequency_min.setText(
                f"{minimum_freq:.2f} GHz"
            )

            self.cpu_frequency_max.setText(
                f"{maximum_freq:.2f} GHz"
            )

        else:

            self.cpu_frequency_min.setText("N/A")
            self.cpu_frequency_max.setText("N/A")

        # ------------------------------------------------------
        # Current power
        # ------------------------------------------------------

        if cpu_power is not None:

            self.cpu_power.setText(
                f"{cpu_power:.1f} W"
            )

        else:

            self.cpu_power.setText(
                "N/A"
            )

        # ------------------------------------------------------
        # Power Min / Max
        # ------------------------------------------------------

        if self.cpu_power_stats.minimum is not None:

            self.cpu_power_min.setText(
                f"{self.cpu_power_stats.minimum:.1f} W"
            )

            self.cpu_power_max.setText(
                f"{self.cpu_power_stats.maximum:.1f} W"
            )

        else:

            self.cpu_power_min.setText("N/A")
            self.cpu_power_max.setText("N/A")

        # ------------------------------------------------------
        # CPU Mean
        # ------------------------------------------------------

        if self.cpu_temp_stats.average is not None:

            self.cpu_temperature_mean.setText(
                f"{self.cpu_temp_stats.average:.1f} °C"
            )

        else:

            self.cpu_temperature_mean.setText(
                "N/A"
            )

        if self.cpu_util_stats.average is not None:

            self.cpu_utilization_mean.setText(
                f"{self.cpu_util_stats.average:.1f} %"
            )

        else:

            self.cpu_utilization_mean.setText(
                "N/A"
            )

        if self.cpu_freq_stats.average is not None:

            mean_freq = self.cpu_freq_stats.average

            self.cpu_frequency_mean.setText(
                f"{mean_freq:.2f} GHz"
            )

        else:

            self.cpu_frequency_mean.setText(
                "N/A"
            )

        # ------------------------------------------------------
        # Power Mean
        # ------------------------------------------------------

        if self.cpu_power_stats.average is not None:

            self.cpu_power_mean.setText(
                f"{self.cpu_power_stats.average:.1f} W"
            )

        else:

            self.cpu_power_mean.setText(
                "N/A"
            )

        # ======================================================
        # GPU DISPLAY
        # ======================================================

        # ------------------------------------------------------
        # Temperature
        # ------------------------------------------------------

        if gpu_temp is not None:

            self.gpu_temperature.setText(
                f"{gpu_temp:.1f} °C"
            )

        else:

            self.gpu_temperature.setText(
                "N/A"
            )

        if self.gpu_temp_stats.minimum is not None:

            self.gpu_temperature_min.setText(
                f"{self.gpu_temp_stats.minimum:.1f} °C"
            )

            self.gpu_temperature_max.setText(
                f"{self.gpu_temp_stats.maximum:.1f} °C"
            )

        else:

            self.gpu_temperature_min.setText("N/A")
            self.gpu_temperature_max.setText("N/A")

        if self.gpu_temp_stats.average is not None:

            self.gpu_temperature_mean.setText(
                f"{self.gpu_temp_stats.average:.1f} °C"
            )

        else:

            self.gpu_temperature_mean.setText("N/A")

        # ------------------------------------------------------
        # Utilization
        # ------------------------------------------------------

        if gpu_util is not None:

            self.gpu_utilization.setText(
                f"{gpu_util:.1f} %"
            )

        else:

            self.gpu_utilization.setText(
                "N/A"
            )

        if self.gpu_util_stats.minimum is not None:

            self.gpu_utilization_min.setText(
                f"{self.gpu_util_stats.minimum:.1f} %"
            )

            self.gpu_utilization_max.setText(
                f"{self.gpu_util_stats.maximum:.1f} %"
            )

        else:

            self.gpu_utilization_min.setText("N/A")
            self.gpu_utilization_max.setText("N/A")

        if self.gpu_util_stats.average is not None:

            self.gpu_utilization_mean.setText(
                f"{self.gpu_util_stats.average:.1f} %"
            )

        else:

            self.gpu_utilization_mean.setText("N/A")

        # ------------------------------------------------------
        # VRAM Usage
        # ------------------------------------------------------

        if vram_used is not None:

            self.vram_usage.setText(
                f"{vram_used:.2f} GiB"
                + (f" ({100 * vram_used / vram_total:.0f}%)" if vram_total else "")
            )

        else:

            self.vram_usage.setText(
                "N/A"
            )

        if self.vram_used_stats.minimum is not None:

            self.vram_usage_min.setText(
                f"{self.vram_used_stats.minimum:.2f} GiB"
            )

            self.vram_usage_max.setText(
                f"{self.vram_used_stats.maximum:.2f} GiB"
            )

        else:

            self.vram_usage_min.setText("N/A")
            self.vram_usage_max.setText("N/A")

        if self.vram_used_stats.average is not None:

            self.vram_usage_mean.setText(
                f"{self.vram_used_stats.average:.2f} GiB"
            )

        else:

            self.vram_usage_mean.setText("N/A")

        # ------------------------------------------------------
        # GPU Power
        # ------------------------------------------------------

        if gpu_power is not None:

            self.gpu_power.setText(
                f"{gpu_power:.1f} W"
            )

        else:

            self.gpu_power.setText(
                "N/A"
            )

        if self.gpu_power_stats.minimum is not None:

            self.gpu_power_min.setText(
                f"{self.gpu_power_stats.minimum:.1f} W"
            )

            self.gpu_power_max.setText(
                f"{self.gpu_power_stats.maximum:.1f} W"
            )

        else:

            self.gpu_power_min.setText("N/A")
            self.gpu_power_max.setText("N/A")

        if self.gpu_power_stats.average is not None:

            self.gpu_power_mean.setText(
                f"{self.gpu_power_stats.average:.1f} W"
            )

        else:

            self.gpu_power_mean.setText("N/A")

        # ------------------------------------------------------
        # GPU Clock
        # ------------------------------------------------------

        if gpu_clock is not None:

            if gpu_clock >= 1000:

                self.gpu_clock.setText(
                    f"{gpu_clock / 1000:.2f} GHz"
                )

            else:

                self.gpu_clock.setText(
                    f"{gpu_clock:.0f} MHz"
                )

        else:

            self.gpu_clock.setText("N/A")

        if self.gpu_clock_stats.minimum is not None:

            minimum_clock = self.gpu_clock_stats.minimum
            maximum_clock = self.gpu_clock_stats.maximum

            if minimum_clock >= 1000:
                self.gpu_clock_min.setText(
                    f"{minimum_clock / 1000:.2f} GHz"
                )
            else:
                self.gpu_clock_min.setText(
                    f"{minimum_clock:.0f} MHz"
                )

            if maximum_clock >= 1000:
                self.gpu_clock_max.setText(
                    f"{maximum_clock / 1000:.2f} GHz"
                )
            else:
                self.gpu_clock_max.setText(
                    f"{maximum_clock:.0f} MHz"
                )

        else:

            self.gpu_clock_min.setText("N/A")
            self.gpu_clock_max.setText("N/A")

        if self.gpu_clock_stats.average is not None:

            mean_clock = self.gpu_clock_stats.average

            if mean_clock >= 1000:
                self.gpu_clock_mean.setText(
                    f"{mean_clock / 1000:.2f} GHz"
                )
            else:
                self.gpu_clock_mean.setText(
                    f"{mean_clock:.0f} MHz"
                )

        else:

            self.gpu_clock_mean.setText("N/A")

        # ------------------------------------------------------
        # Memory Clock
        # ------------------------------------------------------

        if memory_clock is not None:

            if memory_clock >= 1000:

                self.memory_clock.setText(
                    f"{memory_clock / 1000:.2f} GHz"
                )

            else:

                self.memory_clock.setText(
                    f"{memory_clock:.0f} MHz"
                )

        else:

            self.memory_clock.setText("N/A")

        if self.memory_clock_stats.minimum is not None:

            minimum_memory_clock = self.memory_clock_stats.minimum
            maximum_memory_clock = self.memory_clock_stats.maximum

            if minimum_memory_clock >= 1000:
                self.memory_clock_min.setText(
                    f"{minimum_memory_clock / 1000:.2f} GHz"
                )
            else:
                self.memory_clock_min.setText(
                    f"{minimum_memory_clock:.0f} MHz"
                )

            if maximum_memory_clock >= 1000:
                self.memory_clock_max.setText(
                    f"{maximum_memory_clock / 1000:.2f} GHz"
                )
            else:
                self.memory_clock_max.setText(
                    f"{maximum_memory_clock:.0f} MHz"
                )

        else:

            self.memory_clock_min.setText("N/A")
            self.memory_clock_max.setText("N/A")

        if self.memory_clock_stats.average is not None:

            mean_memory_clock = self.memory_clock_stats.average

            if mean_memory_clock >= 1000:
                self.memory_clock_mean.setText(
                    f"{mean_memory_clock / 1000:.2f} GHz"
                )
            else:
                self.memory_clock_mean.setText(
                    f"{mean_memory_clock:.0f} MHz"
                )

        else:

            self.memory_clock_mean.setText("N/A")


def main():

    app = QApplication(sys.argv)

    window = HardwareMonitor()

    window.show()

    sys.exit(
        app.exec()
    )


if __name__ == "__main__":

    main()
