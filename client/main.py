"""Pygame input, arena rendering, and an in-memory-record dashboard."""

import argparse
import math
import os
import secrets
import time

from client.network import ClientNetwork
from shared.protocol import ARENA_HEIGHT, ARENA_WIDTH, INPUT_HZ, ITEM_RADIUS, MAP_SIZES, MAX_HEALTH, PLAYER_RADIUS, TCP_PORT


WINDOW_SIZE = (1180, 720)
ARENA_ORIGIN = (20, 90)
BACKGROUND = (14, 19, 30)
PANEL = (23, 31, 46)
TEXT = (230, 237, 246)
MUTED = (145, 163, 186)
COLORS = [(74, 195, 255), (255, 112, 130)]
BOOST_COLOR = (255, 199, 75)
ITEM_STYLES = {
    "damage": (BOOST_COLOR, "+", "공격력 +50%"),
    "rapid": ((91, 230, 164), ">>", "공격속도 +50%"),
    "spread": ((194, 148, 255), "3", "3방향 발사"),
}
MAP_LABELS = {"small": "소형", "medium": "중형", "large": "대형"}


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


def can_select_map(state, own_id):
    return bool(state and own_id and state.get("host_id") == own_id
                and state["phase"] in ("waiting", "finished"))


def map_buttons(pygame):
    return [(size, pygame.Rect(470 + index * 150, 54, 144, 28))
            for index, size in enumerate(MAP_SIZES)]


def draw_map_selector(pygame, surface, state, own_id, fonts):
    enabled = can_select_map(state, own_id)
    label = "맵 선택" if enabled else "맵 크기"
    draw_text(surface, label, (398, 59), fonts["small"], MUTED)
    for size, rect in map_buttons(pygame):
        selected = size == (state.get("map_size", "medium") if state else "medium")
        pygame.draw.rect(surface, (43, 69, 94) if selected else PANEL, rect, border_radius=5)
        if enabled:
            pygame.draw.rect(surface, COLORS[0] if selected else MUTED, rect, 1, border_radius=5)
        width, height = MAP_SIZES[size]
        label = fonts["small"].render(f"{MAP_LABELS[size]} {width}×{height}", True,
                                     TEXT if selected or enabled else MUTED)
        surface.blit(label, label.get_rect(center=rect.center))


def draw_text(surface, text, position, font, color=TEXT):
    surface.blit(font.render(str(text), True, color), position)


