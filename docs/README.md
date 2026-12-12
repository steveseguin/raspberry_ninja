# Raspberry Ninja guides

[Install and try a stream](../QUICK_START.md) to send video to OBS or a browser, or set up a Raspberry Pi as an HDMI receiver.

## Streaming and recording

| Goal | Guide |
| --- | --- |
| Choose a camera or microphone | [USB and HDMI capture](operations-guide.md#publish-a-usb-camera-or-hdmi-capture-device) · [Pi cameras](platform-compatibility.md#raspberry-pi-camera-stacks) · [Audio](operations-guide.md#add-audio) |
| Send one stream to multiple viewers | [Multiple viewers](operations-guide.md#multiple-viewers-and-stalled-connections) |
| Add a clock or buffer time to video | [Timestamp overlays](operations-guide.md#add-a-timestamp-or-clock) |
| Show video on a TV | [HDMI receiver and reconnect settings](operations-guide.md#run-a-receiver) |
| Save video and audio | [Recording a stream or room](recording-guide.md) · [HLS](recording-guide.md#hls-recording) · [Combine files](recording-guide.md#combine-separate-audio-and-video) |
| Connect a relay or streaming service | [WHIP, WHEP, Meshcast, RTMP and TURN](streaming-protocols.md) |
| Send video to OBS or receive an encoder | [SRT input and output](srt.md) · [SRTLA bonding](srt.md#bond-multiple-links-with-srtla) |
| Integrate with other software | [NDI, virtual cameras, OpenCV, room alerts and MIDI](integrations.md) · [Whisper transcription](integrations.md#audio-transcription) |

## Setup and monitoring

- [Platform installers](../installers/README.md) and [hardware compatibility](platform-compatibility.md)
- [Pi Zero 2 W setup](pi-zero-2-w-unattended-webrtc.md) and [unattended operation checklist](unattended-validation-checklist.md)
- [Settings in JSON](operations-guide.md#save-settings-in-a-json-configuration), [start at boot](operations-guide.md#run-unattended-with-systemd) and [web dashboard](operations-guide.md#web-dashboard)

Run commands from the repository directory. Replace example stream IDs, rooms and device paths with yours. Use matching passwords. `--password false` disables the extra VDO.Ninja encryption layer and is intended for isolated tests.

## Support

[Find a fix by symptom](troubleshooting.md) · [Ask on Discord](https://discord.vdo.ninja) · [Report a problem](troubleshooting.md#reporting-a-problem) · [Project home](../README.md)
