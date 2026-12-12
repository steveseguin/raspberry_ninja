#!/usr/bin/env python3
"""Check a Raspberry Ninja HLS playlist and its local MPEG-TS segments."""
import argparse
from pathlib import Path
import subprocess
import sys
import time
from urllib.parse import unquote, urlsplit

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hls_files import resolve_hls_file


def check_playlist(playlist):
    path = resolve_hls_file(playlist.parent, playlist.name)
    stat = path.stat()
    print(f"Playlist: {path} ({stat.st_size:,} bytes, modified {time.ctime(stat.st_mtime)})")
    lines = [line.strip() for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    if not lines or lines[0] != "#EXTM3U":
        raise ValueError("Missing #EXTM3U playlist header")
    segments = [line for line in lines if not line.startswith("#")]
    if not segments or not any(line.startswith("#EXTINF:") for line in lines):
        raise ValueError("No media segments listed. Wait for the first segment or select a media playlist")

    finished = "#EXT-X-ENDLIST" in lines
    print("Status:", "finalized" if finished else "open or interrupted (no ENDLIST)")
    print(f"Segments: {len(segments)}")
    failures = 0
    first = None
    for number, uri in enumerate(segments, 1):
        location = urlsplit(uri)
        if location.scheme or location.netloc or not location.path.lower().endswith(".ts"):
            raise ValueError(f"Segment {number} is not a local .ts file")
        name = unquote(location.path)
        try:
            segment = resolve_hls_file(path.parent, name)
            size = segment.stat().st_size
            if not size:
                raise ValueError("empty file")
            if number == 1:
                first = segment
            if number <= 5:
                print(f"  {name}: {size:,} bytes")
        except (ValueError, OSError, RuntimeError) as exc:
            print(f"  Segment {number} ({name}): {exc}", file=sys.stderr)
            failures += 1
    if failures:
        raise ValueError(f"{failures} missing, empty or unreadable segments. Keep the playlist and segments together")

    # An open playlist can wait for more segments indefinitely.
    target = path if finished else first
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-protocol_whitelist", "file", "-show_format", str(target)],
            capture_output=True, text=True, timeout=15,
        )
    except FileNotFoundError:
        print("File checks passed. Install FFmpeg to check the media with ffprobe")
        return
    except subprocess.TimeoutExpired:
        raise ValueError(f"ffprobe timed out reading {target.name}") from None
    if result.returncode:
        raise ValueError(f"ffprobe could not read {target.name}: {result.stderr.strip()}")
    print(f"ffprobe can read {target.name}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("playlist", type=Path, nargs="?", help="default: newest .m3u8 in the current directory")
    args = parser.parse_args(argv)
    try:
        path = args.playlist
        if path is None:
            path = max((p for p in Path.cwd().glob("*.m3u8") if p.is_file()),
                       key=lambda p: p.stat().st_mtime_ns, default=None)
            if path is None:
                raise ValueError("No .m3u8 file here. Pass the path to a recording playlist")
        if path.suffix.lower() != ".m3u8":
            raise ValueError("Choose an .m3u8 playlist")
        check_playlist(path.expanduser())
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"HLS check failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
