"""Pygame lifecycle, player input, network polling, and the client event loop."""

import time

from client.camera import arena_view, arena_viewport
from client.rendering import can_select_map, draw_frame, map_buttons
from shared.protocol import INPUT_HZ


WINDOW_SIZE = (1180, 720)


def read_input(pygame, state, own_id):
    ox, oy, width, height, scale = arena_view(state, own_id)
    vx, vy, view_width, view_height, _ = arena_viewport()
    keys = pygame.key.get_pressed()
    focused = pygame.key.get_focused()
    dx = int(keys[pygame.K_d] or keys[pygame.K_RIGHT]) - int(keys[pygame.K_a] or keys[pygame.K_LEFT])
    dy = int(keys[pygame.K_s] or keys[pygame.K_DOWN]) - int(keys[pygame.K_w] or keys[pygame.K_UP])
    if not focused:
        dx, dy = 0, 0
    mouse_x, mouse_y = pygame.mouse.get_pos()
    aim = (1.0, 0.0)
    if state:
        own = next((p for p in state["players"] if p["id"] == own_id), None)
        if own:
            aim = ((mouse_x - ox) / scale - own["x"], (mouse_y - oy) / scale - own["y"])
    inside = (vx <= mouse_x < vx + view_width and vy <= mouse_y < vy + view_height
              and ox <= mouse_x < ox + width * scale and oy <= mouse_y < oy + height * scale)
    shooting = bool(focused and inside and pygame.mouse.get_pressed()[0])
    return (dx, dy), aim, shooting


def run_client(pygame, network, name, host):
    pygame.display.init()
    pygame.font.init()
    surface = pygame.display.set_mode(WINDOW_SIZE)
    pygame.display.set_caption(f"1v1 Arena — {name}")
    fonts = {key: pygame.font.SysFont("malgungothic,nanumgothic,notosanscjkkr,arial", size)
             for key, size in [("title", 28), ("body", 20), ("small", 15)]}
    clock = pygame.time.Clock()
    last_input = 0.0
    scroll = 0
    running = True
    try:
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_r and network.state and network.state["phase"] == "finished":
                        network.request_rematch()
                elif event.type == pygame.MOUSEWHEEL:
                    scroll = max(0, min(max(0, len(network.records) - 12), scroll - event.y))
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if can_select_map(network.state, network.player_id):
                        for size, rect in map_buttons(pygame):
                            if rect.collidepoint(event.pos):
                                network.select_map(size)
            network.poll()
            now = time.monotonic()
            if now - last_input >= 1.0 / INPUT_HZ:
                network.send_input(*read_input(pygame, network.state, network.player_id))
                last_input = now
            draw_frame(pygame, surface, network, name, host, fonts, scroll, now)
            pygame.display.flip()
            clock.tick(60)
    finally:
        network.close()
        pygame.quit()
