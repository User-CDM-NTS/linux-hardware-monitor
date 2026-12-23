# Linux Hardware Monitor

Monitor CPU and GPU temperatures, utilization, clock speeds, power draw, and VRAM usage in one Linux desktop window. Built with Python and Qt (PySide6), Linux Hardware Monitor shows current, minimum, maximum, and mean readings side by side.

![Linux Hardware Monitor showing CPU and GPU readings, including GPU hotspot and VRAM temperatures](linux-hardware-monitor-screenshot.png)

> [!IMPORTANT]
> **Administrative privileges and security**
>
> Run Linux Hardware Monitor as your normal desktop user. Downloading the project, adding the menu entry, and running the GUI require no administrator password. Your package manager may ask for authorization to install dependencies.
>
> CPU package power and NVIDIA hotspot and VRAM temperatures may require access to restricted hardware interfaces. **Optional advanced monitoring requires a one-time administrative setup** to install systemd services. Skip this step and the application will still work. Unavailable readings show as `N/A`.
>
> During setup, `sudo` handles authentication. Linux Hardware Monitor never reads, stores, or reuses your password. Normal launches require no password prompt or terminal window.
>
> The CPU reader drops root privileges after opening the energy counter. The optional NVIDIA helper runs as root while connected and reads physical memory through `/dev/mem`. Only enable it if you trust the helper and accept that access. You can enable CPU monitoring separately.

