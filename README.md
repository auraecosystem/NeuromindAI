# NeuromindAI

NeuromindAI is a modular cognition and robotics research project for autonomous systems. It explores the connection between perception, neural computation, decision-making, memory, learning, and physical execution.

The repository contains experimental Python, C++, Arduino, and ROS 2-related components. Not every component is packaged as a runnable application yet; build status and known integration gaps are documented below.

## System model

```text
Sensors
  │
  ▼
Perception / sensory processing
  │
  ▼
Cognition and decision engine
  ├── Artificial neural networks (ANN)
  ├── Spiking neural networks (SNN)
  ├── Reinforcement-learning experiments
  └── Memory and state
  │
  ▼
Action planning and safety checks
  │
  ▼
Motor / actuator interface
  │
  ▼
Environment feedback
```

The intended separation is:

- **Cognition:** reasoning, decision-making, memory, and learning.
- **Models:** ANN, SNN, and reinforcement-learning experiments.
- **Perception:** camera, LiDAR, and other sensor inputs.
- **Robotics:** ROS 2-related nodes, serial communication, Arduino firmware, and actuators.
- **Swarm:** experimental robot-to-robot messaging.
- **Infrastructure:** local configuration, simulation, and deployment support.

## Repository areas

| Path | Purpose |
| --- | --- |
| `sensors/` | Camera, LiDAR, model, and sensor utility modules |
| `ros2/` | ROS 2 node and launch-file experiments |
| `Arduino/`, `sensor/`, `serial/` | Microcontroller and serial-control experiments |
| `robot_brain_system/` | Decision, reflex, and learning components |
| `Braineuron.ai/` | Brain-oriented documentation, configuration, and scripts |
| `docs/`, `Docs/` | Architecture, deployment, hardware, and project documentation |
| `requirements.txt` | Root Python dependency list |
| `Dockerfile` | Container build experiment |

The repository contains legacy and experimental areas with overlapping responsibilities. This table describes the observed layout; it does not imply that every component is integrated into one executable.

## Build and development

### 1. Prerequisites

The current build configuration uses Python 3.11 as its primary local baseline. A Python 3.11 interpreter and virtual-environment support are required.

The root dependency file includes:

- NumPy, OpenCV, scikit-learn, and PyYAML for numerical and perception work.
- Nengo and PyTorch packages for neural-model experiments.
- PySerial and Paho MQTT for device and messaging experiments.
- Matplotlib, Pillow, and ruamel.yaml for visualization and configuration.

Some dependencies, especially the PyTorch family, are large. Installation time and available wheel support depend on the host operating system and CPU/GPU environment.

### 2. Create an isolated environment

The following keeps the Python environment outside the repository checkout:

```bash
python3.11 --version

VENV_DIR="${NEOMINDAI_VENV:-$HOME/.venvs/neomindai}"
python3.11 -m venv "$VENV_DIR"
source "$VENV_DIR/bin/activate"

python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt
```

To use a different environment location, set `NEOMINDAI_VENV` before running the commands:

```bash
export NEOMINDAI_VENV="$HOME/.venvs/neomindai-dev"
```

### 3. Verify Python dependencies

With the virtual environment activated:

```bash
python - <<'PY'
import cv2
import matplotlib
import nengo
import numpy
import paho.mqtt.client
import PIL
import ruamel.yaml
import serial
import sklearn
import torch
import torchvision
import torchaudio
import yaml

print("NeuromindAI Python dependencies: import check passed")
print("PyTorch:", torch.__version__)
PY
```

This checks that the root requirements can be imported. It does not validate model accuracy, hardware communication, or end-to-end robot behavior.

### 4. ROS 2 development status

The repository contains ROS 2 Python nodes under `ros2/` for synthetic LiDAR publishing, serial motor commands, and MQTT swarm telemetry. A ROS 2 installation is therefore relevant when developing those components. The current LiDAR node publishes deterministic synthetic ranges with populated `LaserScan` metadata; it is not connected to a physical LiDAR sensor.

The `ros2/` directory now has an initial `ament_python` package definition (`package.xml`, `setup.py`, `setup.cfg`), a package resource marker, and installed entry points for the three node modules currently present. The launch file was aligned to those implemented nodes; it no longer references the absent IMU and camera executables.

Build the package from the repository root on a machine with the matching ROS 2 distribution and colcon installed:

```bash
source /opt/ros/<distro>/setup.bash

BUILD_ROOT="${NEUROMINDAI_ROS_BUILD:-$HOME/.cache/neurobot/ros2}"
mkdir -p "$BUILD_ROOT"

colcon build \
  --base-paths "$PWD/ros2" \
  --build-base "$BUILD_ROOT/build" \
  --install-base "$BUILD_ROOT/install" \
  --log-base "$BUILD_ROOT/log"

source "$BUILD_ROOT/install/setup.bash"
ros2 pkg executables neurobot_ros2
```

Replace `<distro>` with the installed ROS 2 distribution. Keep build artifacts outside the checkout. The package scaffolding and launch wiring have been added, but an actual colcon build has not yet been run in this environment; treat compilation and runtime integration as pending verification.

### 5. Hardware and simulation safety

Some scripts open a serial device directly (for example, `/dev/ttyUSB0`) and may enter a continuous read/control loop. Do not run hardware-facing scripts until the correct device, baud rate, wiring, motor power, and emergency-stop behavior have been checked.

The current `simulate.py` is serial-device-oriented rather than a self-contained, hardware-free simulator. It should not be treated as a safe desktop smoke test.

## Tests and validation

A complete, consistently wired root test suite has not yet been established. The repository's CI definitions currently differ in their Python versions and test/install behavior; some commands are conditional or tolerate failures. Do not interpret a green workflow as proof of complete hardware or robotics validation.

For now, validate changes at the component level:

1. Check Python syntax for the specific files changed.
2. Run focused unit tests when they exist for the component.
3. Verify imports in the isolated environment.
4. Test ROS 2 nodes in a ROS 2 environment after package metadata is added.
5. Test serial and actuator code only with the correct hardware setup and a safe stop procedure.

Example syntax check for a selected module:

```bash
python -m py_compile path/to/changed_module.py
```

## Hardware reference

- Board overview: [`Docs/neomind_board.txt`](Docs/neomind_board.txt)
- Wiring notes: [`Docs/Wiring.md`](Docs/Wiring.md)
- Arduino board definition: [`docs/hardware/Arduino.cfml`](docs/hardware/Arduino.cfml)
- Robotics blueprint: [`Docs/blueprint.md`](Docs/blueprint.md)

The board documentation describes an ATmega328P-based board. Confirm the actual board revision and electrical specifications before connecting motors or external loads.

## Architecture and project documentation

- [Introduction](docs/introduction.mdx)
- [Architecture overview](Docs/blueprint.md)
- [Neurobot concept](docs/neurobot.md)
- [Deployment notes](docs/deployment.mdx)
- [Build-up and verification notes](Docs/buildup.md)

## Current build limitations

The repository is an active research codebase, not yet a single reproducible release build. The most important build-system gaps are:

- No root Python package metadata is present, so editable installation (`pip install -e .`) is not currently a supported setup step.
- ROS 2 package scaffolding is present, but colcon compilation and launch/runtime behavior remain unverified.
- The ROS 2 LiDAR publisher emits synthetic data only; physical sensor acquisition and calibration are not implemented.
- CI configuration uses inconsistent Python versions and contains permissive commands that can hide failures.
- A root-level automated test suite and a verified hardware-free simulation path are still needed.

These limitations are stated explicitly so contributors can distinguish working setup steps from planned integration work.
