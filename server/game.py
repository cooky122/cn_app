"""Authoritative game rules. This module does not open sockets or draw graphics."""

import math
import random
from dataclasses import dataclass, field

from shared.protocol import (
    MAP_SIZES, BASE_DAMAGE, BOOST_DAMAGE, BOOST_DURATION,
    ATTACK_SPEED_MULTIPLIER, BULLET_RADIUS, BULLET_SPEED, INPUT_TIMEOUT,
    ITEM_LIFETIME, ITEM_RADIUS, ITEM_SPAWN_INTERVAL, ITEM_TYPES, MAX_HEALTH,
    PLAYER_RADIUS, PLAYER_SPEED, ROUND_DURATION, SHOT_INTERVAL,
)


@dataclass
class Player:
    player_id: str
    name: str
    x: float = 0.0
    y: float = 0.0
    health: int = MAX_HEALTH
    ready: bool = False
    move: tuple = (0.0, 0.0)
    aim: tuple = (1.0, 0.0)
    shooting: bool = False
    last_input: float = -100.0
    last_shot: float = -100.0
    effects: dict = field(default_factory=dict)


@dataclass
class Item:
    item_id: int
    kind: str
    x: float
    y: float
    expires_at: float


@dataclass
class Bullet:
    owner: str
    x: float
    y: float
    vx: float
    vy: float
    damage: int
    lifetime: float = 2.0


