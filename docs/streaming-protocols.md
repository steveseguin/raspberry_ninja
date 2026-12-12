# WHIP, WHEP and RTMP streaming

Use [WHIP](#whip-publishing) to send a camera to a WebRTC media server, [WHEP](#whep-playback-and-meshcast) to receive a relay stream, or [RTMP](#rtmp-output) to stream to a service with an ingest URL. For a direct browser or OBS connection, use the [quick start](../QUICK_START.md).

## WHEP playback and Meshcast

Raspberry Ninja automatically follows WHEP playback URLs advertised by VDO.Ninja
publishers using Meshcast, Meshcast2, MediaMTX, or `whepshare`/`whepsrc`. This works
with `--view`, `--record`, room recording, and the existing receiver outputs. The
VDO.Ninja connection remains available for discovery and controls. Relay audio
and video arrive through a separate WebRTC connection.

WHEP reception uses Python HTTP signaling and the existing GStreamer `webrtcbin`.
It does **not** require `whepsrc`, Rust, or `gst-plugins-rs`. WHIP publishing
also uses Python signaling by default, as described below.

```bash
# Follow the publisher's advertised relay automatically
python3 publish.py --view STREAM_ID
python3 publish.py --record STREAM_ID

# Explicitly request P2P instead (alias: --nomeshcast)
python3 publish.py --view STREAM_ID --nowhep

# Receive a WHEP endpoint directly, without a VDO.Ninja signaling connection
python3 publish.py --whep "https://relay.example/stream/whep"
python3 publish.py --whep "https://relay.example/stream/whep" --record recording_name
```

Use `--whep-token TOKEN` when a direct endpoint requires bearer authentication.
Tokens advertised by publishers are applied automatically. `--noaudio` and
`--novideo` select the output tracks. With relay discovery enabled, Raspberry Ninja
requests both tracks and filters the output locally. Some WHIP publishers switch
to P2P when a viewer requests only audio or video. This can receive an unused track
even from ordinary P2P publishers. Use `--nowhep` for a selective P2P request.
Existing STUN/TURN settings also apply to WHEP.
`--whepplay` is an alias for `--whep`.

The receiver follows the publisher's advertised `type: "whep"` endpoint. This covers `&meshcast`,
`&meshcast2`, and `&mediamtx` when they advertise WHEP. A legacy Meshcast
advertisement with `type: "meshcast"` uses a different protocol. Request P2P with
`--nowhep` in that case. The `meshcast1` name alone does not guarantee WHEP.

In VDO.Ninja, `&whepplay=URL` (alias `&whep=URL`) plays an endpoint in that browser.
To advertise an external endpoint under a VDO.Ninja stream ID, use
`&push=STREAM_ID&whepshare=URL` (alias `whepsrc`), with `whepsharetoken` when
needed. URL-encode the endpoint when putting it inside a browser URL. A Raspberry
Ninja receiver can then use `--view STREAM_ID`, or bypass discovery with
`--whep URL`. Use matching VDO.Ninja passwords on publisher and receiver.

Camera and screen advertisements are handled separately. Screen recordings use
an `_screen` suffix. A pending screen endpoint waits for its `started` marker or
screen-share start notification. Stopping the share closes that receiver.
Duplicate advertisements reuse the receiver, while changed
URLs, tokens, or publisher restart markers reconnect it. A relay failure retries
with bounded backoff and reports the error. It does not silently switch to P2P.
Use `--nowhep` to explicitly request that alternative when the publisher has a
P2P source. A shared external WHEP source may have no P2P media to offer.

On GStreamer older than 1.20, the receiver posts its offer while ICE gathers,
then sends the candidates after applying the SDP answer, using WHEP PATCH when
the relay advertises support. This reduces legacy connection startup failures
and excludes the unused ICE component for separate RTCP.
Relays without PATCH support, or which reject its HTTP preconditions, receive a
complete offer on retry. Newer GStreamer uses complete offers directly.
GStreamer 1.18 can stall when the relay requires a complete offer. On 1.18.4,
switching from a data-only connection to P2P media can also crash playback.
Use a relay with PATCH support or a newer GStreamer stack. See
[WHIP and WHEP troubleshooting](troubleshooting.md#whip-or-whep-stalls-on-gstreamer-118).

## WHIP publishing

`--whip URL` publishes directly to a WHIP endpoint using Python HTTP signaling
and GStreamer's ordinary `webrtcbin`. The default backend needs no Rust,
`whipsink`, or `gst-plugins-rs`. It reuses Raspberry Ninja's existing source,
encoder, bitrate, and audio settings. Ordinary WebRTC plugins (`webrtcbin`,
libnice, DTLS/SRTP, RTP) and the selected codec plugins are still required.

```bash
# Portable H.264/Opus test source
python3 publish.py --whip "https://relay.example/stream/whip" --test --x264

# Authenticated endpoint. Omit --test to use your configured capture devices
python3 publish.py --whip "https://relay.example/stream/whip" --whip-token TOKEN --test --x264

# Keep using the optional installed Rust plugin
python3 publish.py --whip "https://relay.example/stream/whip" --whip-backend whipsink --test
```

Use `--noaudio` or `--novideo` for a single track, `--bitrate` and
`--audiobitrate` for encoding rates, and the existing codec/source options such
as `--x264`, `--vp8`, `--video-pipeline`, and `--audio-pipeline`. The endpoint must
accept the chosen codecs. AV1 and other codecs can require additional plugins
on older GStreamer versions, independently of the WHIP signaling backend.
WHIP sends the selected source directly. It does not join a VDO.Ninja room or
advertise a WHEP URL under a stream ID. Use a separate receiver process to play
or record the server's WHEP endpoint.

The Python backend supports bearer authentication, POST-preserving redirects,
automatic retries for network/server failures (including HTTP `Retry-After`),
and DELETE cleanup on reconnect, Ctrl+C, and SIGTERM. Authentication and other
non-transient HTTP 4xx errors stop with a diagnostic. Endpoint URLs, response
bodies, and bearer tokens are omitted from its HTTP diagnostics. A stop during
POST waits for the bounded HTTP operation so a late session can be deleted.
`--whip-http-timeout SECONDS` sets the per-request timeout (default 15).
When the installed GStreamer exposes RTCP reception notifications, 30 seconds
without feedback triggers reconnection even if its connection state is stale.

`--whip-trickle auto` is the default. GStreamer older than 1.20 sends candidates
by PATCH after applying the answer, reducing legacy ICE/DTLS startup failures.
If the endpoint does not advertise PATCH support or rejects its preconditions,
the publisher retries with a complete offer. Newer GStreamer uses a complete
offer directly. `--whip-trickle on` tries PATCH on any version. `off` always uses
a complete offer. These options and `--whip-http-timeout` apply to the Python
backend. GStreamer 1.18 can repeatedly stall with some servers lacking PATCH
support. Use a PATCH-capable endpoint or a newer GStreamer stack for reliable
startup in that case. The publisher reports the limitation and retries. Timeout
messages include the installed GStreamer version, ICE/peer/signaling states,
and whether PATCH or a complete offer was used. See
[legacy WHIP/WHEP troubleshooting](troubleshooting.md#whip-or-whep-stalls-on-gstreamer-118).

PATCH negotiation preserves GStreamer's native media IDs, including on 1.26
and newer. If a relay requires numeric media indexes, the HTTP client retries
the rejected candidate fragment once with that format. A PATCH session lost
during a relay restart (HTTP 404/410) triggers reconnection. Invalid publishing
endpoints and authentication errors still stop with an actionable error.

For VDO.Ninja's direct browser WHIP receiver, first open
`https://vdo.ninja/?whip=YOUR_UNIQUE_ID`, then publish:

```bash
python3 publish.py --whip "https://whip.vdo.ninja/YOUR_UNIQUE_ID" --test --x264
```

The browser must be open before publishing. This direct receiver is separate
from an SFU's WHEP playback endpoint. The [VDO.Ninja WHIP page](https://vdo.ninja/whip)
provides browser publishing and playback options.

## STUN and TURN servers

Automatic TURN configuration uses `https://turnservers.vdo.ninja/`, matching
VDO.Ninja's current discovery endpoint. Results are cached in memory for one
hour, with up to two UDP servers and one TCP/TLS server. Discovery has a two-second
HTTP timeout. Failure uses the current public VDO.Ninja fallback and retries
discovery after a minute. Credentials are not written to disk or printed.

WHIP and the existing recording modes use automatic TURN by default. Other
modes can opt in with `--turn-server auto`. An explicit TURN URL bypasses
discovery. `--turn-server false` disables it. A WebRTC element supporting only
one TURN server uses the first result and reports that limitation.

```bash
# Discover current TURN servers and require relay candidates
python3 publish.py --whip "https://relay.example/stream/whip" --test --x264 --turn-server auto --ice-transport-policy relay

# Use your own TURN server (percent-encode special characters in credentials)
python3 publish.py --view STREAM_ID --turn-server "turns://USER:PASSWORD@turn.example:443"

# Local-network endpoint with no STUN or TURN
python3 publish.py --whip "http://relay.local:8889/stream/whip" --test --x264 --stun-server false --turn-server false
```

`--ice-transport-policy relay` fails if TURN is explicitly disabled. It never
silently permits direct candidates. `--stun-server URL` selects a STUN server,
and `--stun-server false` disables STUN without disabling TURN.

## RTMP output

Replace the URL with your service's complete ingest URL and stream key. Keep it private.

```bash
python3 publish.py --test --x264 --rtmp "rtmp://example.com/live/STREAM_KEY" --bitrate 2500
```

RTMP replaces the WebRTC destination for this process. Remove `--test` to use your camera and microphone. See [local recording with RTMP](operations-guide.md#record-while-publishing-to-rtmp) for H.264 passthrough and audio settings.

For MPEG-TS over UDP, see [SRT input, SRT output and SRTLA bonding](srt.md). Use `--srt-input` with `--rtmp` or `--whip` to forward an H.264 encoder feed.

[All guides](README.md) · [Troubleshooting](troubleshooting.md)