[Installation](#installation) · [Advanced sensors](#advanced-sensors) · [Troubleshooting](#troubleshooting) · [Uninstallation](#uninstallation)

## Features

| Component | Available readings |
| --- | --- |
| CPU | Temperature, utilization, average frequency, package power |
| GPU | Core temperature, utilization, power draw, GPU clock, memory clock |
| GPU memory | VRAM usage and capacity |
| Optional NVIDIA sensors | GPU hotspot and VRAM temperature |

The GUI updates about once per second. CPU utilization needs two samples to establish a reading. Average CPU frequency combines the readable clocks of online logical CPUs.

Choose a rolling window of **1, 5, 10, or 30 minutes**. The default is 5 minutes. Minimum, maximum, and mean use the available samples in that window. For example, after 35 minutes with a 30-minute window, the first 5 minutes have expired. Increasing the window cannot restore discarded samples.

## Installation

Download and extract the repository or clone it with Git. Run the remaining commands from the project directory.

```bash
git clone https://github.com/User-CDM-NTS/linux-hardware-monitor.git
cd linux-hardware-monitor
```

### Fedora

Install the Qt bindings.

```bash
sudo dnf install python3-pyside6
```

For NVIDIA telemetry, install the Python bindings and make sure your NVIDIA driver is working.

```bash
sudo dnf install python3-py3nvml
```

### Alternative Python virtual environment

Create and activate a virtual environment.

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Choose one dependency set.

| Setup | Command |
| --- | --- |
| Standard | `python3 -m pip install -r requirements.txt` |
| With NVIDIA telemetry | `python3 -m pip install -r requirements-nvidia.txt` |

### Launch the application

Run the GUI directly to check your readings.

```bash
python3 hardware_monitor_gui.py
```

To add **Linux Hardware Monitor** to your desktop application menu, run the following as your normal user.

```bash
bash install.sh
```

The launcher uses the current project directory and Python interpreter. Keep both in place. If you move the project or change Python environments, run the installer again. When replacing an existing entry, the installer prints its backup location.

## Advanced sensors

These optional services require systemd. Check for existing listeners before installing. If both are active and readings work, skip installation.

```bash
systemctl is-active lhm-cpu.socket lhm-gpu.socket
```

### Hardware requirements

- **CPU package power** uses the package 0 energy counter at `/sys/class/powercap/intel-rapl:0/energy_uj`. The reader calculates watts from changes in energy over time and switches to the `nobody` account before sampling.
- **NVIDIA hotspot and VRAM temperatures** require a compatible GPU and a separately installed [gputemps](https://github.com/ThomasBaruzier/gddr6-core-junction-vram-temps) executable with JSON support. The installer expects a regular file at `/usr/local/bin/gputemps`, owned by `root:root` with mode `0755`. The helper targets GPU 0.

### Enable readings

Review `advanced.sh`, the files in `systemd/`, and any third-party helper before granting administrative access. From your desktop account, choose the command for the sensors you want.

| Sensors | One-time setup |
| --- | --- |
| CPU only | `sudo /usr/bin/bash advanced.sh cpu` |
| NVIDIA only | `sudo /usr/bin/bash advanced.sh gpu` |
| Both | `sudo /usr/bin/bash advanced.sh both` |

Open the monitor and allow a few seconds for readings to appear.

### How access works

The installer configures Unix sockets under `/run` with mode `0600` for the account that invoked `sudo`. Any process running as that user can connect. Each connection starts a dedicated reader. Readers exit after disconnection, while the socket listeners remain enabled across reboots.

The setup leaves hardware device permissions and sudoers rules unchanged.

## Technical Overview

The PySide6 interface refreshes once per second. The Python backend reads Linux system counters and hardware sensors, calculates CPU utilization from changes between samples, and uses NVIDIA Management Library (NVML) bindings when available.

Two independent Unix domain sockets connect the desktop application to optional systemd readers. One calculates CPU package power from the change in energy over elapsed time. The other streams NVIDIA hotspot and VRAM temperatures as JSON. The GUI reads both streams without blocking the interface. If either stream stops, its readings expire and the client retries the connection.

The rolling statistics use elapsed time to discard old samples. Missing readings are excluded from the calculations so a disconnected sensor does not introduce false zeroes.

## Compatibility and testing

All eight automated tests passed. The desktop application and advanced readings were tested on Fedora 45 KDE with an AMD Ryzen 9 5900XT and NVIDIA GeForce RTX 3080 10 GB. The release candidate reused the previously installed sensor services. Fresh installation and removal of the portable services still need verification.

AMD and Intel GPU support is partial. Available sensors vary by hardware, driver, kernel, and firmware. The advanced readers currently target one CPU package and one NVIDIA GPU.

Run the automated tests from the project directory.

```bash
python3 -m unittest -v test_sensors test_monitor
```

The tests cover rolling statistics, CPU calculations, socket streams, simulated hardware panels, and startup without NVIDIA bindings. They do not establish the physical accuracy of a sensor.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| The menu entry fails to open | Run `python3 hardware_monitor_gui.py` from the project directory to see errors. Check the Python environment and rerun `bash install.sh` if paths changed. |
| CPU power shows `N/A` | Check that the package energy counter exists and the CPU listener is active. |
| NVIDIA readings are missing | Check the driver with `nvidia-smi` and confirm that the selected Python environment includes `py3nvml`. |
| Only hotspot and VRAM temperature are missing | Check the GPU listener, helper installation, and hardware support. |

Inspect recent service messages with the following command.

```bash
journalctl -b -u 'lhm-cpu@*.service' -u 'lhm-gpu@*.service' -n 40 --no-pager
```

To check shutdown, close all monitor windows, wait five seconds, and run the following command. With no other clients connected, no running readers should appear.

```bash
systemctl list-units --state=running 'lhm-*@*.service'
```

## Uninstallation

Close the application. If you installed advanced monitoring, use the same account and installer version that installed the services.

```bash
sudo /usr/bin/bash advanced.sh remove
```

Removal checks installed files against the installer version and stops if they differ. It leaves the separately installed `gputemps` executable in place.

Remove the application menu entry from the same checkout as your normal user.

```bash
bash install.sh remove
```

## Why This Project Exists

Linux Hardware Monitor originated from my transition from Windows to Linux. While using Windows, I relied on hardware monitoring utilities such as HWiNFO and HWMonitor to track component temperatures, power consumption, utilization, and other system metrics.

After experiencing persistent driver issues that remained unresolved even after an in-place Windows reinstallation, I decided to transition entirely to Linux.

Following the transition, I explored several hardware monitoring solutions but was unable to find one that fully met my preferences for functionality, presentation, and ease of use.

This led me to develop Linux Hardware Monitor, initially focusing on real-time CPU and GPU temperature monitoring. The project has since evolved into a more comprehensive hardware monitoring utility, designed to provide essential system metrics through a clean, straightforward interface.

The goal is to provide Linux users with an accessible, reliable, and informative hardware monitoring experience while expanding compatibility across different hardware manufacturers and Linux distributions.

## Third-party acknowledgments

The desktop interface uses PySide6. Standard NVIDIA telemetry uses py3nvml. The optional [gputemps utility](https://github.com/ThomasBaruzier/gddr6-core-junction-vram-temps) provides hotspot and VRAM temperature readings. The version tested carries the Apache License 2.0. This repository does not bundle its source or executable.

## Contributing

Hardware compatibility reports and bug reports are welcome. Include your Linux distribution, kernel, CPU, GPU, driver version, and the readings affected. Remove personal information from logs and screenshots before posting.

## Author

[User-CDM-NTS](https://github.com/User-CDM-NTS)
