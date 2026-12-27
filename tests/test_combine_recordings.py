import tempfile
import unittest
from pathlib import Path

from tools import combine_recordings


class CombineRecordingDiscoveryTests(unittest.TestCase):
    def touch(self, directory, name):
        path = Path(directory, name)
        path.touch()
        return path

    def test_discovers_current_single_stream_ts_and_webm_pair(self):
        with tempfile.TemporaryDirectory() as directory:
            video = self.touch(directory, "camera_main_1700000000.ts")
            audio = self.touch(directory, "camera_main_1700000001_audio.webm")

            pairs = combine_recordings.discover_recording_pairs(directory)

            self.assertEqual(pairs, [(video, audio)])

    def test_discovers_room_webm_pair_with_uuid_suffix(self):
        with tempfile.TemporaryDirectory() as directory:
            video = self.touch(
                directory, "studio_room_camera_one_1700000000_ab12cd34.webm"
            )
            audio = self.touch(
                directory,
                "studio_room_camera_one_1700000002_ab12cd34_audio.webm",
            )

            pairs = combine_recordings.discover_recording_pairs(directory)

            self.assertEqual(pairs, [(video, audio)])

    def test_discovers_current_files_created_three_seconds_apart(self):
        with tempfile.TemporaryDirectory() as directory:
            video = self.touch(
                directory,
                "rn-record-8021_rn-record-8021_1785729011.webm",
            )
            audio = self.touch(
                directory,
                "rn-record-8021_rn-record-8021_1785729014_audio.webm",
            )

            pairs = combine_recordings.discover_recording_pairs(directory)

            self.assertEqual(pairs, [(video, audio)])

    def test_numeric_uuid_suffix_is_not_mistaken_for_timestamp(self):
        with tempfile.TemporaryDirectory() as directory:
            video = self.touch(directory, 'room_camera_1700000000_12345678.webm')
            audio = self.touch(directory, 'room_camera_1700000002_12345678_audio.webm')
            self.assertEqual(combine_recordings.discover_recording_pairs(directory), [(video, audio)])

    def test_supports_legacy_wav_audio_without_pairing_unrelated_stream(self):
        with tempfile.TemporaryDirectory() as directory:
            video = self.touch(directory, "room_camera_1700000000.webm")
            audio = self.touch(directory, "room_camera_1700000000_audio.wav")
            self.touch(directory, "room_other_1700000000_audio.wav")

            pairs = combine_recordings.discover_recording_pairs(directory)

            self.assertEqual(pairs, [(video, audio)])

    def test_reserves_exact_match_before_older_incomplete_recording(self):
        with tempfile.TemporaryDirectory() as directory:
            self.touch(directory, "camera_1700000000.webm")
            current = self.touch(directory, "camera_1700000004.webm")
            audio = self.touch(directory, "camera_1700000004_audio.webm")

            self.assertEqual(combine_recordings.discover_recording_pairs(directory), [(current, audio)])

    def test_exact_match_does_not_change_remaining_fuzzy_pair(self):
        with tempfile.TemporaryDirectory() as directory:
            early = self.touch(directory, "camera_1700000000.webm")
            current = self.touch(directory, "camera_1700000004.webm")
            early_audio = self.touch(directory, "camera_1699999996_audio.webm")
            current_audio = self.touch(directory, "camera_1700000004_audio.webm")

            self.assertEqual(combine_recordings.discover_recording_pairs(directory),
                             [(early, early_audio), (current, current_audio)])

    def test_exact_priority_preserves_room_suffix_identity_and_tolerance(self):
        with tempfile.TemporaryDirectory() as directory:
            self.touch(directory, "room_camera_1700000000_ab12cd34.webm")
            current = self.touch(directory, "room_camera_1700000004_ab12cd34.webm")
            audio = self.touch(directory, "room_camera_1700000004_ab12cd34_audio.webm")
            self.touch(directory, "room_camera_1700000004_ab12cd35_audio.webm")

            self.assertEqual(combine_recordings.discover_recording_pairs(directory, tolerance_seconds=5),
                             [(current, audio)])
            self.assertEqual(combine_recordings.discover_recording_pairs(directory, tolerance_seconds=0),
                             [(current, audio)])

    def test_exact_ties_keep_path_order_and_never_reuse_audio(self):
        with tempfile.TemporaryDirectory() as directory:
            second = self.touch(directory, "camera_1700000000.webm")
            first = self.touch(directory, "camera_1700000000.mkv")
            second_audio = self.touch(directory, "camera_1700000000_audio.webm")
            first_audio = self.touch(directory, "camera_1700000000_audio.wav")

            self.assertEqual(combine_recordings.discover_recording_pairs(directory),
                             [(first, first_audio), (second, second_audio)])
            self.assertEqual(combine_recordings.discover_recording_pairs(directory, tolerance_seconds=-1), [])

    def test_ignores_files_outside_timestamp_tolerance(self):
        with tempfile.TemporaryDirectory() as directory:
            self.touch(directory, "camera_1700000000.ts")
            self.touch(directory, "camera_1700000006_audio.webm")

            self.assertEqual(
                combine_recordings.discover_recording_pairs(directory), []
            )


if __name__ == "__main__":
    unittest.main()
