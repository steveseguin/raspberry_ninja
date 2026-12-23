import asyncio
import unittest
from io import StringIO
from types import MethodType, SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import publish
import webrtc_subprocess_glib


class SingleStreamRecordingTests(unittest.TestCase):
    def test_recording_filename_matches_selected_container(self):
        self.assertEqual(
            webrtc_subprocess_glib.filename_for_container("capture.webm", "mp4"),
            "capture.mp4",
        )
        self.assertEqual(
            webrtc_subprocess_glib.filename_for_container("capture.WEBM", "webm"),
            "capture.WEBM",
        )

    def test_requested_stream_id_is_preserved_for_subprocess_recording(self):
        args = SimpleNamespace(
            record="camera-stream",
            streamin=None,
            single_stream_recording=False,
            room_recording=True,
            auto_turn=False,
        )

        publish.configure_single_stream_recording(args)

        self.assertEqual(args.streamin, "camera-stream")
        self.assertTrue(args.single_stream_recording)
        self.assertFalse(args.room_recording)
        self.assertTrue(args.auto_turn)

    def test_subprocess_sigint_is_a_clean_shutdown(self):
        handler = MagicMock()
        handler.run.side_effect = KeyboardInterrupt

        with (
            patch("webrtc_subprocess_glib.sys.stdin", StringIO("{}\n")),
            patch("webrtc_subprocess_glib.sys.stderr", new_callable=StringIO) as stderr,
            patch("webrtc_subprocess_glib.GLibWebRTCHandler", return_value=handler),
        ):
            webrtc_subprocess_glib.main()

        handler.shutdown.assert_called_once_with()
        self.assertEqual(stderr.getvalue(), "")


class SingleStreamRecordingOfferTests(unittest.IsolatedAsyncioTestCase):
    async def test_existing_offer_starts_recorder_without_duplicate_play_request(self):
        client = SimpleNamespace(
            subprocess_managers={},
            uuid_to_stream_id={},
            stream_id_to_uuid={},
        )

        async def start_recorder(stream_id, uuid, request_play=True):
            self.assertFalse(request_play)
            client.subprocess_managers[stream_id] = object()

        client.create_subprocess_recorder = AsyncMock(side_effect=start_recorder)
        client.handle_subprocess_offer = AsyncMock()

        routed = await publish.WebRTCClient.route_single_stream_recording_offer(
            client,
            "camera-stream",
            "peer-uuid",
            "v=0\r\n",
            "session-id",
        )

        self.assertTrue(routed)
        self.assertEqual(client.uuid_to_stream_id, {"peer-uuid": "camera-stream"})
        self.assertEqual(client.stream_id_to_uuid, {"camera-stream": "peer-uuid"})
        client.create_subprocess_recorder.assert_awaited_once_with(
            "camera-stream",
            "peer-uuid",
            request_play=False,
        )
        client.handle_subprocess_offer.assert_awaited_once_with(
            "camera-stream",
            "v=0\r\n",
            "session-id",
        )


