# SRT and SRTLA streaming on Raspberry Pi

Use `--srt` to send video to OBS or an SRT receiver. Use `--srt-input` to bring an encoder into VDO.Ninja. For multiple network links, [send to an SRTLA relay](#bond-multiple-links-with-srtla).

## Send a test stream

Start your receiver first. On the same computer, you can use FFplay with SRT support in one terminal.

```bash
ffplay "srt://127.0.0.1:9000?mode=listener"
```

In another terminal, run this from the Raspberry Ninja directory. You should see a moving test pattern and hear test audio.

```bash
python3 publish.py --test --width 640 --height 360 --framerate 15 \
  --bitrate 500 --srt "srt://127.0.0.1:9000"
```

For a remote receiver, use its address in place of `127.0.0.1` and have it listen on its network address. Replace `--test` with [your camera and audio settings](operations-guide.md#publish-a-usb-camera-or-hdmi-capture-device). Press Ctrl+C to stop.

## Connect OBS to the Pi

One end listens on a UDP port. The caller connects to that address and port. Either end can send video. To have the Pi listen, start the publisher first.

```bash
python3 publish.py --test --noaudio --width 640 --height 360 --framerate 15 \
  --srt "srt://:9000"
```

In OBS, add a **Media Source**, uncheck **Local File** and set **Input** to `srt://PI_ADDRESS:9000?mode=caller`. Replace `PI_ADDRESS` with the Pi's address. Set **Input Format** to `mpegts`. See the [OBS SRT guide](https://obsproject.com/kb/srt-protocol-streaming-guide) for screenshots.

`srt://:9000` listens on all IPv4 interfaces. To use just one interface, enter its local address and add `?mode=listener`. For a local test, use `srt://127.0.0.1:9000?mode=listener`.

With `--save`, a live camera can keep recording between callers when `srtsink` supports `wait-for-connection`. Files and pipes wait for the receiver. A viewer joining midstream may need to wait for the next keyframe.

## Stream settings

- **Video** uses H.264 by default. Select `--h265` for a compatible receiver and encoder. Check the selected encoder in the terminal. Use `--bitrate 2500` for 2,500 kbps when encoding.
- **Audio** uses 48 kHz mono AAC. Set `--audiobitrate 64` for 64 kbps. Use `--noaudio` for video only or `--novideo` for audio only.
- **Recording** with `--save` writes a timestamped Matroska file in the current directory. Use `--clockstamp` for a visible clock on decoded video. Passthrough sources such as `--filesrc2 clip.mp4` keep the original frames.
- **Latency** uses milliseconds. Try `--srt-latency 250` and increase it on unstable links. A `latency` URL parameter also uses milliseconds here. Divide [FFmpeg latency values](https://ffmpeg.org/ffmpeg-protocols.html#srt) in microseconds by 1,000.
- **Stream ID** goes on the caller. Give `--srt-streamid` the exact value your service provides, including any punctuation. `--streamid` names a VDO.Ninja stream.
- **Encryption** uses the same `--srt-passphrase` on both ends (10 to 79 bytes). The VDO.Ninja `--password` setting is separate.

Keep private values in a [local JSON config](operations-guide.md#save-settings-in-a-json-configuration) outside the checkout. Replace the example values, restrict file access and run `python3 publish.py --config ~/camera-srt.json`.

```json
{
  "srt": "srt://receiver.example:9000",
  "srt_streamid": "#!::r=camera,m=publish",
  "srt_passphrase": "REPLACE_WITH_YOUR_PASSPHRASE",
  "srt_latency": 250,
  "noaudio": true
}
```

URLs accept `mode`, `latency`, `streamid`, `passphrase` and `pbkeylen` (16, 24 or 32 bytes with encryption). Quote the URL in a shell. Use `%26` for an ampersand inside a value. Separate SRT settings take precedence over URL parameters.

## Send video from another program

To pipe an H.264 clip into SRT without re-encoding the video, send it as MPEG-TS so the source timestamps reach Raspberry Ninja.

```bash
ffmpeg -re -i clip.mp4 -an -c:v copy -f mpegts - | \
  python3 publish.py --pipein mpegts --noaudio --srt "srt://127.0.0.1:9000"
```

For a clip with audio, use `-c:a aac` instead of `-an` and omit `--noaudio`. Programs that only output raw H.264 can use `--pipein h264 --noaudio`, but that pipe does not carry the original presentation timestamps. Use MPEG-TS for variable-frame-rate clips or when recording with `--save`.

Use `--pipein auto` to decode and re-encode. For raw frames, match the source exactly, for example `--pipein raw --format NV12 --width 640 --height 360 --framerate 15 --noaudio`.

## Bring an SRT encoder into VDO.Ninja

Set the encoder to send MPEG-TS with H.264 video and AAC audio. If the encoder listens, use its address as the input.

```bash
python3 publish.py --srt-input "srt://ENCODER_ADDRESS:9000" --streamid camera
```

Open the printed viewer link. If the encoder calls the Pi, use `--srt-input "srt://:9000"` instead. Add `--save` to start receiving and recording before a viewer connects. Use `--noaudio` for video only or `--novideo` for audio only.

Video passes through without transcoding. Audio is converted for the destination. To publish to a media server instead, pair `--srt-input` with [`--whip` or `--rtmp`](streaming-protocols.md).

## Bond multiple links with SRTLA

Use a Linux sender, a compatible SRTLA v2 relay and the [BELABOX SRTLA sender](https://github.com/BELABOX/srtla). The relay must support SRTLA. An ordinary SRT listener accepts direct `--srt` streams.

1. Build `srtla_send` using the upstream instructions and put the executable on your `PATH`. Verify it with `command -v srtla_send`.
2. Run `ip -br -4 address`. Create `~/srtla-ips.txt` with one **local IPv4 address** per line. Use the addresses of the interfaces you want to bond. Each source address needs its own working route to the relay. Check each with `ip route get RELAY_IP from LOCAL_IP`.
3. Replace the relay host, port and stream ID below with your provider's settings.

```bash
python3 publish.py --test --width 640 --height 360 --framerate 15 \
  --srtla "srtla://relay.example:5000" --srtla-ips ~/srtla-ips.txt \
  --srt-streamid "STREAM_ID" --srt-latency 1000
```

Raspberry Ninja starts `srtla_send`, sends SRT to it on loopback and stops it when you exit. The helper listens on all IPv4 interfaces. Keep its UDP input private. Set `--srtla-local-port PORT` if you need a fixed port. One address can test connectivity. Bonding needs at least two independent links.

## Troubleshoot SRT

| Symptom | What to check |
| --- | --- |
| Missing plugin | Run `gst-inspect-1.0 srtsink` and `gst-inspect-1.0 mpegtsmux` for output, or check `srtsrc` and `tsdemux` for input. On Debian or Ubuntu, check `gstreamer1.0-plugins-bad`. |
| No AAC encoder | Try `--noaudio`. For audio, check `fdkaacenc`, `voaacenc` or `avenc_aac` with `gst-inspect-1.0`. |
| Waiting for a connection | Check caller and listener roles, UDP port, stream ID and matching passphrases. Test on loopback first. |
| The stream connects but stays blank | Start with H.264, check that the receiver accepts MPEG-TS and wait for a keyframe. For a video-only encoder, add `--noaudio`. |
| SRTLA exits or only one link works | Check the helper's output, refresh the IP list after reconnecting a modem, verify each route and restart the publisher. |

[All guides](README.md) · [Recording](recording-guide.md) · [Troubleshooting](troubleshooting.md)
