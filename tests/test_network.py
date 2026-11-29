import socket
import struct
import time
import unittest

from client.network import ClientNetwork
from server.main import GameServer
from server.game import Item
from shared.protocol import ProtocolError, decode_message, encode_message, encode_tcp, extract_tcp_messages


class ProtocolTests(unittest.TestCase):
    def test_fragmented_and_combined_tcp_frames(self):
        expected = [{"type": "hello", "name": "플레이어"}, {"type": "rematch"}]
        wire = b"".join(encode_tcp(message) for message in expected)
        incoming = bytearray()
        received = []
        for byte in wire:
            incoming.append(byte)
            received.extend(extract_tcp_messages(incoming))
        self.assertEqual(received, expected)
        self.assertEqual(incoming, bytearray())
        self.assertEqual(extract_tcp_messages(bytearray(wire)), expected)

    def test_bad_lengths_and_nonfinite_json_are_rejected(self):
        with self.assertRaises(ProtocolError):
            extract_tcp_messages(bytearray(struct.pack("!I", 1000000)))
        with self.assertRaises(ProtocolError):
            decode_message(b'{"type":"input","aim":[NaN,0]}')


class NetworkTests(unittest.TestCase):
    def setUp(self):
        self.server = GameServer("127.0.0.1", 0, 0)
        self.port = self.server.network.tcp.getsockname()[1]
        self.clients = []

    def tearDown(self):
        for client in self.clients:
            client.close()
        self.server.network.close()

    def connect(self, name):
        client = ClientNetwork("127.0.0.1", name, self.port)
        self.clients.append(client)
        return client

    def pump(self, frames=60, shooter=None):
        for _ in range(frames):
            for client in self.clients:
                client.poll()
                direction = (1, 0) if client is self.clients[0] else (-1, 0)
                client.send_input((0, 0), direction, client is shooter)
            self.server.step(1 / 60)
            time.sleep(0.001)
        for client in self.clients:
            client.poll()

    def test_real_tcp_udp_match_rematch_and_forfeit(self):
        player1 = self.connect("Player1")
        player2 = self.connect("Player2")
        self.pump()
        self.assertEqual(self.server.game.phase, "playing")
        self.assertEqual(len(self.server.network.sessions), 2)
        self.assertGreater(player1.udp_received, 0)
        self.assertGreater(player2.udp_received, 0)
        self.assertEqual(player1.state["match_id"], 1)
        initial_layout = player1.state["obstacles"]
        self.assertTrue(initial_layout)
        self.assertEqual(initial_layout, player2.state["obstacles"])
        # Fight in the open edge corridor so random cover cannot block this test.
        for index, player in enumerate(self.server.game.players.values()):
            player.x, player.y = 100 + index * 500, 18
        self.pump(330, shooter=player1)
        self.assertEqual(self.server.game.phase, "finished")
        self.assertEqual(self.server.game.result["winner_id"], player1.player_id)
        self.assertEqual(player1.state["phase"], "finished")
        self.assertEqual(player2.state["phase"], "finished")
        self.assertEqual(player1.records[0]["wins"], 1)
        player1.request_rematch()
        player2.request_rematch()
        self.pump()
        self.assertEqual(player1.state["match_id"], 2)
        self.assertTrue(all(p["health"] == 100 for p in player2.state["players"]))
        self.assertNotEqual(player1.state["obstacles"], initial_layout)
        self.assertEqual(player1.state["obstacles"], player2.state["obstacles"])
        player2.close()
        self.pump()
        self.assertEqual(self.server.game.records["Player1"]["wins"], 2)
        self.assertEqual(self.server.game.records["Player2"]["losses"], 2)
        self.assertEqual(player1.state["phase"], "waiting")

    def test_full_room_and_duplicate_name_errors_reach_client(self):
        player1 = self.connect("Player1")
        self.pump()
        duplicate = self.connect("Player1")
        self.pump()
        self.assertIn("Name is already in use", duplicate.error)
        self.assertTrue(player1.connected)
        player2 = self.connect("Player2")
        self.pump()
        third = self.connect("Charlie")
        self.pump()
        self.assertIn("Room is full", third.error)
        self.assertTrue(player2.connected)

    def test_selected_map_reaches_both_clients_and_survives_rematch(self):
        player1 = self.connect("Player1")
        self.pump()
        player1.select_map("large")
        self.pump()
        self.assertEqual(player1.state["map_size"], "large")
        player2 = self.connect("Player2")
        self.pump()
        for client in (player1, player2):
            self.assertEqual(client.state["arena"], {"width": 2400, "height": 1600})
            self.assertEqual(client.state["host_id"], player1.player_id)
            self.assertEqual(client.state["obstacles"], self.server.game.snapshot()["obstacles"])
        player1.select_map("small")
        self.pump()
        self.assertEqual(self.server.game.map_size, "large")
        self.server.game.finish_match(None, "timeout")
        self.pump()
        player2.select_map("small")
        self.pump()
        self.assertEqual(player1.state["map_size"], "large")
        player1.select_map("small")
        self.pump()
        player1.request_rematch()
        player2.request_rematch()
        self.pump()
        for client in (player1, player2):
            self.assertEqual(client.state["phase"], "playing")
            self.assertEqual(client.state["arena"], {"width": 1200, "height": 800})
            self.assertEqual(client.state["items"], self.server.game.snapshot()["items"])
            self.assertTrue(client.state["obstacles"])
            self.assertEqual(client.state["obstacles"], self.server.game.snapshot()["obstacles"])
            self.assertIsNone(client.error)

    def test_udp_auth_sequence_and_stale_snapshot(self):
        player1 = self.connect("Player1")
        self.connect("Player2")
        self.pump()
        session = next(s for s in self.server.network.sessions.values() if s.player_id == player1.player_id)
        original_sequence = session.last_udp_sequence
        message = {"type": "input", "player_id": player1.player_id, "token": "wrong",
                   "seq": original_sequence + 10, "match_id": 1, "move": [1, 0],
                   "aim": [1, 0], "shooting": False}
        player1.udp.sendto(encode_message(message), player1.udp_address)
        self.server.step(1 / 60)
        self.assertEqual(session.last_udp_sequence, original_sequence)
        message["token"] = player1.token
        player1.udp.sendto(encode_message(message), player1.udp_address)
        self.server.step(1 / 60)
        position = self.server.game.players[player1.player_id].x
        self.assertGreater(position, 150)
        message["seq"] -= 1
        message["move"] = [-1, 0]
        player1.udp.sendto(encode_message(message), player1.udp_address)
        self.server.step(1 / 60)
        self.assertGreater(self.server.game.players[player1.player_id].x, position)
        before = player1.state
        player1.accept_state({"seq": player1.last_state_sequence, "phase": "wrong"})
        self.assertIs(player1.state, before)

    def test_items_and_all_effects_are_synchronized_over_udp(self):
        player1 = self.connect("Player1")
        player2 = self.connect("Player2")
        self.pump()
        game = self.server.game
        player = game.players[player1.player_id]
        game.items = [Item(index, kind, player.x, player.y, game.now + 30)
                      for index, kind in enumerate(("damage", "rapid", "spread"))]
        self.pump()
        for client in (player1, player2):
            own = next(p for p in client.state["players"] if p["id"] == player1.player_id)
            self.assertEqual(set(own["effects"]), {"damage", "rapid", "spread"})
            self.assertEqual(client.state["items"], [])
        game.item_spawn_at = game.now
        self.pump()
        for client in (player1, player2):
            self.assertEqual(client.state["items"], game.snapshot()["items"])
            self.assertTrue(client.state["items"])

    def test_fragmented_hello_over_real_tcp(self):
        raw = socket.create_connection(("127.0.0.1", self.port))
        raw.settimeout(1)
        try:
            frame = encode_tcp({"type": "hello", "name": "Fragmented"})
            raw.sendall(frame[:2])
            self.server.step(1 / 60)
            self.server.step(1 / 60)
            self.assertEqual(len(self.server.game.players), 0)
            raw.sendall(frame[2:])
            for _ in range(5):
                self.server.step(1 / 60)
                time.sleep(0.001)
            messages = extract_tcp_messages(bytearray(raw.recv(65536)))
            self.assertEqual(messages[0]["type"], "welcome")
        finally:
            raw.close()


if __name__ == "__main__":
    unittest.main()
