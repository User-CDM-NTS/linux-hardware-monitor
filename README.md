# Linux Hardware Monitor

A lightweight, cross-vendor hardware monitoring application for Linux, built with Python and PySide6.

Linux Hardware Monitor provides real-time system telemetry for CPU and GPU hardware, including temperatures, utilization, frequency, power, and memory/VRAM information where the hardware and Linux drivers expose those metrics.

The project originally began as a personal Fedora KDE hardware-monitoring tool and has since evolved into a broader Linux application after testing on Fedora KDE and Arch Linux.

## Features

### CPU Monitoring

Linux Hardware Monitor currently provides:

* CPU temperature
* CPU utilization
* CPU frequency
* CPU power, where available
* Current readings
* Minimum readings
* Maximum readings
* Mean/average readings
* Configurable statistics windows

Statistics can be calculated over:

* 1 minute
* 5 minutes
* 10 minutes
* 30 minutes

Telemetry is sampled approximately once per second.

### GPU Monitoring

The application is designed to support NVIDIA, AMD, and Intel graphics hardware.

Depending on the GPU and available Linux driver interfaces, the application can monitor:

* GPU temperature
* GPU utilization
* GPU clock/frequency
* GPU power
* VRAM usage
* VRAM utilization
* Memory clock
* Current readings
* Minimum readings
* Maximum readings
* Mean/average readings

Not every metric is available on every GPU. When Linux or the installed driver does not expose a particular metric, the application reports it as unavailable rather than attempting to estimate the value.

## Hardware Compatibility

### NVIDIA GPUs

NVIDIA GPU monitoring has been tested on physical NVIDIA hardware and is currently the most thoroughly verified GPU implementation.

### AMD GPUs

AMD GPU support has been implemented using Linux hardware interfaces, but additional physical-hardware testing is still needed to verify compatibility across different AMD GPU models and driver configurations.

### Intel GPUs

Intel GPU support is being developed using Linux hardware interfaces. Additional physical-hardware testing is required before Intel GPU support can be considered fully verified.

### AMD CPUs

AMD CPU monitoring is implemented and has been tested on physical AMD hardware.

### Intel CPUs

Intel CPU support requires additional verification on physical Intel hardware. The project does not currently claim complete Intel CPU compatibility.

## Tested Platforms

The application has been developed and tested primarily on:

* Fedora KDE Linux
* Arch Linux

The goal is to remain compatible with Linux distributions that provide the required hardware interfaces, Python environment, PySide6/Qt libraries, and appropriate GPU drivers.

Distribution-specific behavior may vary depending on the kernel, hardware, drivers, and available system interfaces.

## Technology

Linux Hardware Monitor is primarily developed using:

* Python
* PySide6 / Qt
* Linux `/sys` hardware interfaces
* Linux `hwmon`
* Vendor-specific hardware interfaces where necessary
* NVIDIA Management Library (NVML) for NVIDIA GPU telemetry

The application is designed to use lightweight periodic telemetry collection rather than continuously consuming significant system resources.

## Current Interface

The current application provides an overview-oriented monitoring interface containing CPU and GPU telemetry and statistical information.

The current interface includes:

* CPU monitoring
* GPU monitoring
* Current, minimum, maximum, and mean readings
* Configurable statistics intervals
* Runtime information
* A dark-mode-friendly interface
* KDE application launching support

Planned interface areas include:

* **Overview** — primary hardware telemetry
* **Graphs** — live and historical telemetry graphs
* **Thermals** — temperature-focused visualization and utilization gauges
* **System** — system and hardware information
* **About** — application and version information

Some of these areas are planned development features and are not yet part of the current release.

## Recent Changes

Recent development has focused on improving accuracy, usability, and repository organization.

### Application Rename

The project was renamed from **Fedora Hardware Monitor** to **Linux Hardware Monitor** as the project expanded beyond Fedora and was tested on additional Linux distributions.

The application interface and project documentation now use the Linux Hardware Monitor name.

### CPU Frequency Display Fix

CPU frequency display handling was corrected so frequency values are consistently presented in GHz rather than incorrectly switching to MHz for normal CPU operating frequencies.

