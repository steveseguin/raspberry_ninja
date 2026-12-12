# Stream a Raspberry Pi camera to OBS or a browser

Use a test pattern first, then choose a camera sender or HDMI receiver. The same test works on a Linux desktop.

## Install Raspberry Ninja

On Raspberry Pi OS, Debian, Ubuntu or Arch Linux, open a terminal as a regular user with sudo access.

```bash
cd ~
curl -fL https://raw.githubusercontent.com/steveseguin/raspberry_ninja/main/install.sh -o install-raspberry-ninja.sh && \
  bash install-raspberry-ninja.sh --non-interactive --runtime-only --skip-system-upgrade
```

This installs the runtime without a full OS upgrade. Arch uses the current local package databases. If you already cloned the repository, run `bash install.sh --non-interactive --runtime-only --skip-system-upgrade` inside it instead.

For Jetson, Orange Pi, Windows (WSL) or macOS, follow the [platform guide](installers/README.md). On a Pi Zero 2 W, see the [low-memory setup](docs/pi-zero-2-w-unattended-webrtc.md).

## Optional one-time test

After installation succeeds, run this from the project directory. No camera or microphone is required.

```bash
cd ~/raspberry_ninja
python3 publish.py --test --h264 --noaudio \
  --width 640 --height 360 --framerate 15 --bitrate 500
```

1. Copy the full **View at** link printed in the terminal. The test generates a new stream ID each time.
2. Open it in a browser. To use OBS, add a **Browser** source, paste the link into **URL** and set the size to 640 by 360.
3. Check for moving video, then press Ctrl+C in the terminal to stop.

The link appears before anyone connects. If the browser keeps waiting, [check the connection](docs/troubleshooting.md#signaling-connects-but-bitrate-stays-at-zero). To check software codecs offline, run `python3 tools/media_self_test.py`.

## Start at boot on a Raspberry Pi

Connect the camera or TV first. On a Pi running Linux with systemd, run this from the project directory.

```bash
sudo python3 tools/setup.py
```

Choose a unique stream name using letters, numbers, hyphens or underscores. Set a private password and use the same name and password at both ends.

- **Send camera video** lets you select a camera and an optional microphone. Open the printed viewer link in your browser or OBS. If the camera won't start, [check its capture modes](docs/troubleshooting.md#camera-or-microphone-missing).
- **Show video on a TV** waits for a sender on the chosen stream. On a second Pi, choose **Send camera video** with the same details. For a browser sender, use the **Sender URL** in the receiver's service log and allow camera access.

Setup starts the selected service now and at boot. Run setup again to change that service. For one-off commands, see [USB camera capture](docs/operations-guide.md#publish-a-usb-camera-or-hdmi-capture-device) or [HDMI playback](docs/operations-guide.md#run-a-receiver).

## Check the service

For a receiver, run the following. For a sender, replace `raspberry-ninja-viewer` with `raspberry-ninja-sender` in both commands.

```bash
sudo systemctl status raspberry-ninja-viewer --no-pager
sudo journalctl -u raspberry-ninja-viewer -b -n 60 --no-pager
```

Keep viewer and sender links private. Copy the full link to preserve spaces and punctuation in the password. With an older Raspberry Ninja endpoint that uses an unescaped password, use `--raw-password` or `"raw_password": true` on the updated endpoint.

[Save settings in JSON](docs/operations-guide.md#save-settings-in-a-json-configuration) · [Advanced service setup](docs/operations-guide.md#run-unattended-with-systemd) · [Troubleshooting](docs/troubleshooting.md) · [All guides](docs/README.md)
