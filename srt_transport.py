"""SRT input and SRT/SRTLA publishing. No network or GStreamer work during option parsing."""

from dataclasses import dataclass, field
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import subprocess
import time
from typing import Optional
from urllib.parse import unquote, urlsplit


@dataclass(frozen=True)
class SrtEndpoint:
    host: str
    port: int
    mode: str
    latency: Optional[int]
    streamid: Optional[str] = field(repr=False)
    passphrase: Optional[str] = field(repr=False)
    pbkeylen: Optional[int]
    ips: Optional[Path]
    local_port: Optional[int]


def parse_srt_endpoint(args):
    """Validate a single SRT endpoint. Latency uses GStreamer milliseconds."""
    bonded = args.srtla is not None
    receiving = args.srt_input is not None
    if sum((receiving, bonded, args.srt is not None)) != 1:
        raise ValueError("Select one of --srt, --srtla or --srt-input")
    if receiving:
        if args.rtmp and args.whip:
            raise ValueError("Select --whip or --rtmp for SRT input")
        if any((args.pipein, args.test, args.filesrc, args.filesrc2, args.v4l2, args.hdmi,
                args.camlink, args.z1, args.z1passthru, args.rpicam, args.libcamera, args.apple,
                args.nvidiacsi, args.video_pipeline, args.alsa, args.pulse, args.audio_pipeline)):
            raise ValueError("Use --srt-input without other capture sources")
        if args.h265 or args.hevc or args.x265:
            raise ValueError("--srt-input requires H.264 video in MPEG-TS")
    elif args.rtmp or args.whip:
        raise ValueError("SRT output cannot be combined with --rtmp or --whip")
    if any((args.whep, args.view, args.record, args.record_room,
            args.room_ndi, args.room_monitor, args.ndiout, args.fdsink, args.socketout,
            args.framebuffer, args.v4l2sink, args.midi, args.join_webhook, args.join_postapi,
            args.join_notify_topic, args.join_gpio_pin is not None, args.pipeline is not None)):
        raise ValueError("SRT cannot be combined with receiver modes or --pipeline")
    if args.novideo and args.noaudio:
        raise ValueError("SRT requires audio or video")
    if args.zerolatency or (not receiving and (args.force_red or args.vorbis)):
        raise ValueError("SRT uses MPEG-TS. Remove --force-red, --zerolatency and --vorbis")
    if not args.novideo:
        if any((args.av1, args.aom, args.rav1e, args.qsv, args.vp8, args.vp9)):
            raise ValueError("Use H.264 for SRT input or H.264/H.265 for SRT output")
        if args.pipein and args.pipein not in ("auto", "raw", "h264", "mpegts"):
            raise ValueError("Use --pipein auto, raw, h264 or mpegts with SRT")
        if (args.h265 or args.hevc or args.x265) and (
                args.filesrc2 or args.rpicam or args.z1passthru or args.pipein in ("h264", "mpegts")):
            raise ValueError("This source provides H.264. Remove --h265, --hevc or --x265")
    if args.pipein and not args.audio_pipeline and not args.noaudio and (
            args.novideo or args.pipein in ("raw", "h264")):
        raise ValueError("Use --noaudio or --audio-pipeline with a video-only pipe")

    return parse_endpoint_url(args, bonded, receiving)


