# Platform-specific installers

On Raspberry Pi OS, Debian, Ubuntu or Arch Linux, follow the [quick start](../QUICK_START.md) for installation and a first stream. If the repository is already cloned, run the following from the project directory.

```bash
bash install.sh --non-interactive --runtime-only --skip-system-upgrade
```

The platform directories contain additional notes and scripts for hardware-specific or manually managed installations:

| Platform | Guide | Important distinction |
| --- | --- | --- |
| Raspberry Pi | [raspberry_pi](raspberry_pi/README.md) | Pi generation, OS camera stack, and hardware encoder differ |
| NVIDIA Jetson | [nvidia_jetson](nvidia_jetson/README.md) | JetPack/L4T controls NVIDIA plugins and NVMM behavior |
| Orange Pi | [orangepi](orangepi/README.md) | Rockchip MPP availability depends on image and kernel |
| Ubuntu/Debian | [ubuntu](ubuntu/README.md) | Desktop packages and generic software paths |
| Windows Subsystem for Linux | [wsl](wsl/README.md) | Camera, audio, display, and USB access are constrained by WSL |
| macOS | [mac](mac/readme.md) | Homebrew-based experimental setup |

Do not assume a platform guide's dated package versions apply to a newer image. Inventory the actual environment and use capability-based fallbacks described in the [platform compatibility guide](../docs/platform-compatibility.md).

After installation, [try a stream without a camera](../QUICK_START.md#optional-one-time-test). For a Pi Zero 2 W, follow the [low-memory guide](../docs/pi-zero-2-w-unattended-webrtc.md).
