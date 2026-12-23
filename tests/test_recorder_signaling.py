import asyncio
import unittest
from types import MethodType, SimpleNamespace
from unittest.mock import AsyncMock, patch

import publish


class RecorderSignalingTests(unittest.IsolatedAsyncioTestCase):
    STREAM = "camera-stream"

    def fixture(self):
        client = SimpleNamespace(
            subprocess_managers={}, uuid_to_stream_id={}, stream_id_to_uuid={},
            turn_server="test-turn", record="local", no_stun=True, stun_server=None,
            ice_transport_policy="all", noaudio=False, room_ndi=False,
            password="", salt="", nowhep=True, novideo=False, buffer=200,
            use_hls=False, _relay_control={},
            sendMessageAsync=AsyncMock(), _stop_recording_peer=AsyncMock(),
        )
        for name in ("create_subprocess_recorder", "route_single_stream_recording_offer",
                     "handle_subprocess_offer", "send_subprocess_sdp", "send_subprocess_ice",
                     "_recorder_signal_is_current"):
            if hasattr(publish.WebRTCClient, name):
                setattr(client, name, MethodType(getattr(publish.WebRTCClient, name), client))
        return client

    async def new_manager(self, client, peer, session):
        with (
            patch.object(publish.WebRTCSubprocessManager, "start", new_callable=AsyncMock, return_value=True),
            patch.object(publish.WebRTCSubprocessManager, "send_message", new_callable=AsyncMock),
        ):
            self.assertTrue(await client.route_single_stream_recording_offer(
                self.STREAM, peer, "offer-sdp", session))
        return client.subprocess_managers[self.STREAM]

    async def queue_messages(self, manager, tag, session):
        sdp = {"type": "sdp", "sdp_type": "answer", "sdp": tag + "-answer"}
        ice = {"type": "ice", "candidate": tag + "-candidate", "sdpMLineIndex": 1}
        if session is not None:
            sdp["session_id"] = ice["session_id"] = session
        # Real IPC dispatch registers synchronous callbacks which create tasks.
        # No event-loop yield occurs inside these dispatch coroutines.
        await manager._handle_message(sdp)
        await manager._handle_message(ice)

    def sent(self, client):
        return [call.args[0] for call in client.sendMessageAsync.await_args_list]

    async def exercise_replacement(self, new_uuid, old_session):
        client = self.fixture()
        old = await self.new_manager(client, "original", "old-session")
        await self.queue_messages(old, "retiring", old_session)
        # Simulate retirement/re-registration without any intervening await
        # that could run the queued old callbacks. Use the real manager
        # creation/offer routing to register the new callback owner.
        client.subprocess_managers.pop(self.STREAM)
        client.uuid_to_stream_id.clear()
        client.stream_id_to_uuid.clear()
        new = await self.new_manager(client, new_uuid, "new-session")
        self.assertIsNot(old, new)
        await self.queue_messages(new, "current", "new-session")
        await asyncio.sleep(0)
        self.assertEqual(self.sent(client), [
            {"description": {"type": "answer", "sdp": "current-answer"},
             "UUID": new_uuid, "session": "new-session"},
            {"candidates": [{"candidate": "current-candidate", "sdpMLineIndex": 1}],
             "UUID": new_uuid, "session": "new-session", "type": "remote"},
        ])

    async def test_old_callbacks_do_not_use_same_uuid_replacement(self):
        await self.exercise_replacement("original", "old-session")

    async def test_old_callbacks_do_not_use_different_uuid_replacement(self):
        await self.exercise_replacement("replacement", "old-session")

    async def test_old_callbacks_without_session_still_rejected_by_identity(self):
        await self.exercise_replacement("replacement", None)

    async def test_same_manager_ignores_explicit_obsolete_session(self):
        client = self.fixture()
        manager = await self.new_manager(client, "peer", "old-session")
        await self.queue_messages(manager, "retiring", "old-session")
        # The existing manager can renegotiate without being replaced.
        with patch.object(manager, "send_message", new_callable=AsyncMock):
            await client.handle_subprocess_offer(self.STREAM, "new-offer", "new-session")
        await self.queue_messages(manager, "current", "new-session")
        await asyncio.sleep(0)
        self.assertEqual([m.get("session") for m in self.sent(client)], ["new-session", "new-session"])

    async def test_retired_manager_with_no_replacement_drops_messages(self):
        client = self.fixture()
        manager = await self.new_manager(client, "peer", "session")
        await self.queue_messages(manager, "retired", "session")
        # Main detaches manager before awaiting process stop but maps may linger.
        client.subprocess_managers.pop(self.STREAM)
        await asyncio.sleep(0)
        self.assertEqual(self.sent(client), [])

    async def test_current_manager_missing_session_keeps_existing_wire_shape(self):
        client = self.fixture()
        manager = await self.new_manager(client, "peer", "session")
        await self.queue_messages(manager, "legacy", None)
        await asyncio.sleep(0)
        self.assertEqual(self.sent(client), [
            {"description": {"type": "answer", "sdp": "legacy-answer"}, "UUID": "peer"},
            {"candidates": [{"candidate": "legacy-candidate", "sdpMLineIndex": 1}],
             "UUID": "peer", "session": None, "type": "remote"},
        ])

    async def test_current_manager_known_message_when_session_unknown(self):
        client = self.fixture()
        manager = await self.new_manager(client, "peer", None)
        await self.queue_messages(manager, "early", "reported-session")
        await asyncio.sleep(0)
        self.assertEqual([m.get("session") for m in self.sent(client)],
                         ["reported-session", "reported-session"])


if __name__ == "__main__":
    unittest.main()
