import asyncio
import unittest
from types import MethodType, SimpleNamespace
from unittest.mock import AsyncMock, patch

import publish


class RoomRecorderStartupTests(unittest.IsolatedAsyncioTestCase):
    STREAM = "camera-stream"
    PEER = "peer"

    def fixture(self, room=True, ndi=False):
        notifications = []
        def queue_notification(coroutine, label):
            # No webhook, GPIO, network or background task is invoked.
            notifications.append(label)
            coroutine.close()

        client = SimpleNamespace(
            subprocess_managers={}, uuid_to_stream_id={}, stream_id_to_uuid={},
            room_streams={}, room_streams_lock=asyncio.Lock(), stream_filter=None,
            room_recording=room, room_ndi=ndi, room_monitor=not room and not ndi,
            room_join_notifications_enabled=True,
            _dispatch_room_join_notifications=AsyncMock(),
            _queue_background_task=queue_notification,
            turn_server="test-turn", record="local", room_name="room", no_stun=True,
            stun_server=None, ice_transport_policy="all", noaudio=False,
            password="", salt="", nowhep=True, novideo=False, buffer=200,
            use_hls=False, _relay_control={}, sendMessageAsync=AsyncMock(),
            _stop_recording_peer=AsyncMock(),
        )
        for name in ("create_subprocess_recorder", "handle_new_room_stream",
                     "send_subprocess_sdp", "send_subprocess_ice"):
            setattr(client, name, MethodType(getattr(publish.WebRTCClient, name), client))
        return client, notifications

    async def join(self, client, peer=None, source="videoaddedtoroom"):
        await client.handle_new_room_stream(self.STREAM, peer or self.PEER, source)

    def assert_recovered(self, client, notifications, start):
        self.assertEqual(start.await_count, 2, "next announcement must retry failed recorder")
        self.assertIn(self.STREAM, client.subprocess_managers)
        self.assertEqual(client.room_streams, {self.PEER: {
            "streamID": self.STREAM, "recording": False}})
        self.assertEqual(notifications, ["room join notify " + self.STREAM])
        client.sendMessageAsync.assert_awaited_once_with({
            "request": "play", "streamID": self.STREAM, "UUID": self.PEER})

    async def exercise_failed_start(self, room=True, ndi=False):
        client, notifications = self.fixture(room, ndi)
        with patch.object(publish.WebRTCSubprocessManager, "start", new_callable=AsyncMock,
                          side_effect=[False, True]) as start:
            await self.join(client)
            self.assertNotIn(self.STREAM, client.subprocess_managers)
            client.sendMessageAsync.assert_not_awaited()
            await self.join(client, source="someonejoined")
            await self.join(client, source="joinroom")
        self.assert_recovered(client, notifications, start)

    async def test_room_announcement_retries_false_start_without_second_notification(self):
        await self.exercise_failed_start()

    async def test_ndi_announcement_retries_false_start(self):
        await self.exercise_failed_start(room=False, ndi=True)

    async def test_exception_remains_visible_and_allows_retry(self):
        client, notifications = self.fixture()
        with patch.object(publish.WebRTCSubprocessManager, "start", new_callable=AsyncMock,
                          side_effect=[OSError("spawn failed"), True]) as start:
            with self.assertRaisesRegex(OSError, "spawn failed"):
                await self.join(client)
            await self.join(client)
        self.assert_recovered(client, notifications, start)

    async def test_cancelled_start_allows_retry_without_swallowing_cancellation(self):
        client, notifications = self.fixture()
        entered = asyncio.Event()

        async def blocked():
            entered.set()
            await asyncio.Event().wait()

        with patch.object(publish.WebRTCSubprocessManager, "start", new_callable=AsyncMock,
                          side_effect=blocked):
            task = asyncio.create_task(self.join(client))
            await asyncio.wait_for(entered.wait(), 2)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task

        with patch.object(publish.WebRTCSubprocessManager, "start", new_callable=AsyncMock,
                          return_value=True) as start:
            await self.join(client)
            start.assert_awaited_once()
        self.assertIn(self.STREAM, client.subprocess_managers)
        self.assertEqual(len(notifications), 1)
        self.assertNotIn("recorder_start_failed", client.room_streams[self.PEER])
        client.sendMessageAsync.assert_awaited_once()

    async def test_concurrent_duplicate_does_not_start_twice_but_retry_after_failure_works(self):
        client, notifications = self.fixture()
        entered, release = asyncio.Event(), asyncio.Event()

        async def blocked():
            entered.set()
            await release.wait()
            return False

        with patch.object(publish.WebRTCSubprocessManager, "start", new_callable=AsyncMock,
                          side_effect=blocked) as first:
            task = asyncio.create_task(self.join(client))
            try:
                await asyncio.wait_for(entered.wait(), 2)
                await self.join(client)
                first.assert_awaited_once()
            finally:
                release.set()
                await task

        with patch.object(publish.WebRTCSubprocessManager, "start", new_callable=AsyncMock,
                          return_value=True) as second:
            await self.join(client)
            second.assert_awaited_once()
        self.assertEqual(len(notifications), 1)
        self.assertIn(self.STREAM, client.subprocess_managers)
        client.sendMessageAsync.assert_awaited_once()

    async def test_late_failed_start_does_not_mark_replacement_reservation(self):
        client, _ = self.fixture()
        entered, release = asyncio.Event(), asyncio.Event()

        async def blocked():
            entered.set()
            await release.wait()
            return False

        replacement = {"streamID": self.STREAM, "recording": False}
        with patch.object(publish.WebRTCSubprocessManager, "start", new_callable=AsyncMock,
                          side_effect=blocked):
            task = asyncio.create_task(self.join(client))
            try:
                await asyncio.wait_for(entered.wait(), 2)
                async with client.room_streams_lock:
                    client.room_streams[self.PEER] = replacement
            finally:
                release.set()
                await task
        self.assertIs(client.room_streams[self.PEER], replacement)
        self.assertEqual(replacement, {"streamID": self.STREAM, "recording": False})

    async def test_different_peer_same_stream_remains_ignored(self):
        client, notifications = self.fixture()
        with patch.object(publish.WebRTCSubprocessManager, "start", new_callable=AsyncMock,
                          return_value=False) as start:
            await self.join(client)
            await self.join(client, peer="different-peer")
            start.assert_awaited_once()
        self.assertNotIn("different-peer", client.room_streams)
        self.assertEqual(len(notifications), 1)

    async def test_monitor_only_joins_still_deduplicate(self):
        client, notifications = self.fixture(room=False, ndi=False)
        with patch.object(publish.WebRTCSubprocessManager, "start", new_callable=AsyncMock) as start:
            await self.join(client)
            await self.join(client)
            start.assert_not_awaited()
        self.assertEqual(client.room_streams, {self.PEER: {"streamID": self.STREAM, "recording": False}})
        self.assertEqual(len(notifications), 1)


if __name__ == "__main__":
    unittest.main()
