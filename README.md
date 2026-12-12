<!-- START doctoc generated TOC please keep comment here to allow auto update -->
<!-- DON'T EDIT THIS SECTION, INSTEAD RE-RUN doctoc TO UPDATE -->
**Table of Contents**

- [Raspberry Ninja](#raspberry-ninja)
  - [Install](#install)
  - [Try a stream](#try-a-stream)
  - [Use a camera or TV](#use-a-camera-or-tv)
  - [Updating](#updating)
  - [Help](#help)

<!-- END doctoc generated TOC please keep comment here to allow auto update -->

# Raspberry Ninja

Stream a Raspberry Pi camera, USB webcam or HDMI capture card to a browser or OBS over WebRTC. Raspberry Ninja uses [VDO.Ninja](https://vdo.ninja/) and GStreamer to send low-latency video and audio without running a browser on the Pi.

You can also turn a Pi into an HDMI receiver, record a remote stream or save each participant in a room to a separate file.

**[Get started](QUICK_START.md)** · [All guides](docs/README.md) · [Troubleshooting](docs/troubleshooting.md) · [Video demo](https://youtu.be/J0qqXxHNU_c)

<img src="https://github.com/steveseguin/raspberry_ninja/assets/2575698/0b3c7140-5aed-4b21-babb-3c842e2bc010" alt="Raspberry Ninja sends WebRTC video directly to two VDO.Ninja browser viewers" width="390"> <img src="https://github.com/steveseguin/raspberry_ninja/assets/2575698/cf301391-0375-45c9-bb1c-d665dd0fe1bb" alt="Raspberry Ninja receives a browser stream for recording or restreaming" width="390">

## Install

On Raspberry Pi OS, Debian, Ubuntu or Arch Linux, run as a regular user with sudo access.

```bash
cd ~
curl -fL https://raw.githubusercontent.com/steveseguin/raspberry_ninja/main/install.sh -o install-raspberry-ninja.sh && \
  bash install-raspberry-ninja.sh --non-interactive --runtime-only --skip-system-upgrade
```

For an existing checkout, run `bash install.sh --non-interactive --runtime-only --skip-system-upgrade` in that directory. See the [platform guides](installers/README.md) for NVIDIA Jetson, Orange Pi, Windows (WSL) and macOS.

## Try a stream

After installation, send a test pattern without a camera or microphone.

```bash
cd ~/raspberry_ninja
python3 publish.py --test --h264 --noaudio \
  --width 640 --height 360 --framerate 15 --bitrate 500
```

Open the **View at** link from the terminal in a browser, or paste it into an OBS Browser Source. Look for moving video. Press Ctrl+C in the terminal to stop.

## Use a camera or TV

Connect the camera or HDMI display to your Pi. From the Raspberry Ninja directory, run `sudo python3 tools/setup.py`. Choose **Send camera video** or **Show video on a TV** and set a unique stream name and password. The [guided setup](QUICK_START.md#start-at-boot-on-a-raspberry-pi) starts the service and enables it at boot.

| I want to | Guide |
| --- | --- |
| Choose a camera, microphone or encoder | [USB and HDMI capture](docs/operations-guide.md#publish-a-usb-camera-or-hdmi-capture-device) · [Pi cameras](docs/platform-compatibility.md#raspberry-pi-camera-stacks) |
| Use a Pi Zero 2 W | [Low-memory sender and receiver setup](docs/pi-zero-2-w-unattended-webrtc.md) |
| Watch on HDMI or share with multiple viewers | [Receiver](docs/operations-guide.md#run-a-receiver) · [Multiple viewers](docs/operations-guide.md#multiple-viewers-and-stalled-connections) |
| Record video and audio | [Local copy, remote streams, rooms and HLS](docs/recording-guide.md) |
| Connect a media server | [WHIP, WHEP, Meshcast and RTMP](docs/streaming-protocols.md) |
| Send or receive SRT, or bond multiple links | [SRT, OBS and SRTLA setup](docs/srt.md) |
| Use NDI, a virtual camera, OpenCV or MIDI | [Integrations](docs/integrations.md) |
| Check bitrate, devices or logs | [Web dashboard](docs/operations-guide.md#web-dashboard) |

Run `python3 publish.py --help` for the options in your installed version.

## Updating

Update the entire checkout so the Python modules stay in sync. Back up local changes, settings and recordings first.

```bash
cd ~/raspberry_ninja
git pull --ff-only
```

Restart the running process. For a guided install, use `sudo systemctl restart raspberry-ninja-sender` or `sudo systemctl restart raspberry-ninja-viewer`.

## Help

See [common fixes](docs/troubleshooting.md), ask in `#raspberry-ninja` on [Discord](https://discord.vdo.ninja), or [report a problem](docs/troubleshooting.md#reporting-a-problem).

[Releases](https://github.com/steveseguin/raspberry_ninja/releases) · [Contributors](https://github.com/steveseguin/raspberry_ninja/graphs/contributors) · [IRL streaming walkthrough](https://youtu.be/eqC2SRXoPK4)
