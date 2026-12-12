"""Offline tests for SRT endpoint parsing and element configuration."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from srt_transport import configure_srt, parse_endpoint_url


def endpoint(url, *, bonded=False, receiving=False, **overrides):
    args = SimpleNamespace(
        srt=None, srtla=None, srt_input=None, srt_streamid=None,
        srt_passphrase=None, srt_latency=None, srtla_ips=None, srtla_local_port=None,
    )
    setattr(args, "srtla" if bonded else "srt_input" if receiving else "srt", url)
    for name, value in overrides.items():
        setattr(args, name, value)
    return parse_endpoint_url(args, bonded, receiving)


class FakeElement:
    def __init__(self, supported):
        self.supported = supported
        self.properties = {}

    def find_property(self, name):
        return name in self.supported

    def set_property(self, name, value):
        self.properties[name] = value


class SrtTransportTests(unittest.TestCase):
    def test_caller_and_listener_defaults(self):
        caller = endpoint("srt://example.test:9000")
        self.assertEqual((caller.host, caller.port, caller.mode), ("example.test", 9000, "caller"))
        listener = endpoint("srt://:9001", receiving=True)
        self.assertEqual((listener.host, listener.port, listener.mode), ("", 9001, "listener"))

    def test_streamid_punctuation_and_key_length(self):
        out = endpoint(
            "srt://example.test:9000?streamid=#!::r=a+b%26c,m=publish"
            "&passphrase=offline-example&pbkeylen=24&latency=250"
        )
        self.assertEqual(out.streamid, "#!::r=a+b&c,m=publish")
        self.assertEqual((out.pbkeylen, out.latency), (24, 250))

    def test_flags_override_url_options(self):
        out = endpoint(
            "srt://example.test:9000?streamid=url&passphrase=url-example&latency=50",
            srt_streamid="flag", srt_passphrase="flag-example", srt_latency=0,
        )
        self.assertEqual((out.streamid, out.passphrase, out.latency), ("flag", "flag-example", 0))

    def test_reject_invalid_option_combinations(self):
        for query in (
            "mode=listener&streamid=caller-only",
            "latency=25&latency=50",
            "latency=-1",
            "streamid=bad%2",
            "pbkeylen=16",
        ):
            with self.subTest(query=query), self.assertRaises(ValueError):
                endpoint(f"srt://example.test:9000?{query}")

    def test_configure_ipv6_and_separate_properties(self):
        out = endpoint(
            "srt://[::1]:9000?streamid=opaque-id&passphrase=offline-example&pbkeylen=32&latency=250"
        )
        element = FakeElement({"latency", "streamid", "passphrase", "pbkeylen"})
        configure_srt(element, out)
        self.assertEqual(element.properties, {
            "uri": "srt://[::1]:9000?mode=caller", "latency": 250,
            "streamid": "opaque-id", "passphrase": "offline-example", "pbkeylen": 32,
        })
        self.assertNotIn("opaque-id", repr(out))
        self.assertNotIn("offline-example", repr(out))

    def test_missing_gstreamer_property_is_explicit(self):
        out = endpoint("srt://example.test:9000?latency=250")
        with self.assertRaisesRegex(ValueError, "lacks latency support"):
            configure_srt(FakeElement(set()), out)

    def test_bonded_endpoint_uses_loopback_sink(self):
        with TemporaryDirectory() as temp:
            addresses = Path(temp) / "source addresses.txt"
            addresses.write_text("192.0.2.1\n198.51.100.1\n", encoding="utf-8")
            out = endpoint(
                "srtla://relay.example.test:5000?streamid=opaque-id", bonded=True,
                srtla_ips=str(addresses), srtla_local_port=9002,
            )
            self.assertEqual((out.ips, out.local_port), (addresses, 9002))
            element = FakeElement({"streamid"})
            configure_srt(element, out, out.local_port)
            self.assertEqual(element.properties["uri"], "srt://127.0.0.1:9002?mode=caller")
            self.assertEqual(element.properties["streamid"], "opaque-id")

    def test_bonded_endpoint_requires_address_file(self):
        with self.assertRaisesRegex(ValueError, "--srtla requires --srtla-ips"):
            endpoint("srtla://relay.example.test:5000", bonded=True)


if __name__ == "__main__":
    unittest.main()
