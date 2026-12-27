import argparse
import ast
import random
import json
import tempfile
import unittest
from pathlib import Path

from config_loader import apply_config_overrides, load_config_file
from srt_transport import parse_srt_endpoint


def build_parser():
    parser = argparse.ArgumentParser()
    parser.add_argument("--streamid", default="cli-default")
    parser.add_argument("--bitrate", type=int, default=2500)
    parser.add_argument("--test", action="store_true")
    parser.add_argument("--hdmi", action="store_true")
    parser.add_argument("--camlink", action="store_true")
    parser.add_argument("--z1", action="store_true")
    parser.add_argument("--z1passthru", action="store_true")
    parser.add_argument("--apple", default=None)
    parser.add_argument("--v4l2", default=None)
    parser.add_argument("--libcamera", action="store_true")
    parser.add_argument("--rpicam", action="store_true")
    parser.add_argument("--nvidiacsi", action="store_true")
    parser.add_argument("--pipeline", default=None)
    parser.add_argument("--video-pipeline", dest="video_pipeline", default=None)
    parser.add_argument("--filesrc", default=None)
    parser.add_argument("--filesrc2", default=None)
    parser.add_argument("--pipein", default=None)
    parser.add_argument("--novideo", action="store_true")
    parser.add_argument("--noaudio", action="store_true")
    return parser