class RecorderRetirementTests(unittest.IsolatedAsyncioTestCase):
    def fixture(self, room=False):
        client = SimpleNamespace(
            room_streams_lock=asyncio.Lock(),
            subprocess_managers={},
            uuid_to_stream_id={},
            stream_id_to_uuid={},
            session_to_stream={},
            room_streams={},
            clients={},
            _close_peer_media=MagicMock(),
            single_stream_recording=not room,
            conn=object(),
            streamin="camera",
            hashcode="-hash",
            pipe=None,
            room_ndi=False,
            room_recording=room,
            room_monitor=False,
            stream_filter=None,
            room_join_notifications_enabled=False,
            sendMessageAsync=AsyncMock(),
        )
        # Exercise the production methods, including the actual room tracking cleanup.
        client._stop_recording_peer = MethodType(publish.WebRTCClient._stop_recording_peer, client)
        client.cleanup_room_stream = MethodType(publish.WebRTCClient.cleanup_room_stream, client)
        if hasattr(publish.WebRTCClient, "_cleanup_room_stream_locked"):
            client._cleanup_room_stream_locked = MethodType(publish.WebRTCClient._cleanup_room_stream_locked, client)
        return client

    def install(self, client, uuid, manager, session, room=False):
        client.subprocess_managers["camera-hash"] = manager
        client.uuid_to_stream_id[uuid] = "camera-hash"
        client.stream_id_to_uuid.update({"camera-hash": uuid, "camera": uuid})
        client.session_to_stream[session] = "camera-hash"
        client.clients[uuid] = {"session": session}
        if room:
            client.room_streams[uuid] = {"streamID": "camera-hash", "recording": True}

    async def exercise_reconnect(self, same_uuid, room, explicit=False):
        client = self.fixture(room)
        entered, release = asyncio.Event(), asyncio.Event()

        async def stop():
            entered.set()
            await release.wait()

        original = SimpleNamespace(stop=AsyncMock(side_effect=stop))
        replacement = SimpleNamespace(stop=AsyncMock(), send_message=AsyncMock())
        old_uuid = "old-peer"
        new_uuid = old_uuid if same_uuid else "replacement-peer"
        self.install(client, old_uuid, original, "old-session", room)
        # The same stream ID must not be reused until its previous ownership
        # has detached. Simulate the actual offer arriving while finalizing.
        if explicit:
            task = asyncio.create_task(publish.WebRTCClient._handle_recording_peer_departure(client, old_uuid))
        else:
            task = asyncio.create_task(client._stop_recording_peer(old_uuid, original))
        try:
            await asyncio.wait_for(entered.wait(), 2)
            routing_when_stopping = (dict(client.uuid_to_stream_id), dict(client.stream_id_to_uuid),
                                     dict(client.session_to_stream), dict(client.clients), dict(client.room_streams))

            async def start_recorder(stream_id, uuid, request_play=True):
                self.assertEqual(request_play, room)
                self.install(client, uuid, replacement, "new-session", room)

            client.create_subprocess_recorder = AsyncMock(side_effect=start_recorder)
            client.handle_subprocess_offer = MethodType(publish.WebRTCClient.handle_subprocess_offer, client)
            if room:
                await publish.WebRTCClient.handle_new_room_stream(client, "camera-hash", new_uuid)
                await client.handle_subprocess_offer("camera-hash", "v=0", "new-session")
            else:
                self.assertTrue(await publish.WebRTCClient.route_single_stream_recording_offer(
                    client, "camera-hash", new_uuid, "v=0", "new-session"))
        finally:
            release.set()
            await asyncio.wait_for(task, 2)
        self.assertEqual(routing_when_stopping, ({}, {}, {}, {}, {}))
        self.assertIs(client.subprocess_managers["camera-hash"], replacement)
        self.assertEqual(client.uuid_to_stream_id, {new_uuid: "camera-hash"})
        self.assertEqual(client.stream_id_to_uuid, {"camera-hash": new_uuid, "camera": new_uuid})
        self.assertEqual(client.session_to_stream, {"new-session": "camera-hash"})
        self.assertEqual(client.clients, {new_uuid: {"session": "new-session"}})
        if room:
            self.assertEqual(client.room_streams, {new_uuid: {"streamID": "camera-hash", "recording": True}})
        replacement.send_message.assert_awaited_once()
        original.stop.assert_awaited_once()
        replacement.stop.assert_not_awaited()
        client.sendMessageAsync.assert_not_awaited()

    async def test_replacement_same_uuid_survives_old_stop(self):
        await self.exercise_reconnect(True, False)

    async def test_replacement_different_uuid_survives_old_stop(self):
        await self.exercise_reconnect(False, False)

    async def test_room_replacement_same_uuid_survives_explicit_stop(self):
        await self.exercise_reconnect(True, True, explicit=True)

    async def test_room_replacement_different_uuid_survives_callback_stop(self):
        await self.exercise_reconnect(False, True)

    async def test_stale_callback_does_not_remove_replacement(self):
        client = self.fixture(True)
        original = SimpleNamespace(stop=AsyncMock())
        replacement = SimpleNamespace(stop=AsyncMock())
        self.install(client, "peer", replacement, "current-session", True)
        await publish.WebRTCClient._stop_recording_peer(client, "peer", original)
        self.assertIs(client.subprocess_managers["camera-hash"], replacement)
        self.assertEqual(client.session_to_stream, {"current-session": "camera-hash"})
        original.stop.assert_not_awaited()
        replacement.stop.assert_not_awaited()
        client._close_peer_media.assert_not_called()

    async def test_identity_is_checked_after_waiting_for_room_lock(self):
        client = self.fixture(True)
        original = SimpleNamespace(stop=AsyncMock())
        replacement = SimpleNamespace(stop=AsyncMock())
        self.install(client, "peer", original, "old-session", True)
        async with client.room_streams_lock:
            task = asyncio.create_task(publish.WebRTCClient._stop_recording_peer(client, "peer", original))
            await asyncio.sleep(0)
            self.install(client, "peer", replacement, "new-session", True)
        await asyncio.wait_for(task, 2)
        self.assertIs(client.subprocess_managers["camera-hash"], replacement)
        self.assertEqual(client.room_streams.get("peer", {}).get("streamID"), "camera-hash")
        original.stop.assert_not_awaited()
        replacement.stop.assert_not_awaited()

    async def test_normal_stop_releases_routes_and_subscribes_once(self):
        client = self.fixture()
        manager = SimpleNamespace(stop=AsyncMock())
        self.install(client, "peer", manager, "session")
        # Unrelated stream/session remain untouched.
        client.stream_id_to_uuid["other"] = "other-peer"
        client.session_to_stream["other-session"] = "other"
        await publish.WebRTCClient._stop_recording_peer(client, "peer", manager)
        await publish.WebRTCClient._stop_recording_peer(client, "peer", manager)
        self.assertEqual(client.subprocess_managers, {})
        self.assertEqual(client.uuid_to_stream_id, {})
        self.assertEqual(client.stream_id_to_uuid, {"other": "other-peer"})
        self.assertEqual(client.session_to_stream, {"other-session": "other"})
        self.assertEqual(client.clients, {})
        manager.stop.assert_awaited_once()
        client.sendMessageAsync.assert_awaited_once_with({"request": "play", "streamID": "camera-hash"})

    async def test_explicit_unmanaged_room_leave_still_removes_tracking(self):
        client = self.fixture(True)
        client.room_streams["peer"] = {"streamID": "camera-hash"}
        client.clients["peer"] = {}
        await publish.WebRTCClient._handle_recording_peer_departure(client, "peer")
        self.assertEqual(client.room_streams, {})
        self.assertEqual(client.clients, {})
        client._close_peer_media.assert_called_once_with("peer")

    async def test_explicit_room_leave_removes_tracking_and_client(self):
        client = self.fixture(True)
        manager = SimpleNamespace(stop=AsyncMock())
        self.install(client, "peer", manager, "session", True)
        await publish.WebRTCClient._handle_recording_peer_departure(client, "peer")
        self.assertEqual(client.room_streams, {})
        self.assertEqual(client.clients, {})
        self.assertEqual(client.subprocess_managers, {})
        self.assertEqual(client.session_to_stream, {})
        manager.stop.assert_awaited_once()
        client.sendMessageAsync.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