class Game:
    def __init__(self, round_duration=ROUND_DURATION, map_size="medium"):
        if map_size not in MAP_SIZES:
            raise ValueError("Unsupported map size.")
        self.map_size = map_size
        self.width, self.height = MAP_SIZES[map_size]
        self.players = {}
        # Names identify characters for this server process. No disk writes occur.
        self.records = {}
        self.phase = "waiting"
        self.match_id = 0
        self.sequence = 0
        self.now = 0.0
        self.round_duration = round_duration
        self.round_end = 0.0
        self.bullets = []
        self.obstacles = []
        self.items = []
        self.next_item_id = 0
        self.item_spawn_at = 0.0
        self.result = None
        self.rematch_votes = set()
        self.events = []

    def add_player(self, player_id, name):
        if not isinstance(name, str):
            raise ValueError("Name must be a string.")
        name = name.strip()
        if not name or len(name) > 16 or any(not char.isprintable() for char in name):
            raise ValueError("Name must contain 1-16 printable characters.")
        if len(self.players) >= 2:
            raise ValueError("Room is full. Two players are already connected.")
        if any(player.name == name for player in self.players.values()):
            raise ValueError("Name is already in use. Choose a different name.")
        player = Player(player_id, name)
        self.players[player_id] = player
        self.records.setdefault(name, {"wins": 0, "draws": 0, "losses": 0})
        self.place_players()
        self.emit("lobby")

    def place_players(self):
        for index, player in enumerate(self.players.values()):
            margin = self.width / 6
            player.x = margin if index == 0 else self.width - margin
            player.y = self.height / 2
            player.aim = (1.0, 0.0) if index == 0 else (-1.0, 0.0)

    def select_map(self, player_id, map_size):
        if (player_id != next(iter(self.players), None)
                or player_id is None or self.phase == "playing"
                or not isinstance(map_size, str) or map_size not in MAP_SIZES
                or map_size == self.map_size):
            return
        self.map_size = map_size
        self.width, self.height = MAP_SIZES[map_size]
        self.place_players()
        self.items.clear()
        self.bullets.clear()
        self.obstacles.clear()
        self.rematch_votes.clear()
        self.emit("map_changed")

    def mark_ready(self, player_id):
        player = self.players[player_id]
        if player.ready:
            return
        player.ready = True
        self.emit("lobby")
        if len(self.players) == 2 and all(p.ready for p in self.players.values()):
            self.start_match()

    def start_match(self):
        self.phase = "playing"
        self.match_id += 1
        self.round_end = self.now + self.round_duration
        self.bullets.clear()
        self.items.clear()
        self.item_spawn_at = self.now
        self.result = None
        self.rematch_votes.clear()
        self.place_players()
        self.generate_obstacles()
        for player in self.players.values():
            player.health = MAX_HEALTH
            player.effects.clear()
            player.last_shot = self.now - SHOT_INTERVAL
            player.move = (0.0, 0.0)
            player.shooting = False
            player.last_input = -100.0
        self.update_items()
        self.emit("match_start")

    def set_input(self, player_id, message):
        """Only validated movement and aim enter the simulation."""
        if message.get("match_id") != self.match_id:
            return
        move = message.get("move")
        aim = message.get("aim")
        if not self.valid_vector(move) or not self.valid_vector(aim):
            return
        if not isinstance(message.get("shooting"), bool):
            return
        player = self.players[player_id]
        player.move = self.unit_vector(move)
        direction = self.unit_vector(aim)
        if direction != (0.0, 0.0):
            player.aim = direction
        player.shooting = message["shooting"]
        player.last_input = self.now

    @staticmethod
    def valid_vector(value):
        return (
            isinstance(value, list) and len(value) == 2
            and all(type(part) in (int, float) and abs(part) <= 10000
                    and math.isfinite(part) for part in value)
        )

    @staticmethod
    def unit_vector(value):
        length = math.hypot(*value)
        if length == 0:
            return (0.0, 0.0)
        return (value[0] / length, value[1] / length)

    def request_rematch(self, player_id):
        if self.phase != "finished" or player_id not in self.players:
            return
        self.rematch_votes.add(player_id)
        if len(self.rematch_votes) == 2:
            self.start_match()
        else:
            self.emit("rematch")

    def remove_player(self, player_id):
        if player_id not in self.players:
            return
        if self.phase == "playing":
            winner = next(pid for pid in self.players if pid != player_id)
            self.finish_match(winner, "disconnect")
        del self.players[player_id]
        self.phase = "waiting"
        self.bullets.clear()
        self.obstacles.clear()
        self.items.clear()
        self.rematch_votes.clear()
        self.result = None
        self.place_players()
        for player in self.players.values():
            player.move = (0.0, 0.0)
            player.shooting = False
        self.emit("lobby")

    def update(self, dt):
        self.now += dt
        self.sequence += 1
        if self.phase != "playing":
            return
        for player in self.players.values():
            if self.now - player.last_input > INPUT_TIMEOUT:
                player.move = (0.0, 0.0)
                player.shooting = False
            self.move_player(player, player.move[0] * PLAYER_SPEED * dt,
                             player.move[1] * PLAYER_SPEED * dt)
        self.update_items()
        for player in self.players.values():
            if player.shooting and self.now - player.last_shot + 1e-9 >= self.shot_interval(player):
                self.fire(player)
        self.update_bullets(dt)
        defeated = [p for p in self.players.values() if p.health <= 0]
        if len(defeated) == 2:
            self.finish_match(None, "simultaneous")
        elif defeated:
            winner = next(pid for pid in self.players if pid != defeated[0].player_id)
            self.finish_match(winner, "knockout")
        elif self.now >= self.round_end:
            self.finish_match(None, "timeout")

    def spawn_item(self):
        clearance = PLAYER_RADIUS + ITEM_RADIUS
        for _ in range(100):
            x = random.uniform(clearance, self.width - clearance)
            y = random.uniform(clearance, self.height - clearance)
            if (not self.position_clear(x, y, clearance)
                    or any(math.hypot(p.x - x, p.y - y) <= clearance + 10
                           for p in self.players.values())
                    or any(math.hypot(item.x - x, item.y - y) <= 2 * ITEM_RADIUS + 10
                           for item in self.items)):
                continue
            self.next_item_id += 1
            self.items.append(Item(self.next_item_id, random.choice(ITEM_TYPES), x, y,
                                   self.now + ITEM_LIFETIME))
            return True
        return False

    def update_items(self):
        if self.phase != "playing":
            return
        self.items = [item for item in self.items if item.expires_at > self.now]
        if self.now >= self.item_spawn_at and self.spawn_item():
            # Keep the spawn schedule independent of pickups; do not burst after a long tick.
            intervals = math.floor((self.now - self.item_spawn_at) / ITEM_SPAWN_INTERVAL) + 1
            self.item_spawn_at += intervals * ITEM_SPAWN_INTERVAL
        remaining = []
        for item in self.items:
            for player in self.players.values():
                if math.hypot(player.x - item.x, player.y - item.y) <= PLAYER_RADIUS + ITEM_RADIUS:
                    player.effects[item.kind] = self.now + BOOST_DURATION
                    break
            else:
                remaining.append(item)
        self.items = remaining

    def shot_interval(self, player):
        return SHOT_INTERVAL / (ATTACK_SPEED_MULTIPLIER
                                if player.effects.get("rapid", 0) > self.now else 1)

    def fire(self, player):
        dx, dy = player.aim
        damage = BOOST_DAMAGE if player.effects.get("damage", 0) > self.now else BASE_DAMAGE
        offset = PLAYER_RADIUS + BULLET_RADIUS + 2
        angles = (0, -math.pi / 4, math.pi / 4) if player.effects.get("spread", 0) > self.now else (0,)
        for angle in angles:
            vx = dx * math.cos(angle) - dy * math.sin(angle)
            vy = dx * math.sin(angle) + dy * math.cos(angle)
            x, y = player.x + vx * offset, player.y + vy * offset
            # Each muzzle path is checked separately so side shots cannot skip cover.
            if not any(self.obstacle_hit(player.x, player.y, x, y, rect) is not None
                       for rect in self.obstacles):
                self.bullets.append(Bullet(
                    player.player_id, x, y, vx * BULLET_SPEED, vy * BULLET_SPEED, damage,
                ))
        player.last_shot = self.now

    @staticmethod
    def circle_overlaps_rect(x, y, radius, rect):
        left, top, width, height = rect
        nearest_x = max(left, min(left + width, x))
        nearest_y = max(top, min(top + height, y))
        return math.hypot(x - nearest_x, y - nearest_y) < radius

    def position_clear(self, x, y, radius):
        return not any(self.circle_overlaps_rect(x, y, radius, rect)
                       for rect in self.obstacles)

    def generate_obstacles(self):
        """One structure per cell leaves a connected network of wide corridors."""
        columns, rows = self.width // 240, self.height // 240
        cell_width, cell_height = self.width / columns, self.height / rows
        cells = [(column, row) for column in range(columns) for row in range(rows)]
        random.shuffle(cells)
        self.obstacles = []
        target = round(8 * self.width * self.height / (1200 * 800))
        protected = [(p.x, p.y, 110) for p in self.players.values()]
        for column, row in cells:
            size = random.choice([(random.randint(80, 120), random.randint(80, 120)),
                                  (random.randint(130, 160), 60),
                                  (60, random.randint(130, 160))])
            width, height = size
            left = random.randint(math.ceil(column * cell_width + 40),
                                  math.floor((column + 1) * cell_width - width - 40))
            top = random.randint(math.ceil(row * cell_height + 40),
                                 math.floor((row + 1) * cell_height - height - 40))
            rect = (left, top, width, height)
            if any(self.circle_overlaps_rect(x, y, radius, rect) for x, y, radius in protected):
                continue
            self.obstacles.append(rect)
            if len(self.obstacles) == target:
                break

    def move_player(self, player, dx, dy):
        # Sweep each axis and slide along the other; even long steps cannot tunnel.
        for axis, distance in enumerate((dx, dy)):
            start = player.x if axis == 0 else player.y
            cross = player.y if axis == 0 else player.x
            limit = self.width if axis == 0 else self.height
            end = max(PLAYER_RADIUS, min(limit - PLAYER_RADIUS, start + distance))
            for left, top, width, height in self.obstacles:
                low, high, cross_low, cross_high = (
                    (left, left + width, top, top + height) if axis == 0
                    else (top, top + height, left, left + width))
                separation = max(cross_low - cross, cross - cross_high, 0)
                if separation >= PLAYER_RADIUS:
                    continue
                padding = math.sqrt(PLAYER_RADIUS ** 2 - separation ** 2)
                # Allow rounding error at a circle's tangent to a corner.
                if distance > 0 and start <= low - padding + 1e-7:
                    end = min(end, low - padding)
                elif distance < 0 and start >= high + padding - 1e-7:
                    end = max(end, high + padding)
            if axis == 0:
                player.x = end
            else:
                player.y = end

    @staticmethod
    def circle_hit(x1, y1, x2, y2, cx, cy, radius):
        """Return the first contact along a segment, or None for a miss."""
        dx, dy, px, py = x2 - x1, y2 - y1, x1 - cx, y1 - cy
        c = px * px + py * py - radius * radius
        if c <= 0:
            return 0.0
        a = dx * dx + dy * dy
        if a == 0:
            return None
        b = px * dx + py * dy
        discriminant = b * b - a * c
        if discriminant < 0:
            return None
        fraction = (-b - math.sqrt(discriminant)) / a
        return fraction if 0 <= fraction <= 1 else None

    @staticmethod
    def rect_hit(x1, y1, x2, y2, rect):
        left, top, width, height = rect
        enter, leave = 0.0, 1.0
        for start, delta, low, high in [(x1, x2 - x1, left, left + width),
                                        (y1, y2 - y1, top, top + height)]:
            if delta == 0:
                if not low <= start <= high:
                    return None
                continue
            near, far = sorted(((low - start) / delta, (high - start) / delta))
            enter, leave = max(enter, near), min(leave, far)
            if enter > leave:
                return None
        return enter

    @classmethod
    def obstacle_hit(cls, x1, y1, x2, y2, rect):
        # A swept bullet circle uses rounded corners, rather than a larger square.
        left, top, width, height = rect
        radius = BULLET_RADIUS
        contacts = [cls.rect_hit(x1, y1, x2, y2, (left - radius, top, width + 2 * radius, height)),
                    cls.rect_hit(x1, y1, x2, y2, (left, top - radius, width, height + 2 * radius))]
        contacts.extend(cls.circle_hit(x1, y1, x2, y2, x, y, radius)
                        for x in (left, left + width) for y in (top, top + height))
        return min((hit for hit in contacts if hit is not None), default=None)

    def update_bullets(self, dt):
        remaining = []
        for bullet in self.bullets:
            x, y = bullet.x + bullet.vx * dt, bullet.y + bullet.vy * dt
            wall_hit = min((hit for rect in self.obstacles
                            if (hit := self.obstacle_hit(bullet.x, bullet.y, x, y, rect)) is not None),
                           default=math.inf)
            target, target_hit = None, math.inf
            for player in self.players.values():
                if player.player_id == bullet.owner:
                    continue
                contact = self.circle_hit(bullet.x, bullet.y, x, y,
                                          player.x, player.y, PLAYER_RADIUS + BULLET_RADIUS)
                if contact is not None and contact < target_hit:
                    target, target_hit = player, contact
            if target is not None and target_hit < wall_hit:
                target.health = max(0, target.health - bullet.damage)
            hit = wall_hit != math.inf or target is not None
            bullet.x, bullet.y = x, y
            bullet.lifetime -= dt
            if not hit and bullet.lifetime > 0 and 0 <= x <= self.width and 0 <= y <= self.height:
                remaining.append(bullet)
        self.bullets = remaining

    def finish_match(self, winner_id, reason):
        if self.phase != "playing":
            return
        self.phase = "finished"
        for player in self.players.values():
            if winner_id is None:
                self.records[player.name]["draws"] += 1
            elif player.player_id == winner_id:
                self.records[player.name]["wins"] += 1
            else:
                self.records[player.name]["losses"] += 1
        winner_name = self.players[winner_id].name if winner_id else None
        self.result = {"winner_id": winner_id, "winner_name": winner_name, "reason": reason}
        self.bullets.clear()
        self.emit("match_end")

    def dashboard(self):
        return [{"name": name, **record} for name, record in self.records.items()]

    def snapshot(self):
        return {
            "type": "state", "seq": self.sequence, "match_id": self.match_id,
            "phase": self.phase,
            "map_size": self.map_size, "arena": {"width": self.width, "height": self.height},
            "host_id": next(iter(self.players), None),
            "remaining": round(max(0.0, self.round_end - self.now), 1) if self.phase == "playing" else 0,
            "players": [{
                "id": p.player_id, "name": p.name, "x": round(p.x, 1), "y": round(p.y, 1),
                "health": p.health, "ready": p.ready,
                "aim": [round(v, 3) for v in p.aim],
                "effects": {kind: round(until - self.now, 1) for kind, until in p.effects.items()
                            if until > self.now},
            } for p in self.players.values()],
            "bullets": [[round(b.x, 1), round(b.y, 1), b.owner, b.damage] for b in self.bullets],
            "obstacles": [list(rect) for rect in self.obstacles],
            "items": [{"id": item.item_id, "kind": item.kind,
                       "x": round(item.x, 1), "y": round(item.y, 1)} for item in self.items],
            "next_item_in": round(max(0.0, self.item_spawn_at - self.now), 1)
                            if self.phase == "playing" else 0,
            "result": self.result, "rematch_votes": sorted(self.rematch_votes),
        }

    def emit(self, event_type):
        self.events.append({"type": event_type, "state": self.snapshot(), "records": self.dashboard()})

    def drain_events(self):
        events, self.events = self.events, []
        return events
