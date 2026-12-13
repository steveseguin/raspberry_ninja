"""Offline controls for SRTLA recording finalization."""
import contextlib
import io
from enum import IntFlag
import signal
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

import srt_transport as srt


class Kind(IntFlag):
    EOS = 1
    ERROR = 2
    ELEMENT = 4


class Message(SimpleNamespace):
    def get_structure(self):
        return self.structure

    def parse_error(self):
        return SimpleNamespace(message="test write failure"), None


def forwarded(src, kind=Kind.EOS, name="GstBinForwarded"):
    return Message(type=Kind.ELEMENT, structure=SimpleNamespace(
        has_name=lambda expected: name == expected,
        get_value=lambda _: Message(type=kind, src=src),
    ))


class RecordingShutdownTests(unittest.TestCase):
    def setUp(self):
        self.recording = object()
        self.network = SimpleNamespace(props=SimpleNamespace(latency=80))
        self.mux = object()
        self.pipe = Mock()
        self.pipe.get_by_name.side_effect = {
            "srtout": self.network, "srt_recording_sink": self.recording, "mux": self.mux,
        }.get
        self.bus = self.pipe.get_bus.return_value
        self.gst = SimpleNamespace(
            Message=Message, MessageType=Kind, State=SimpleNamespace(PLAYING=4, NULL=1),
            StateChangeReturn=SimpleNamespace(FAILURE=0), Event=SimpleNamespace(new_eos=lambda: "eos"),
            MSECOND=1_000_000, SECOND=1_000_000_000, version_string=lambda: "test",
            parse_launch=lambda _: self.pipe,
        )
        self.helper = SimpleNamespace(poll=lambda: 42, returncode=42)
        self.pipe.set_state.return_value = 1
        self.output = SimpleNamespace(mode="caller", port=12345, ips=("127.0.0.1",))

    def run_output(self, *, save=True, helper=None):
        repo = SimpleNamespace(GLib=SimpleNamespace(Error=RuntimeError))
        output = io.StringIO()
        with patch.dict(sys.modules, {"gi": SimpleNamespace(repository=repo), "gi.repository": repo}), \
             patch.object(srt, "start_srtla", side_effect=helper or (lambda *_: self.helper)), \
             patch.object(srt.signal, "signal", return_value=signal.SIG_DFL) as install, \
             contextlib.redirect_stdout(output):
            result = srt.run_srt_output(self.gst, "fixture", self.output, save)
        self.assertEqual(install.call_args_list[-2:], [
            call(signal.SIGINT, signal.SIG_DFL), call(signal.SIGTERM, signal.SIG_DFL),
        ])
        self.assertEqual(self.pipe.set_state.call_args_list[-1], call(self.gst.State.NULL))
        return result, output.getvalue()

    def test_accepts_local_eos_after_unrelated_messages(self):
        self.bus.timed_pop_filtered.side_effect = [
            forwarded(self.network), forwarded(self.recording, Kind.ERROR),
            forwarded(self.recording, name="other"), Message(type=Kind.ERROR, src=self.network),
            forwarded(self.recording),
        ]
        status, log = self.run_output()
        self.assertEqual(status, 1)
        self.assertIn("srtla_send exited (42)", log)
        self.assertIn("Local recording finalized", log)
        self.pipe.set_property.assert_called_once_with("message-forward", True)
        self.pipe.call_async.assert_called_once()
        self.pipe.call_async.call_args.args[0](self.pipe)
        self.pipe.send_event.assert_called_once_with("eos")

    def test_pipeline_eos_also_acknowledges_local_completion(self):
        self.bus.timed_pop_filtered.return_value = Message(type=Kind.EOS, src=self.pipe)
        self.assertIn("Local recording finalized", self.run_output()[1])

    def test_recording_error_is_not_success(self):
        self.bus.timed_pop_filtered.return_value = Message(type=Kind.ERROR, src=self.mux)
        status, log = self.run_output()
        self.assertEqual(status, 1)
        self.assertIn("test write failure", log)
        self.assertNotIn("Local recording finalized", log)

    def test_deadline_does_not_treat_network_eos_as_success(self):
        self.bus.timed_pop_filtered.return_value = forwarded(self.network)
        with patch.object(srt.time, "monotonic", side_effect=[0.0, 2.95, 3.01]):
            status, log = self.run_output()
        self.assertEqual(status, 1)
        self.assertIn("Timed out finishing", log)
        self.assertNotIn("Local recording finalized", log)
        self.assertLessEqual(self.bus.timed_pop_filtered.call_args.args[0], 51 * self.gst.MSECOND)

    def test_an_existing_signal_drain_is_not_restarted(self):
        self.bus.timed_pop_filtered.return_value = forwarded(self.recording)
        self.assertTrue(srt._finish_srtla_recording(
            self.gst, self.pipe, self.bus, self.recording, srt.time.monotonic() + 1,
        ))
        self.pipe.call_async.assert_not_called()

    def test_missing_recording_sink_leaves_original_helper_failure(self):
        self.pipe.get_by_name.side_effect = {"srtout": self.network}.get
        status, log = self.run_output()
        self.assertEqual(status, 1)
        self.assertIn("srtla_send exited (42)", log)
        self.pipe.call_async.assert_not_called()

    def test_no_save_skips_drain(self):
        self.assertEqual(self.run_output(save=False)[0], 1)
        self.pipe.call_async.assert_not_called()
        self.bus.timed_pop_filtered.assert_not_called()

    def test_startup_failure_skips_drain(self):
        self.pipe.set_state.return_value = self.gst.StateChangeReturn.FAILURE
        self.assertEqual(self.run_output()[0], 1)
        self.pipe.call_async.assert_not_called()

    def test_helper_spawn_failure_skips_drain(self):
        def fail(*_):
            raise OSError("helper missing")
        status, log = self.run_output(helper=fail)
        self.assertEqual(status, 1)
        self.assertIn("helper missing", log)
        self.pipe.call_async.assert_not_called()

    def test_normal_pipeline_eos_keeps_success_status(self):
        self.helper = SimpleNamespace(poll=lambda: None, terminate=Mock(), wait=Mock())
        self.bus.timed_pop_filtered.return_value = Message(type=Kind.EOS, src=self.pipe)
        self.assertEqual(self.run_output()[0], 0)
        self.pipe.call_async.assert_not_called()
        self.helper.terminate.assert_called_once()
        self.helper.wait.assert_called_once_with(timeout=3)


if __name__ == "__main__":
    unittest.main()