def draw_arena(pygame, surface, state, own_id, fonts):
    ox, oy, width, height, scale = arena_view(state, own_id)
    vx, vy, view_width, view_height, _ = arena_viewport()
    viewport = pygame.Rect(round(vx), round(vy), round(view_width), round(view_height))
    previous_clip = surface.get_clip()
    surface.set_clip(previous_clip.clip(viewport))
    pygame.draw.rect(surface, (9, 13, 22), viewport)
    screen_width, screen_height = width * scale, height * scale
    arena = pygame.Rect(round(ox), round(oy), round(screen_width), round(screen_height))
    pygame.draw.rect(surface, PANEL, arena, border_radius=10)
    pygame.draw.rect(surface, (66, 83, 107), arena, 2, border_radius=10)
    for x in range(50, width, 50):
        pygame.draw.line(surface, (30, 40, 57), (ox + x * scale, oy),
                         (ox + x * scale, oy + screen_height))
    for y in range(50, height, 50):
        pygame.draw.line(surface, (30, 40, 57), (ox, oy + y * scale),
                         (ox + screen_width, oy + y * scale))
    if not state:
        surface.set_clip(previous_clip)
        return
    for left, top, obstacle_width, obstacle_height in state.get("obstacles", []):
        rect = pygame.Rect(round(ox + left * scale), round(oy + top * scale),
                           round(obstacle_width * scale), round(obstacle_height * scale))
        if not viewport.colliderect(rect):
            continue
        shadow = rect.move(4, 5)
        pygame.draw.rect(surface, (10, 16, 25), shadow, border_radius=3)
        pygame.draw.rect(surface, (67, 82, 101), rect, border_radius=3)
        pygame.draw.rect(surface, (122, 145, 166), rect, 2, border_radius=3)
        inset = rect.inflate(-10, -10)
        if obstacle_width > obstacle_height * 1.5 or obstacle_height > obstacle_width * 1.5:
            pygame.draw.line(surface, (94, 112, 133), inset.topleft, inset.bottomright, 2)
        else:
            pygame.draw.rect(surface, (94, 112, 133), inset, 1)
            pygame.draw.line(surface, (94, 112, 133), inset.topleft, inset.bottomright, 2)
            pygame.draw.line(surface, (94, 112, 133), inset.topright, inset.bottomleft, 2)
    radius = max(1, round(PLAYER_RADIUS * scale))
    for item in state["items"]:
        center = (round(ox + item["x"] * scale), round(oy + item["y"] * scale))
        if not viewport.inflate(100, 60).collidepoint(center):
            continue
        color, symbol, label = ITEM_STYLES[item["kind"]]
        pygame.draw.circle(surface, color, center, max(1, round(ITEM_RADIUS * scale)))
        icon = fonts["small"].render(symbol, True, BACKGROUND)
        surface.blit(icon, icon.get_rect(center=center))
        caption = fonts["small"].render(label, True, color)
        surface.blit(caption, (center[0] - caption.get_width() // 2, center[1] + 18))
    player_colors = {p["id"]: COLORS[index] for index, p in enumerate(state["players"])}
    for x, y, owner, damage in state["bullets"]:
        color = BOOST_COLOR if damage > 10 else player_colors.get(owner, TEXT)
        pygame.draw.circle(surface, color, (round(ox + x * scale), round(oy + y * scale)),
                           max(1, round(5 * scale)))
    for player in state["players"]:
        x, y = round(ox + player["x"] * scale), round(oy + player["y"] * scale)
        if not viewport.inflate(2 * (radius + 6), 2 * (radius + 6)).collidepoint(x, y):
            continue
        color = player_colors[player["id"]]
        effects = [(kind, seconds) for kind, seconds in player["effects"].items() if seconds > 0]
        for index, (kind, _) in enumerate(effects):
            pygame.draw.circle(surface, ITEM_STYLES[kind][0], (x, y), radius + 6 + index * 4, 2)
        pygame.draw.circle(surface, color, (x, y), radius)
        if player["id"] == own_id:
            pygame.draw.circle(surface, TEXT, (x, y), radius + 2, 2)
        dx, dy = player["aim"]
        pygame.draw.line(surface, TEXT, (x, y),
                         (round(x + dx * 29 * scale), round(y + dy * 29 * scale)),
                         max(1, round(5 * scale)))
        label = f'{player["name"]}  {player["health"]} HP'
        label_surface = fonts["small"].render(label, True, TEXT)
        label_x = max(vx + 2, min(vx + view_width - label_surface.get_width() - 2,
                                 x - label_surface.get_width() // 2))
        label_y = max(vy + 3, y - 49)
        surface.blit(label_surface, (label_x, label_y))
        pygame.draw.rect(surface, (55, 63, 78), (x - 25, max(vy + 24, y - 28), 50, 5))
        pygame.draw.rect(surface, color, (x - 25, max(vy + 24, y - 28),
                                         int(50 * player["health"] / MAX_HEALTH), 5))
        for index, (kind, seconds) in enumerate(effects):
            effect_y = min(y + 29, vy + view_height - 22 - (len(effects) - 1) * 20) + index * 20
            draw_text(surface, f'{ITEM_STYLES[kind][2]} · {seconds:.1f}s',
                      (max(vx, min(x - 65, vx + view_width - 170)), effect_y),
                      fonts["small"], ITEM_STYLES[kind][0])
    surface.set_clip(previous_clip)


def draw_dashboard(pygame, surface, network, fonts, scroll):
    pygame.draw.rect(surface, PANEL, (940, 90, 220, 560), border_radius=10)
    draw_text(surface, "전적 대시보드", (956, 106), fonts["body"])
    draw_text(surface, "캐릭터", (956, 150), fonts["small"], MUTED)
    for label, x in [("승", 1055), ("무", 1090), ("패", 1125)]:
        draw_text(surface, label, (x, 150), fonts["small"], MUTED)
    for index, record in enumerate(network.records[scroll : scroll + 12]):
        y = 182 + index * 31
        name = record["name"]
        while fonts["small"].size(name)[0] > 90:
            name = name[:-2] + "…"
        draw_text(surface, name, (956, y), fonts["small"])
        for key, x in [("wins", 1055), ("draws", 1090), ("losses", 1125)]:
            draw_text(surface, record[key], (x, y), fonts["small"])
    draw_text(surface, "서버 실행 중에만 보관", (956, 587), fonts["small"], MUTED)
    draw_text(surface, "휠로 전적 스크롤", (956, 613), fonts["small"], MUTED)


def draw_overlay(pygame, surface, state, own_id, fonts):
    if not state or state["phase"] == "playing":
        return
    rect = pygame.Rect(180, 285, 580, 150)
    pygame.draw.rect(surface, (12, 18, 29), rect, border_radius=12)
    pygame.draw.rect(surface, (66, 83, 107), rect, 1, border_radius=12)
    if state["phase"] == "waiting":
        title = "상대방을 기다리는 중"
        ready = sum(player["ready"] for player in state["players"])
        detail = f"접속 {len(state['players'])}/2 · UDP 준비 {ready}/2"
        hint = "첫 참가자가 상단에서 맵 선택 · 두 명 연결 시 자동 시작"
    else:
        result = state["result"]
        if result["winner_id"] is None:
            title = "무승부"
        elif result["winner_id"] == own_id:
            title = "승리!"
        else:
            title = "패배"
        reasons = {"knockout": "체력 소진", "simultaneous": "동시 사망",
                   "timeout": "제한 시간 종료", "disconnect": "상대 접속 종료"}
        detail = reasons.get(result["reason"], result["reason"])
        hint = f"상단에서 맵 변경 후 R 키로 재경기 · 동의 {len(state['rematch_votes'])}/2"
    for text, font, y in [(title, fonts["title"], 305), (detail, fonts["body"], 351),
                          (hint, fonts["small"], 394)]:
        image = font.render(text, True, TEXT)
        surface.blit(image, (rect.centerx - image.get_width() // 2, y))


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
            surface.fill(BACKGROUND)
            draw_text(surface, "1v1 ARENA", (20, 14), fonts["title"])
            draw_text(surface, f"{name}  |  {host}", (240, 22), fonts["body"], MUTED)
            if network.error:
                status = network.error + "  ·  ESC로 종료"
                color = COLORS[1]
            elif not network.state:
                status, color = "서버에 참가 요청 중…", MUTED
            else:
                state = network.state
                remaining = math.ceil(state["remaining"])
                status = f"ROUND {state['match_id']}  ·  {remaining // 60:02d}:{remaining % 60:02d}"
                if now - network.last_state_received > 1.0:
                    status += "  ·  상태 수신 지연"
                color = TEXT
            draw_text(surface, status, (20, 57), fonts["body"], color)
            if not network.error:
                draw_map_selector(pygame, surface, network.state, network.player_id, fonts)
            draw_arena(pygame, surface, network.state, network.player_id, fonts)
            draw_dashboard(pygame, surface, network, fonts, scroll)
            draw_overlay(pygame, surface, network.state, network.player_id, fonts)
            if network.state and network.state["phase"] == "playing":
                draw_text(surface, f'다음 아이템 {network.state["next_item_in"]:.1f}s',
                          (940, 660), fonts["small"], MUTED)
            draw_text(surface, "WASD / 방향키 이동   ·   마우스 조준   ·   왼쪽 버튼 발사   ·   R 재경기   ·   ESC 종료",
                      (20, 660), fonts["small"], MUTED)
            draw_text(surface, f"TCP 수신 {network.tcp_received}   |   UDP 송신 {network.udp_sent} / 수신 {network.udp_received}"
                      f"   |   오래된 UDP 무시 {network.udp_ignored}", (20, 688), fonts["small"], MUTED)
            pygame.display.flip()
            clock.tick(60)
    finally:
        network.close()
        pygame.quit()


def main(argv=None):
    parser = argparse.ArgumentParser(description="1v1 shooting game client")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--tcp-port", type=int, default=TCP_PORT)
    parser.add_argument("--name", default=f"Player-{secrets.token_hex(2)}")
    args = parser.parse_args(argv)
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    try:
        import pygame
    except ModuleNotFoundError:
        parser.exit(1, "pygame을 설치하세요: python -m pip install -r requirements.txt\n")
    try:
        network = ClientNetwork(args.host, args.name, args.tcp_port)
    except OSError as error:
        parser.exit(1, f"서버에 연결할 수 없습니다: {error}\n")
    run_client(pygame, network, args.name, args.host)


if __name__ == "__main__":
    main()
