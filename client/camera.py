"""Viewport geometry and the world-to-screen camera shared by drawing and input."""

from shared.protocol import ARENA_HEIGHT, ARENA_WIDTH, MAP_SIZES


ARENA_ORIGIN = (20, 90)


def arena_viewport():
    """Keep the small map's viewport and zoom for every map size."""
    width, height = MAP_SIZES["small"]
    scale = min(ARENA_WIDTH / width, ARENA_HEIGHT / height)
    screen_width, screen_height = width * scale, height * scale
    return (ARENA_ORIGIN[0] + (ARENA_WIDTH - screen_width) / 2,
            ARENA_ORIGIN[1] + (ARENA_HEIGHT - screen_height) / 2,
            screen_width, screen_height, scale)


def arena_view(state, own_id=None):
    """Share the player-following camera between drawing and mouse aiming."""
    vx, vy, view_width, view_height, scale = arena_viewport()
    arena = state.get("arena", {}) if state else {}
    width = arena.get("width", MAP_SIZES["small"][0])
    height = arena.get("height", MAP_SIZES["small"][1])
    camera_x, camera_y = width / 2, height / 2
    if state and (width > MAP_SIZES["small"][0] or height > MAP_SIZES["small"][1]):
        own = next((p for p in state["players"] if p["id"] == own_id), None)
        if own:
            camera_x, camera_y = own["x"], own["y"]
    ox = vx + view_width / 2 - camera_x * scale
    oy = vy + view_height / 2 - camera_y * scale
    return ox, oy, width, height, scale