def parse_endpoint_url(args, bonded, receiving):
    scheme = "srtla" if bonded else "srt"
    url = args.srt_input if receiving else (args.srtla if bonded else args.srt)
    try:
        parts = urlsplit(url, allow_fragments=False)
        host, port = parts.hostname or "", parts.port
    except ValueError:
        raise ValueError(f"Expected {scheme}://HOST:PORT") from None
    if (parts.scheme != scheme or not port or parts.path not in ("", "/")
            or parts.username is not None or re.search(r"[\s\\#%]", host)
            or any(ord(c) < 32 for c in url)):
        raise ValueError(f"Expected {scheme}://HOST:PORT with a port from 1 to 65535")

    # SRT stream IDs can start with '#!::' and contain literal '+' and '='.
    options = {}
    for item in parts.query.split("&") if parts.query else ():
        key, sep, value = item.partition("=")
        if not sep or key not in ("mode", "streamid", "latency", "passphrase", "pbkeylen"):
            raise ValueError("Allowed SRT URL options are mode, streamid, latency, passphrase and pbkeylen")
        if key in options:
            raise ValueError(f"Repeated SRT URL option {key}")
        if re.search(r"%(?![a-fA-F0-9]{2})", value):
            raise ValueError(f"Invalid percent encoding in SRT {key}")
        try:
            options[key] = unquote(value, errors="strict")
        except UnicodeError:
            raise ValueError(f"Invalid text in SRT {key}") from None
    mode = options.get("mode", "caller" if host else "listener")
    if mode not in ("caller", "listener") or (mode == "caller" and not host):
        raise ValueError("Use mode=caller with a host or mode=listener with a local bind address")
    streamid = args.srt_streamid if args.srt_streamid is not None else options.get("streamid")
    passphrase = args.srt_passphrase if args.srt_passphrase is not None else options.get("passphrase")
    if streamid is not None:
        if mode != "caller":
            raise ValueError("Set the SRT stream ID on the caller")
        if not 1 <= len(streamid.encode()) <= 512 or "\0" in streamid:
            raise ValueError("SRT stream ID must be 1 to 512 bytes without NUL characters")
    if passphrase is not None and (not 10 <= len(passphrase.encode()) <= 79 or "\0" in passphrase):
        raise ValueError("SRT passphrase must be 10 to 79 bytes without NUL characters")
    keylen = options.get("pbkeylen")
    if keylen is not None and (not passphrase or keylen not in ("16", "24", "32")):
        raise ValueError("SRT pbkeylen requires a passphrase and must be 16, 24 or 32")
    latency = args.srt_latency
    if latency is None and "latency" in options:
        value = options["latency"]
        if not re.fullmatch(r"[0-9]{1,10}", value):
            raise ValueError("SRT latency must be an integer in milliseconds")
        latency = int(value)
    if latency is not None and not 0 <= latency <= 2147483647:
        raise ValueError("SRT latency must be between 0 and 2147483647 milliseconds")

    ips = None
    if bonded:
        if mode != "caller" or ":" in host:
            raise ValueError("SRTLA needs an IPv4 relay or hostname in caller mode")
        if args.srtla_local_port is not None and not 1 <= args.srtla_local_port <= 65535:
            raise ValueError("--srtla-local-port must be between 1 and 65535")
        if not args.srtla_ips or not Path(args.srtla_ips).expanduser().is_file():
            raise ValueError("--srtla requires --srtla-ips FILE with one local IPv4 address per line")
        ips = Path(args.srtla_ips).expanduser()
    elif args.srtla_ips is not None or args.srtla_local_port is not None:
        raise ValueError("--srtla-ips and --srtla-local-port require --srtla")
    return SrtEndpoint(host, port, mode, latency, streamid, passphrase,
                     int(keylen) if keylen else None, ips, args.srtla_local_port)


def configure_srt(element, endpoint, local_port=None):
    """Keep user data out of Gst.parse_launch, pipeline dumps and helper arguments."""
    host, port = endpoint.host, endpoint.port
    if local_port is not None:
        host, port = "127.0.0.1", local_port
    elif ":" in host:
        host = f"[{host}]"
    element.set_property("uri", f"srt://{host}:{port}?mode={endpoint.mode}")
    for name in ("latency", "streamid", "passphrase", "pbkeylen"):
        value = getattr(endpoint, name)
        if value is not None:
            if not element.find_property(name):
                raise ValueError(f"This GStreamer SRT element lacks {name} support")
            element.set_property(name, value)


def start_srtla(output, sink):
    executable = shutil.which("srtla_send")
    if not executable:
        raise ValueError("Install BELABOX srtla_send on PATH. See docs/srt.md")
    # Check a requested port before trying to send, or let the OS pick a free one.
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("", output.local_port or 0))
        port = sock.getsockname()[1]
    configure_srt(sink, output, port)
    print(f"SRTLA helper listening on all IPv4 interfaces on UDP port {port}", flush=True)
    return subprocess.Popen([executable, str(port), output.host, str(output.port), str(output.ips)],
                            stdin=subprocess.DEVNULL)


def prepare_listener_library():
    # On Linux a PyGObject process can export libunwind's exception handler
    # before libsrt loads. Mixing it with libgcc aborts in srt_epoll_add_ssock
    # on the first caller (GStreamer 1.24.2). Bind libsrt's own dependencies
    # locally only in that environment. Leave the process load flags alone.
    if not hasattr(os, "RTLD_DEEPBIND"):
        return
    import ctypes
    from ctypes.util import find_library

    process = ctypes.CDLL(None)
    if not hasattr(process, "__libunwind_Unwind_Resume") or not hasattr(process, "_Unwind_Resume"):
        return
    if (ctypes.cast(process._Unwind_Resume, ctypes.c_void_p).value !=
            ctypes.cast(process.__libunwind_Unwind_Resume, ctypes.c_void_p).value):
        return
    for name in ("srt-gnutls", "srt", "srt-openssl"):
        library = find_library(name)
        if library:
            ctypes.CDLL(library, mode=os.RTLD_DEEPBIND | os.RTLD_LOCAL)
            break


def prepare_live_listener(Gst, pipe, sink):
    """Keep recording without a caller. Ask the encoder for an IDR on join."""
    if not sink.find_property("wait-for-connection"):
        print("This srtsink requires a connected caller to keep recording")
        return
    sink.set_property("wait-for-connection", False)
    encoder = pipe.get_by_name("encoder") or pipe.get_by_name("encoder1") or pipe.get_by_name("encoder2")
    if not encoder:
        return  # Encoded camera passthrough has no encoder to control.
    try:
        import gi
        gi.require_version("GstVideo", "1.0")
        from gi.repository import GstVideo, GObject
    except (ImportError, ValueError):
        return
    if not GObject.signal_lookup("caller-added", sink.__gtype__):
        return

    def request_keyframe(element):
        event = GstVideo.video_event_new_upstream_force_key_unit(Gst.CLOCK_TIME_NONE, True, 0)
        element.send_event(event)

    def on_caller_added(sink, _id, address):
        encoder.call_async(request_keyframe)

    sink.connect("caller-added", on_caller_added)


