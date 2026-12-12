# Connect VDO.Ninja to other apps and devices

Run these commands from the Raspberry Ninja directory. Replace `STREAM_ID` and `ROOM_NAME` with the names used by the sender. Add `--password 'YOUR_PASSWORD'` when the sender uses a custom password.

## NDI output

On Linux, check for the GStreamer NDI sink with `gst-inspect-1.0 ndisink`. If it's missing, review the [included NDI installer](../ndi/install_ndi.sh). It installs the SDK and builds the GStreamer plugin with Rust. Run it from the project directory with `bash ndi/install_ndi.sh`, then check for the sink again.

To bring one remote VDO.Ninja stream into an NDI receiver, run the following.

```bash
python3 publish.py --ndiout STREAM_ID
```

For a separate source per room participant, use the following command.

```bash
python3 publish.py --room ROOM_NAME --room-ndi
```

The default direct mode creates separate `_video` and `_audio` sources. If your switcher needs a single source, add `--ndi-combine`. Remove it if the combined stream freezes. Room discovery requires a signaling server that tracks membership. A custom relay using `--puuid` cannot supply the participant list.

## Virtual webcam

Send a remote video to a writable V4L2 output, such as a configured `v4l2loopback` device or a USB UVC gadget. Check which node supports video output first.

```bash
v4l2-ctl --list-devices
v4l2-ctl -d /dev/video2 -D
python3 publish.py --view STREAM_ID --v4l2sink /dev/video2
```

`--v4l2sink` also accepts a numeric index. If the chosen node is unavailable, check the log for the selected fallback before opening the camera in another app. Raspberry Pi ISP and codec nodes are excluded. A blue frame keeps the output active while waiting for video.

The default is 1280x720 YUY2 at 30 fps. To change the output mode, use a format supported by the receiving app.

```bash
python3 publish.py --view STREAM_ID --v4l2sink 2 \
  --v4l2sink-width 1920 --v4l2sink-height 1080 \
  --v4l2sink-fps 30 --v4l2sink-format YUY2
```

If automatic I/O selection fails, try `--v4l2sink-io-mode 1` for read/write mode. To capture *from* a device, use [`--v4l2`](operations-guide.md#publish-a-usb-camera-or-hdmi-capture-device).

## NumPy and OpenCV

Use `python3 publish.py --framebuffer STREAM_ID` to receive raw video frames in shared memory. Install NumPy in the same Python environment and follow the [frame processing examples](../convert_to_numpy_examples/readme.md) or [video walkthrough](https://www.youtube.com/watch?v=LGaruUjb8dg). Use `--fdsink STREAM_ID` for a pipe or `--view STREAM_ID` for an HDMI display.

## Room join alerts

Use `--room-monitor` to receive join events without recording. Pick one or more outputs. They also work with `--record-room` and `--room-ndi`.

```bash
python3 publish.py --room ROOM_NAME --room-monitor --join-webhook https://example.com/hook
python3 publish.py --room ROOM_NAME --room-monitor --join-notify-topic TOPIC
python3 publish.py --room ROOM_NAME --room-monitor --join-postapi https://example.com/postapi
python3 publish.py --room ROOM_NAME --room-monitor --join-gpio-pin 12 --join-gpio-pulse 0.4
```

GPIO uses physical BOARD pin numbers. Add `--join-gpio-active-low` for an active-low pulse. If you use `--led` for the connection indicator, reserve pin 12 for the LED and choose a different pin for join alerts.

## MIDI

Install `python-rtmidi`, connect a MIDI device and run `python3 publish.py --midi`. This mode disables audio and video. Add `&midiout` to the printed viewer link to send MIDI from the browser to the Pi's first local device. Add `&midiin` to forward MIDI from the Pi to the browser. Both directions can share a connection. [Watch the MIDI demo](https://youtu.be/Gry9UFtOTmQ).

## Audio transcription

The optional `record.py` app records one VDO.Ninja stream and runs Whisper locally after you stop it. Use a computer with room for the medium model and FFmpeg. From the project directory, use a Python environment that can run `publish.py` and import the system GStreamer bindings.

```bash
python3 -m venv --system-site-packages ~/.venvs/raspberry-ninja
source ~/.venvs/raspberry-ninja/bin/activate
python3 -m pip install openai-whisper fastapi uvicorn python-multipart jinja2
python3 record.py --host 127.0.0.1 --port 9000
```

The first run downloads the model. Open `http://127.0.0.1:9000/`, enter the room name and the publisher's stream ID in **Record ID**, then select **Start Recording**. Choose the language and select **Stop and Transcribe** within an hour. Use a unique stream ID for each session.

Read the result in the browser or in `stt/STREAM_ID_speech.txt`. Successful transcription removes the source audio. Use [ordinary recording](recording-guide.md) if you need to keep it.

For automation, `POST /rec` accepts `room` and `record` as form fields and returns an HTML page with the process ID. Send `record`, `process_pid` and `language` to `POST /stop` for the JSON result. Read the local text file for private use. `GET /stt?id=STREAM_ID` also runs `ipfs add`, which requires IPFS and can share the transcript.

To use the command line instead of the web app, note the PID printed by the first command and use it in the second.

```bash
python3 record.py --room ROOM_NAME --record STREAM_ID
python3 record.py --stop --record STREAM_ID --pid PID --language en
```

[All guides](README.md) · [Troubleshooting](troubleshooting.md)