class TestConfigLoader(unittest.TestCase):
    def test_load_config_file_rejects_non_object_root(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "config.json"
            path.write_text(json.dumps(["not", "an", "object"]), encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "JSON object"):
                load_config_file(str(path))

    def test_load_config_file_reports_invalid_json(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "config.json"
            path.write_text("{broken", encoding="utf-8")

            with self.assertRaises(json.JSONDecodeError):
                load_config_file(str(path))

    def test_installer_config_maps_stream_id_and_test_source(self):
        parser = build_parser()
        args = parser.parse_args([])

        apply_config_overrides(
            args,
            parser,
            {
                "stream_id": "config-stream",
                "bitrate": 1800,
                "video_source": "test",
                "audio_enabled": True,
            },
        )

        self.assertEqual(args.streamid, "config-stream")
        self.assertEqual(args.bitrate, 1800)
        self.assertTrue(args.test)
        self.assertIsNone(args.v4l2)
        self.assertFalse(args.noaudio)

    def test_custom_video_source_uses_custom_pipeline(self):
        parser = build_parser()
        args = parser.parse_args([])

        apply_config_overrides(
            args,
            parser,
            {
                "video_source": "custom",
                "custom_video_pipeline": "videotestsrc pattern=ball",
            },
        )

        self.assertEqual(args.video_pipeline, "videotestsrc pattern=ball")

    def test_config_video_source_does_not_override_explicit_cli_source(self):
        parser = build_parser()
        args = parser.parse_args(["--hdmi"])

        apply_config_overrides(
            args,
            parser,
            {
                "video_source": "test",
            },
        )

        self.assertTrue(args.hdmi)
        self.assertFalse(args.test)

    def test_v4l2_source_uses_video_device_from_config(self):
        parser = build_parser()
        args = parser.parse_args([])

        apply_config_overrides(
            args,
            parser,
            {
                "video_source": "v4l2",
                "video_device": "/dev/video2",
            },
        )

        self.assertEqual(args.v4l2, "/dev/video2")

    def test_v4l2_source_defaults_to_video0_without_video_device(self):
        parser = build_parser()
        args = parser.parse_args([])

        apply_config_overrides(
            args,
            parser,
            {
                "video_source": "v4l2",
            },
        )

        self.assertEqual(args.v4l2, "/dev/video0")

    def test_audio_enabled_false_sets_noaudio_when_not_explicitly_set(self):
        parser = build_parser()
        args = parser.parse_args([])

        apply_config_overrides(
            args,
            parser,
            {
                "audio_enabled": False,
            },
        )

        self.assertTrue(args.noaudio)

    def test_config_does_not_override_explicit_cli_value_equal_to_default(self):
        parser = build_parser()
        cli_argv = ["--bitrate", "2500"]
        args = parser.parse_args(cli_argv)

        apply_config_overrides(
            args,
            parser,
            {"bitrate": 1800},
            cli_argv,
        )

        self.assertEqual(args.bitrate, 2500)


def merge_publish_config(config, cli):
    # Use the real CLI parser, without importing the media/runtime modules.
    path = Path(__file__).resolve().parents[1] / "publish.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    function = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "create_argument_parser"
    )
    namespace = {"argparse": argparse, "random": random}
    exec(compile(ast.Module(body=[function], type_ignores=[]), str(path), "exec"), namespace)
    parser = namespace["create_argument_parser"]()
    return apply_config_overrides(parser.parse_args(cli), parser, config, cli)


class TestSrtConfigSourceOverride(unittest.TestCase):
    def saved_input(self):
        return {
            "srt_input": "srt://127.0.0.1:9000",
            "srt_latency": 120,
            "srt_streamid": "synthetic-input",
            "srt_passphrase": "synthetic-only",
            "bitrate": 1500,
        }

    def test_replacing_saved_input_drops_its_options_regardless_of_json_order(self):
        config = self.saved_input()
        for saved in (config, dict(reversed(tuple(config.items())))):
            with self.subTest(keys=tuple(saved)):
                args = merge_publish_config(saved, ["--test", "--noaudio"])
                self.assertTrue(args.test)
                self.assertIsNone(args.srt_input)
                self.assertIsNone(args.srt_latency)
                self.assertIsNone(args.srt_streamid)
                self.assertIsNone(args.srt_passphrase)
                self.assertEqual(args.bitrate, 1500)
                self.assertIsNone(args.srt)
                self.assertIsNone(args.srtla)

    def test_explicit_orphan_latency_still_rejected(self):
        args = merge_publish_config(
            self.saved_input(), ["--test", "--noaudio", "--srt-latency", "240"]
        )
        self.assertEqual(args.srt_latency, 240)
        with self.assertRaisesRegex(ValueError, "Select one of"):
            parse_srt_endpoint(args)

    def test_saved_srt_options_without_saved_input_still_rejected(self):
        args = merge_publish_config({"srt_latency": 120}, ["--test"])
        self.assertEqual(args.srt_latency, 120)
        with self.assertRaisesRegex(ValueError, "Select one of"):
            parse_srt_endpoint(args)

    def test_saved_input_and_options_remain_when_source_not_replaced(self):
        args = merge_publish_config(self.saved_input(), [])
        endpoint = parse_srt_endpoint(args)
        self.assertEqual(endpoint.port, 9000)
        self.assertEqual(endpoint.latency, 120)
        self.assertEqual(endpoint.streamid, "synthetic-input")
        self.assertEqual(endpoint.passphrase, "synthetic-only")

    def test_audio_only_retains_saved_srt_source(self):
        args = merge_publish_config(self.saved_input(), ["--novideo"])
        self.assertTrue(args.novideo)
        self.assertFalse(args.noaudio)
        self.assertEqual(parse_srt_endpoint(args).latency, 120)

    def test_explicit_srt_output_retains_applicable_options(self):
        args = merge_publish_config(
            self.saved_input(), ["--test", "--noaudio", "--srt", "srt://127.0.0.1:9001"]
        )
        self.assertIsNone(args.srt_input)
        endpoint = parse_srt_endpoint(args)
        self.assertEqual(endpoint.port, 9001)
        self.assertEqual(endpoint.latency, 120)

    def test_explicit_srt_input_retains_options(self):
        args = merge_publish_config(
            self.saved_input(), ["--srt-input", "srt://127.0.0.1:9002", "--srt-latency", "240"]
        )
        endpoint = parse_srt_endpoint(args)
        self.assertEqual(endpoint.port, 9002)
        self.assertEqual(endpoint.latency, 240)

    def test_saved_srt_output_retains_options_when_video_source_changes(self):
        config = self.saved_input()
        config["srt"] = config.pop("srt_input")
        args = merge_publish_config(config, ["--test", "--noaudio"])
        self.assertEqual(parse_srt_endpoint(args).latency, 120)


if __name__ == "__main__":
    unittest.main()