def _finish_srtla_recording(Gst, pipe, bus, recording, deadline):
    """Wait for the local file sink, not for a failed network sink to drain."""
    pipe.set_property("message-forward", True)
    if deadline is None:
        deadline = time.monotonic() + 3
        pipe.call_async(lambda pipeline: pipeline.send_event(Gst.Event.new_eos()))
    mux = pipe.get_by_name("mux")
    mask = Gst.MessageType.ERROR | Gst.MessageType.EOS | Gst.MessageType.ELEMENT
    while (remaining := deadline - time.monotonic()) > 0:
        msg = bus.timed_pop_filtered(min(200 * Gst.MSECOND, int(remaining * Gst.SECOND)), mask)
        if not msg:
            continue
        if msg.type == Gst.MessageType.EOS and msg.src == pipe:
            return True
        if msg.type == Gst.MessageType.ERROR and (msg.src == recording or (mux is not None and msg.src == mux)):
            error, _ = msg.parse_error()
            print(f"Cannot finish the local recording: {error.message}")
            return False
        if msg.type == Gst.MessageType.ELEMENT:
            info = msg.get_structure()
            if info and info.has_name("GstBinForwarded"):
                child = info.get_value("message")
                if isinstance(child, Gst.Message) and child.type == Gst.MessageType.EOS and child.src == recording:
                    return True
    print("Timed out finishing the local recording after SRTLA failure")
    return False


def run_srt_output(Gst, description, output, save, *, live_capture=False):
    """Run the independent MPEG-TS output until EOS, stop or a transport failure."""
    from gi.repository import GLib

    try:
        pipe = Gst.parse_launch(description)
    except (GLib.Error, OSError) as exc:
        print(f"Cannot build the SRT pipeline ({Gst.version_string()}): {exc}")
        return 1
    sink = pipe.get_by_name("srtout")
    bus = pipe.get_bus()
    recording = pipe.get_by_name("srt_recording_sink") if output.ips and save else None
    helper = None
    stopping = 0

    def stop(signum, frame):
        nonlocal stopping
        stopping = signum

    previous = {sig: signal.signal(sig, stop) for sig in (signal.SIGINT, signal.SIGTERM)}
    try:
        if output.ips:
            helper = start_srtla(output, sink)
        else:
            configure_srt(sink, output)
        # Keep a live local recording running between callers. File and pipe
        # sources still wait for a receiver so their opening frames are kept.
        if save and live_capture and output.mode == "listener":
            prepare_live_listener(Gst, pipe, sink)
        print(f"SRT {output.mode} on UDP port {output.port}, latency {sink.props.latency} ms", flush=True)
        result = pipe.set_state(Gst.State.PLAYING)
        deadline = None
        while True:
            if stopping and deadline is None:
                if not save:
                    return 128 + stopping
                # A listener can be waiting for its first caller. Bound EOS draining.
                deadline = time.monotonic() + 3
                pipe.call_async(lambda pipeline: pipeline.send_event(Gst.Event.new_eos()))
            if deadline is not None and time.monotonic() >= deadline:
                print("Timed out finishing the local recording")
                return 128 + stopping
            if helper and helper.poll() is not None:
                print(f"srtla_send exited ({helper.returncode}). Check the relay and local IPv4 addresses")
                if recording is not None and result != Gst.StateChangeReturn.FAILURE:
                    if _finish_srtla_recording(Gst, pipe, bus, recording, deadline):
                        print("Local recording finalized after SRTLA failure")
                return 1
            msg = bus.timed_pop_filtered(200 * Gst.MSECOND, Gst.MessageType.ERROR | Gst.MessageType.EOS)
            if msg and msg.type == Gst.MessageType.ERROR:
                error, _ = msg.parse_error()
                print(f"SRT pipeline error from {msg.src.get_name()} ({Gst.version_string()}): {error.message}")
                return 1
            if result == Gst.StateChangeReturn.FAILURE:
                print("SRT startup failed. Check the source, UDP port and receiver settings")
                return 1
            if msg:
                return 128 + stopping if stopping else 0
    except (OSError, ValueError, TypeError) as exc:
        print(f"Cannot start SRT output: {exc}")
        return 1
    finally:
        pipe.set_state(Gst.State.NULL)
        if helper and helper.poll() is None:
            helper.terminate()
            try:
                helper.wait(timeout=3)
            except subprocess.TimeoutExpired:
                helper.kill()
                helper.wait()
        for sig, handler in previous.items():
            signal.signal(sig, handler)
