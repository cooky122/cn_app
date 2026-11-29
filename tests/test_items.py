import math
import random
import unittest
from unittest.mock import patch

from server.game import Game, Item
from shared.protocol import (
    BOOST_DURATION, BULLET_SPEED, ITEM_LIFETIME, ITEM_SPAWN_INTERVAL, ITEM_TYPES,
    MAP_SIZES, MAX_UDP_PACKET, SHOT_INTERVAL, encode_message,
)


class ItemTests(unittest.TestCase):
    def setUp(self):
        self.game = Game(map_size="small")
        self.game.add_player("a", "Player1")
        self.game.add_player("b", "Player2")
        self.game.start_match()
        self.player = self.game.players["a"]

    def collect(self, kind):
        self.game.items = [Item(100, kind, self.player.x, self.player.y, self.game.now + 30)]
        self.game.update_items()
        self.assertEqual(self.game.items, [])

    def test_spawns_follow_clock_with_uncollected_items_and_expire(self):
        game = self.game
        first_id = game.items[0].item_id
        self.assertEqual(game.item_spawn_at, ITEM_SPAWN_INTERVAL)
        game.now = 9.99
        game.update_items()
        self.assertEqual(len(game.items), 1)
        for now, count in [(10, 2), (20, 3), (30, 3)]:
            game.now = now
            game.update_items()
            self.assertEqual(len(game.items), count)
            self.assertEqual(game.item_spawn_at, now + ITEM_SPAWN_INTERVAL)
        self.assertNotIn(first_id, [item.item_id for item in game.items])
        self.assertEqual(game.items[-1].expires_at, 30 + ITEM_LIFETIME)

    def test_pickup_does_not_postpone_spawn_and_same_item_is_collected_once(self):
        self.game.now = 4
        self.game.players["b"].x, self.game.players["b"].y = self.player.x, self.player.y
        self.collect("rapid")
        self.assertEqual(self.game.item_spawn_at, 10)
        self.assertEqual(self.game.players["b"].effects, {})
        self.game.now = 10
        self.game.update_items()
        self.assertEqual(len(self.game.items), 1)

    def test_full_map_sampling_including_edges_avoids_cover_and_players(self):
        for size, (width, height) in MAP_SIZES.items():
            game = Game(map_size=size)
            game.add_player("a", "Player1")
            game.start_match()
            game.items.clear()
            game.obstacles.clear()
            for x, y in [(32, 32), (width - 32, height - 32),
                         (width - 32, 32), (32, height - 32)]:
                with patch("server.game.random.uniform", side_effect=[x, y]), \
                        patch("server.game.random.choice", return_value="spread"):
                    self.assertTrue(game.spawn_item())
                self.assertEqual((game.items[-1].x, game.items[-1].y), (x, y))
                self.assertEqual(game.items[-1].kind, "spread")
            self.assertEqual(len(game.items), 4)
        game = self.game
        game.items.clear()
        with patch("server.game.random.uniform", side_effect=[self.player.x, self.player.y, 32, 32]):
            self.assertTrue(game.spawn_item())
        self.assertEqual((game.items[0].x, game.items[0].y), (32, 32))

    def test_effects_combine_refresh_independently_and_reset_on_rematch(self):
        for kind in ITEM_TYPES:
            self.collect(kind)
        self.assertEqual(set(self.player.effects), set(ITEM_TYPES))
        self.assertAlmostEqual(self.game.shot_interval(self.player), SHOT_INTERVAL / 1.5)
        self.game.now = 3
        self.collect("damage")
        self.assertEqual(self.player.effects["damage"], 3 + BOOST_DURATION)
        self.assertEqual(self.player.effects["rapid"], BOOST_DURATION)
        self.game.now = BOOST_DURATION
        self.assertEqual(self.game.shot_interval(self.player), SHOT_INTERVAL)
        state = self.game.snapshot()["players"][0]
        self.assertEqual(state["effects"], {"damage": 3.0})
        self.game.finish_match(None, "timeout")
        self.game.request_rematch("a")
        self.game.request_rematch("b")
        self.assertEqual(self.player.effects, {})
        self.assertEqual(len(self.game.items), 1)
        self.assertEqual(self.game.item_spawn_at, self.game.now + ITEM_SPAWN_INTERVAL)

    def test_rapid_produces_six_volleys_per_second_instead_of_four(self):
        for rapid, expected in [(False, 4), (True, 6)]:
            game = self.game
            game.now = 0
            game.items.clear()
            game.item_spawn_at = 10
            self.player.effects = {"rapid": 8} if rapid else {}
            self.player.last_shot = -SHOT_INTERVAL
            self.player.x, self.player.y = 100, 18
            with patch.object(game, "fire", wraps=game.fire) as fire:
                for _ in range(60):
                    game.set_input("a", {"match_id": game.match_id, "move": [0, 0],
                                         "aim": [1, 0], "shooting": True})
                    game.update(1 / 60)
                self.assertEqual(fire.call_count, expected)

    def test_spread_angles_speed_damage_and_expiry(self):
        self.game.obstacles.clear()
        self.player.aim = (0, 1)
        self.collect("damage")
        self.collect("spread")
        self.game.fire(self.player)
        self.assertEqual(len(self.game.bullets), 3)
        angles = sorted(round(math.degrees(math.atan2(b.vy, b.vx))) for b in self.game.bullets)
        self.assertEqual(angles, [45, 90, 135])
        for bullet in self.game.bullets:
            self.assertAlmostEqual(math.hypot(bullet.vx, bullet.vy), BULLET_SPEED)
            self.assertEqual(bullet.damage, 15)
        self.game.now = BOOST_DURATION
        self.game.fire(self.player)
        self.assertEqual(len(self.game.bullets), 4)
        self.assertEqual(self.game.bullets[-1].damage, 10)
        self.assertTrue(all(b.damage == 15 for b in self.game.bullets[:3]))

    def test_each_spread_bullet_respects_its_own_cover(self):
        self.game.obstacles = [(300, 300, 100, 100)]
        self.player.x, self.player.y, self.player.aim = 260, 300, (1, 0)
        self.collect("spread")
        self.game.fire(self.player)
        self.assertEqual(len(self.game.bullets), 3)
        self.game.update_bullets(0.1)
        self.assertEqual(len(self.game.bullets), 1)  # Only the upper diagonal clears the corner.
        self.assertLess(self.game.bullets[0].vy, 0)
        self.game.bullets.clear()
        self.player.x = 282
        self.game.fire(self.player)
        self.assertEqual(len(self.game.bullets), 1)  # Adjacent cover blocks the other muzzle paths.
        self.assertLess(self.game.bullets[0].vy, 0)

    def test_snapshot_handles_largest_map_with_combined_effects(self):
        with patch("server.game.random", random.Random(42)):
            game = Game(map_size="large")
            game.add_player("a", "Player1")
            game.add_player("b", "Player2")
            game.start_match()
            for player in game.players.values():
                player.effects = {kind: 8 for kind in ITEM_TYPES}
                for _ in range(12):
                    game.fire(player)
            self.assertLess(len(encode_message(game.snapshot())), MAX_UDP_PACKET)


if __name__ == "__main__":
    unittest.main()
