import unittest

from server.game import Bullet, Game, Item
from shared.protocol import BASE_DAMAGE, BOOST_DAMAGE, BOOST_DURATION, ITEM_SPAWN_INTERVAL, MAP_SIZES, PLAYER_RADIUS


class GameTests(unittest.TestCase):
    def setUp(self):
        self.game = Game()
        self.game.add_player("a", "Player1")
        self.game.add_player("b", "Player2")
        self.game.mark_ready("a")
        self.game.mark_ready("b")
        self.game.drain_events()

    def hit(self, target_id, owner_id, damage=BASE_DAMAGE):
        target = self.game.players[target_id]
        self.game.bullets.append(Bullet(owner_id, target.x - 30, target.y, 650, 0, damage))

    def test_ten_normal_hits_end_once_and_preserve_records_on_rematch(self):
        for index in range(10):
            self.hit("b", "a")
            self.game.update(1 / 60)
            self.assertEqual(self.game.players["b"].health, 100 - (index + 1) * 10)
        self.assertEqual(self.game.result["winner_id"], "a")
        self.game.update(1.0)
        self.game.finish_match("a", "knockout")
        self.assertEqual(self.game.records["Player1"]["wins"], 1)
        self.assertEqual(self.game.records["Player2"]["losses"], 1)
        self.game.request_rematch("a")
        self.game.request_rematch("a")
        self.assertEqual(self.game.phase, "finished")
        self.game.request_rematch("b")
        self.assertEqual(self.game.phase, "playing")
        self.assertEqual(self.game.match_id, 2)
        self.assertTrue(all(p.health == 100 for p in self.game.players.values()))
        self.assertEqual(self.game.records["Player1"]["wins"], 1)

    def test_item_damage_expiry_and_respawn(self):
        player = self.game.players["a"]
        self.game.items = [Item(100, "damage", player.x, player.y, self.game.now + 30)]
        self.game.update(1 / 60)
        self.assertEqual(self.game.items, [])
        self.assertAlmostEqual(player.effects["damage"] - self.game.now, BOOST_DURATION)
        self.game.fire(player)
        self.assertEqual(self.game.bullets[-1].damage, BOOST_DAMAGE)
        self.hit("b", "a", BOOST_DAMAGE)
        self.game.update(1 / 60)
        self.assertEqual(self.game.players["b"].health, 85)
        for _ in range(int(BOOST_DURATION * 60) + 2):
            self.game.update(1 / 60)
        self.game.fire(player)
        self.assertEqual(self.game.bullets[-1].damage, BASE_DAMAGE)
        for _ in range(int((ITEM_SPAWN_INTERVAL - BOOST_DURATION) * 60) + 2):
            self.game.update(1 / 60)
        self.assertTrue(self.game.items)

    def test_simultaneous_death_and_timeout_are_draws(self):
        for player in self.game.players.values():
            player.health = 10
        self.hit("a", "b")
        self.hit("b", "a")
        self.game.update(1 / 60)
        self.assertEqual(self.game.result["reason"], "simultaneous")
        self.assertTrue(all(r["draws"] == 1 for r in self.game.records.values()))
        self.game.start_match()
        self.game.round_end = self.game.now + 0.01
        self.game.update(0.02)
        self.assertEqual(self.game.result["reason"], "timeout")
        self.assertTrue(all(r["draws"] == 2 for r in self.game.records.values()))

    def test_disconnect_records_one_forfeit_and_reconnect_reuses_name(self):
        self.game.remove_player("b")
        self.game.remove_player("b")
        self.assertEqual(self.game.records["Player1"]["wins"], 1)
        self.assertEqual(self.game.records["Player2"]["losses"], 1)
        self.game.add_player("new-b", "Player2")
        self.game.mark_ready("new-b")
        self.assertEqual(self.game.phase, "playing")
        self.assertEqual(self.game.records["Player2"]["losses"], 1)
        self.assertTrue(all(p.health == 100 for p in self.game.players.values()))

    def test_invalid_and_stale_input_cannot_move_players(self):
        player = self.game.players["a"]
        start = (player.x, player.y)
        message = {"match_id": self.game.match_id - 1, "move": [1, 0],
                   "aim": [1, 0], "shooting": False}
        self.game.set_input("a", message)
        self.game.update(0.1)
        self.assertEqual((player.x, player.y), start)
        message["match_id"] = self.game.match_id
        message["move"] = [float("nan"), 0]
        self.game.set_input("a", message)
        message["move"] = [10 ** 1000, 0]
        self.game.set_input("a", message)
        self.game.update(0.1)
        self.assertEqual((player.x, player.y), start)
        message["move"] = [1, 1]
        self.game.set_input("a", message)
        self.game.update(0.1)
        self.assertAlmostEqual(((player.x - start[0]) ** 2 + (player.y - start[1]) ** 2) ** 0.5, 25)
        stopped = (player.x, player.y)
        self.game.update(0.5)
        self.assertEqual((player.x, player.y), stopped)

    def test_map_selection_permissions_and_rematch_votes(self):
        self.game.select_map("a", "large")
        self.assertEqual(self.game.map_size, "medium")  # Cannot change during play.
        self.game.finish_match(None, "timeout")
        self.game.request_rematch("b")
        for player_id, size in [("b", "large"), ("unknown", "small"), ("a", []), ("a", "invalid")]:
            self.game.select_map(player_id, size)
            self.assertEqual(self.game.map_size, "medium")
            self.assertEqual(self.game.rematch_votes, {"b"})
        self.game.select_map("a", "large")
        self.assertEqual(self.game.rematch_votes, set())
        self.assertEqual(self.game.snapshot()["arena"], {"width": 2400, "height": 1600})
        self.game.request_rematch("a")
        self.game.request_rematch("b")
        self.assertEqual(len(self.game.items), 1)
        self.assertEqual(self.game.players["b"].x, 2000)
        self.game.remove_player("a")
        self.assertEqual(self.game.snapshot()["host_id"], "b")
        self.game.select_map("b", "small")
        self.assertEqual(self.game.map_size, "small")

    def test_map_sizes_control_spawns_boundaries_items_and_bullets(self):
        self.assertEqual(MAP_SIZES, {"small": (1200, 800), "medium": (1800, 1200),
                                     "large": (2400, 1600)})
        for size, (width, height) in MAP_SIZES.items():
            with self.subTest(size=size):
                game = Game(map_size=size)
                game.add_player("a", "Player1")
                game.add_player("b", "Player2")
                game.mark_ready("a")
                game.mark_ready("b")
                self.assertEqual(len(game.items), 1)
                player = game.players["a"]
                self.assertEqual((player.x, player.y), (width / 6, height / 2))
                for direction, expected in [(1, (width - PLAYER_RADIUS, height - PLAYER_RADIUS)),
                                            (-1, (PLAYER_RADIUS, PLAYER_RADIUS))]:
                    player.x = width - 1 if direction == 1 else 1
                    player.y = height - 1 if direction == 1 else 1
                    game.set_input("a", {"match_id": 1, "move": [direction, direction],
                                         "aim": [1, 0], "shooting": False})
                    game.update(0.1)
                    self.assertEqual((player.x, player.y), expected)
                for _ in range(20):
                    game.items.clear()
                    game.item_spawn_at = game.now
                    game.update_items()
                    self.assertTrue(PLAYER_RADIUS < game.items[0].x < width - PLAYER_RADIUS)
                    self.assertTrue(PLAYER_RADIUS < game.items[0].y < height - PLAYER_RADIUS)
                game.bullets = [Bullet("a", width - 10, 50, 0, 0, 10),
                                Bullet("a", width + 10, 50, 0, 0, 10),
                                Bullet("a", 50, height + 10, 0, 0, 10)]
                game.update_bullets(0.01)
                self.assertEqual(len(game.bullets), 1)
                self.assertEqual(game.bullets[0].x, width - 10)


if __name__ == "__main__":
    unittest.main()
