# Raspberry Ninja on Ubuntu and Debian

Use the [runtime installer](../../QUICK_START.md#install-raspberry-ninja) to install Python and GStreamer dependencies from your distribution. Then [send a test pattern](../../QUICK_START.md#optional-one-time-test) before connecting a camera or microphone.

If Python cannot import `gi`, try `/usr/bin/python3 publish.py --help`. If that works, use the system interpreter or a virtual environment with access to system packages.

[Camera and audio setup](../../docs/operations-guide.md#publish-a-usb-camera-or-hdmi-capture-device) · [Codec checks](../../docs/troubleshooting.md#collect-an-environment-bundle) · [All guides](../../docs/README.md)