Current, minimum, maximum, and mean CPU frequency values use the corrected display format.

### Repository Cleanup

The repository was cleaned up to better represent the actual source project.

Changes include:

* Added project documentation
* Added a `.gitignore`
* Removed tracked Python bytecode/cache files
* Updated the repository documentation to reflect Linux rather than Fedora-specific development
* Updated the GUI source with the corrected CPU frequency display

### Application Launcher

A KDE application launcher has been added during local development so the graphical monitor can be launched from the KDE application menu rather than requiring the user to manually locate and execute the Python GUI file.

Portable installation and distribution packaging are still future development goals.

## Project Status

Linux Hardware Monitor is an actively developed personal software-development project.

The current priority is improving the reliability, portability, documentation, and usability of the existing monitoring functionality before expanding the graphical interface.

### Current development priorities

* Additional Intel CPU testing
* Additional AMD GPU testing
* Additional Intel GPU testing
* Hardware compatibility testing
* Portable application launching and distribution
* Copying current telemetry readings
* Live and historical graphs
* Thermal visualization
* Utilization gauges
* Additional GUI improvements

Features listed as development priorities should not be considered completed unless they are present and verified in the current release.

## Running the Application

The project is currently distributed as source code.

Clone the repository:

```bash
git clone https://github.com/User-CDM-NTS/linux-hardware-monitor.git
cd linux-hardware-monitor
```

The graphical application can currently be launched with:

```bash
python3 hardware_monitor_gui.py
```

The project also includes separate development/hardware-monitoring logic in `hardware_monitor_dev.py`.

A simpler installation and application-launch experience is planned for future development so ordinary users do not need to manually choose or execute Python files.

The exact dependencies required may vary depending on the Linux distribution and installed hardware drivers.

## Repository Structure

The primary project components include:

```text
linux-hardware-monitor/
├── hardware_monitor_dev.py
├── hardware_monitor_gui.py
├── README.md
└── .gitignore
```

Generated Python files such as `__pycache__` directories and `.pyc` files are not part of the intended source distribution and are excluded from Git tracking.

## Limitations

Hardware monitoring on Linux depends heavily on the information exposed by the kernel, hardware drivers, and vendor interfaces.

As a result:

* Some telemetry may be unavailable on certain hardware.
* GPU telemetry varies between vendors.
* GPU memory temperature may not be exposed by some NVIDIA GPUs.
* CPU power availability varies by processor and platform.
* Different Linux distributions may expose hardware interfaces differently.
* A feature implemented for a hardware vendor is not automatically considered fully verified until it has been tested on physical hardware.

The project therefore reports unavailable metrics as `N/A` rather than presenting potentially inaccurate information.

## Why This Project Exists

Linux Hardware Monitor was originally created for personal use while troubleshooting and monitoring a Linux desktop system.

After the application was tested on another Linux distribution, the project was expanded from a Fedora-specific tool into a broader Linux hardware-monitoring project.

The goal is to provide a simple, lightweight graphical application that brings commonly requested hardware telemetry together in one interface without unnecessarily consuming system resources.

## Development Philosophy

The project prioritizes:

* Accurate telemetry over estimated values
* Cross-vendor compatibility
* Lightweight resource usage
* Simple presentation
* Clear indication when hardware information is unavailable
* Testing on real hardware
* Incremental development
* Accurate documentation of verified functionality

## Contributing

Bug reports, hardware compatibility information, suggestions, and other feedback are welcome.

If you test Linux Hardware Monitor on hardware or a Linux distribution that has not been tested by the project, useful information includes:

* CPU model
* GPU model
* Linux distribution
* Kernel version
* GPU driver
* Working telemetry
* Missing telemetry
* Incorrect readings

This information can help improve cross-hardware compatibility.

## License

License information will be added as the project moves toward a formal public release.

## Author

**User-CDM-NTS**

GitHub:

https://github.com/User-CDM-NTS

---

Linux Hardware Monitor is a personal software-development project created to explore Linux hardware interfaces, system telemetry, Python application development, graphical application development, and cross-vendor hardware compatibility.
