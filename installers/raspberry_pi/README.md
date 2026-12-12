# Raspberry Ninja on Raspberry Pi OS

Start with a fresh Raspberry Pi OS or Raspberry Pi OS Lite image and follow the [quick start](../../QUICK_START.md). For a Pi Zero 2 W, use the [low-memory guide](../../docs/pi-zero-2-w-unattended-webrtc.md).

- [Choose a CSI camera source](../../docs/platform-compatibility.md#raspberry-pi-camera-stacks) or [check a USB camera and HDMI capture card](../../docs/operations-guide.md#publish-a-usb-camera-or-hdmi-capture-device).
- [Start a camera sender or TV receiver at boot](../../QUICK_START.md#start-at-boot-on-a-raspberry-pi).
- [Check a blank HDMI display](../../docs/troubleshooting.md#receiver-works-headlessly-but-not-on-hdmi) or [find a missing camera](../../docs/troubleshooting.md#camera-or-microphone-missing).

## Running the Raspberry Ninja code for the first time

If the image already has a checkout, [update it in place](../../README.md#updating) and keep your configuration and recordings. Run the [test pattern](../../QUICK_START.md#optional-one-time-test) first.

For a Pi camera with the `libcamerasrc` GStreamer element, try the following command from the project directory.

```bash
python3 publish.py --libcamera --rpi --noaudio
```

If an older image provides `rpicamsrc` and motion looks choppy, try `python3 publish.py --rpicam --noaudio`. Check `python3 publish.py --help` for available options.

### Camera considerations

| Input | Where to start |
| --- | --- |
| Official CSI camera | Check `rpicam-hello --list-cameras` or `libcamera-hello --list-cameras` and the [available GStreamer source](../../docs/platform-compatibility.md#raspberry-pi-camera-stacks). |
| USB webcam or HDMI capture | Check the [advertised modes](../../docs/operations-guide.md#publish-a-usb-camera-or-hdmi-capture-device). Use `--raw` for uncompressed video. If MJPEG decode stalls, try `--soft-jpeg`. |
| HDMI to CSI bridge | Check lane count, input timing and audio connections. Some boards require separate I2S wiring. See the [C779 setup script](setup_c779.sh) for that bridge. |
| Third-party CSI sensor | Check the sensor, driver and device-tree overlay for your board and OS. |

Start at a supported low resolution with `--noaudio`. Increase resolution and frame rate one at a time, then [add audio](../../docs/operations-guide.md#add-audio). If sync drifts, check the USB microphone separately and lower the video load.

On an original Pi Zero or Zero W, start with a CSI camera where possible. For USB capture on a Pi 2 or 3, start at 720p or lower. Pi 4 performance depends on the capture format and encoder. Pi 5 uses a software fallback with `--rpi`. See [encoder selection by board](../../docs/platform-compatibility.md#raspberry-pi-generations).

## Setting up auto-boot

Run `sudo python3 tools/setup.py` in the project directory. For custom service names, device paths or retry settings, see [unattended setup](../../docs/operations-guide.md#run-unattended-with-systemd).

On older images, check `systemctl status raspininja` before installing another sender. Two services opening the same camera can cause a device-busy error.

## Power supply

Use a supply and cable rated for your Pi and its USB devices. If the board resets or disconnects under load, check `vcgencmd get_throttled` and the [power and performance guide](../../docs/troubleshooting.md#memory-swap-temperature-or-packet-loss-grows).

## Optimizing the Pi to reduce packet loss

1. Check [bitrate and packet loss](../../docs/operations-guide.md#web-dashboard) with one viewer. Leave upload capacity for audio and repair traffic.
2. Compare wired Ethernet with Wi-Fi. Lower the bitrate, resolution or frame rate if the network or encoder can't keep up.
3. For uneven playback, try appending `&buffer=300` to the VDO.Ninja viewer link. This trades extra latency for smoother playback. Remove it if the delay is too high.

### LED indicator light

On a Pi with GPIO support, `--led` controls a status LED on physical pin 12. Use a suitable series resistor. The LED is dim while waiting and brighter with an active outbound connection. If you also use [room join alerts](../../docs/integrations.md#room-join-alerts), choose a different pin for them.

## Older images and manual installation

Use these notes for existing setups that depend on the older camera stack, drivers or GStreamer build. For a package-based installation on an older image, see the [legacy installer notes](simpleinstall.md).

### Installing from the provided image

Download and extract the [October 2023 Bullseye image](https://drive.google.com/file/d/1vWkznU544qkRsal1GyIj4YZ-O2pNFCfh/view?usp=sharing).

The 64-bit Bullseye Lite image includes GStreamer 1.22 and starts in a console. Check that the board supports it. Write the image to a microSD card of at least 16 GB. This overwrites the target card.

#### Setting up and connecting the image

On the boot partition of this image, copy `wpa_supplicant.conf.sample` to `wpa_supplicant.conf` and set your Wi-Fi SSID and password, or use Ethernet. Connect with a display and keyboard or SSH.

#### Login info for the image

Use these credentials for the October 2023 image.

```
username: vdo
password: ninja
```

Some earlier images use the following defaults.

```
username: pi
password: raspberry
```

Change the default password on first login. Use `sudo raspi-config` for local settings and [update the checkout](../../README.md#updating) before use.

### Building the image from scratch instead

The `installer.sh` in this directory is for rebuilding the older software stack. For current Raspberry Pi OS, use the [runtime installer](../../QUICK_START.md#install-raspberry-ninja).

## Legacy camera support

Keep the camera stack that works with your sensor. Older images may offer a legacy camera setting in `raspi-config`. Check for the legacy GStreamer source separately from `rpicam-hello` with `gst-inspect-1.0 rpicamsrc`.
