import pygame
import math
from array import array
from random import randint

pygame.mixer.pre_init(44100, -16, 1, 512)
pygame.init()
screen = pygame.display.set_mode((800, 480))
pygame.display.set_caption("Bike Race Pro - Championship Edition")
clock = pygame.time.Clock()

font_title = pygame.font.SysFont("Arial", 46, bold=True)
font_big = pygame.font.SysFont("Arial", 26, bold=True)
font_hud = pygame.font.SysFont("Arial", 16, bold=True)
font_num = pygame.font.SysFont("Arial", 13, bold=True)

# --- Sound Generator ---
def make_tone(freq, duration_ms, volume=0.2, wave="sine"):
    sample_rate = 44100
    n_samples = int(sample_rate * duration_ms / 1000)
    buf = array("h", [0] * n_samples)
    amp = int(32767 * volume)
    for i in range(n_samples):
        t = i / sample_rate
        val = (2.0 * ((freq * t) % 1.0) - 1.0) if wave == "saw" else math.sin(2 * math.pi * freq * t)
        buf[i] = int(amp * val)
    return pygame.mixer.Sound(buffer=buf)

engine_sounds = [make_tone(65 + i * 28, 120, volume=0.14, wave="saw") for i in range(6)]
start_beep = make_tone(880, 180, volume=0.22, wave="sine")
click_snd = make_tone(600, 60, volume=0.15, wave="sine")
overheat_snd = make_tone(180, 300, volume=0.25, wave="saw")
win_notes = [make_tone(f, 130, volume=0.22, wave="sine") for f in (523, 659, 784, 1046)]

engine_channel = pygame.mixer.Channel(0)
sfx_channel = pygame.mixer.Channel(1)

# --- Game Settings & Maps ---
state = "MENU"   # MENU, SETTINGS, PLAYING
sound_enabled = True
difficulty = 2
DIFFS = {
    1: ("EASY", 4, 8, (80, 230, 120)),
    2: ("MEDIUM", 6, 10, (255, 200, 60)),
    3: ("HARD", 7, 11, (255, 80, 80)),
    4: ("VERY HARD", 8, 12, (255, 110, 30)),
    5: ("IMPOSSIBLE", 9, 13, (210, 70, 255)),
}

MAPS = [
    {
        "name": "ASPHALT TRACK",
        "road": (55, 58, 64),
        "line": (160, 165, 175),
        "border": (220, 50, 50),
        "prop": (85, 90, 100),
        "curvy": False,
    },
    {
        "name": "DESERT RALLY",
        "road": (194, 154, 107),
        "line": (235, 205, 160),
        "border": (160, 110, 60),
        "prop": (70, 145, 65),
        "curvy": False,
    },
    {
        "name": "NEON CYBER",
        "road": (24, 20, 48),
        "line": (0, 230, 255),
        "border": (220, 40, 210),
        "prop": (130, 50, 220),
        "curvy": False,
    },
    {
        "name": "DRAFT",
        "road": (42, 46, 54),
        "line": (255, 210, 50),
        "border": (255, 140, 0),
        "prop": (240, 70, 70),
        "curvy": True,
    },
]
selected_map_mode = 0

TRACK_LENGTH = 3400
TOTAL_ROUNDS = 4
POINTS_TABLE = [10, 7, 5, 4, 3, 2, 1, 0]

def get_curve_offset(world_x, is_curvy):
    if not is_curvy or world_x < 180 or world_x > TRACK_LENGTH - 180:
        return 0
    return int(math.sin((world_x - 180) * 0.011) * 34)

def play_sfx(snd):
    if sound_enabled:
        sfx_channel.play(snd)

def draw_button(rect, text, base_color, hover_color, mouse_pos):
    is_hover = rect.collidepoint(mouse_pos)
    col = hover_color if is_hover else base_color
    pygame.draw.rect(screen, col, rect, border_radius=12)
    pygame.draw.rect(screen, (255, 255, 255), rect, 2, border_radius=12)
    txt_surf = font_big.render(text, True, "white")
    screen.blit(txt_surf, txt_surf.get_rect(center=rect.center))
    return is_hover

def draw_bike(surface, x, y, color, num, is_player=False, speed=0.0, overheated=False):
    if x < -60 or x > 860:
        return
    if is_player and overheated:
        pygame.draw.circle(surface, (160, 160, 165), (x - 8, y + 8), 6)
        pygame.draw.circle(surface, (120, 120, 125), (x - 18, y + 5), 8)
    elif is_player and speed > 8.5:
        pygame.draw.polygon(surface, (255, 100, 20), [(x + 2, y + 6), (x - 28, y + 11), (x + 2, y + 16)])
        pygame.draw.polygon(surface, (255, 230, 60), [(x + 2, y + 8), (x - 16, y + 11), (x + 2, y + 14)])
    else:
        pygame.draw.line(surface, (180, 180, 180), (x - 18, y + 6), (x - 4, y + 6), 2)
        pygame.draw.line(surface, (140, 140, 140), (x - 24, y + 16), (x - 6, y + 16), 2)

    pygame.draw.rect(surface, (15, 15, 18), (x + 2, y + 5, 11, 12), border_radius=3)
    pygame.draw.rect(surface, (15, 15, 18), (x + 31, y + 5, 11, 12), border_radius=3)
    pygame.draw.rect(surface, color, (x + 7, y + 3, 28, 16), border_radius=6)
    pygame.draw.polygon(surface, color, [(x + 32, y + 4), (x + 43, y + 11), (x + 32, y + 18)])
    pygame.draw.circle(surface, "white", (x + 21, y + 11), 6)
    pygame.draw.rect(surface, (30, 30, 35), (x + 23, y + 8, 4, 6))

    label = "YOU" if is_player else str(num)
    num_txt = font_num.render(label, True, "black")
    surface.blit(num_txt, (x + (7 if is_player else 11), y + 4))

def start_round(round_num, reset_scores=False):
    play_sfx(start_beep)
    bikes = [[60.0, 132 + 37 * i, 0.0] for i in range(8)]
    scores = [0] * 8 if reset_scores else globals().get("scores", [0] * 8)
    return bikes, scores, None, [], pygame.time.get_ticks(), 0, 0.0, False

current_round = 1
bikes, scores, round_winner, finished_order, start_time, win_step, heat, overheated = start_round(1, True)
elapsed = 0.0
last_note_time = 0

# Buttons Layout
btn_start = pygame.Rect(250, 175, 300, 58)
btn_settings = pygame.Rect(250, 250, 300, 58)
btn_exit = pygame.Rect(250, 325, 300, 58)

btn_sound = pygame.Rect(190, 130, 420, 54)
btn_diff = pygame.Rect(190, 200, 420, 54)
btn_map = pygame.Rect(190, 270, 420, 54)
btn_back = pygame.Rect(190, 355, 420, 54)
btn_menu_hud = pygame.Rect(705, 58, 80, 26)

while True:
    now = pygame.time.get_ticks()
    mouse_pos = pygame.mouse.get_pos()

    for e in pygame.event.get():
        if e.type == pygame.QUIT:
            raise SystemExit

        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if state == "MENU":
                if btn_start.collidepoint(mouse_pos):
                    current_round = 1
                    bikes, scores, round_winner, finished_order, start_time, win_step, heat, overheated = start_round(1, True)
                    state = "PLAYING"
                elif btn_settings.collidepoint(mouse_pos):
                    play_sfx(click_snd)
                    state = "SETTINGS"
                elif btn_exit.collidepoint(mouse_pos):
                    raise SystemExit

            elif state == "SETTINGS":
                if btn_sound.collidepoint(mouse_pos):
                    sound_enabled = not sound_enabled
                    if not sound_enabled:
                        engine_channel.stop()
                    play_sfx(click_snd)
                elif btn_diff.collidepoint(mouse_pos):
                    difficulty = (difficulty % 5) + 1
                    play_sfx(click_snd)
                elif btn_map.collidepoint(mouse_pos):
                    selected_map_mode = (selected_map_mode + 1) % 5
                    play_sfx(click_snd)
                elif btn_back.collidepoint(mouse_pos):
                    play_sfx(click_snd)
                    state = "MENU"

            elif state == "PLAYING":
                if btn_menu_hud.collidepoint(mouse_pos):
                    engine_channel.stop()
                    play_sfx(click_snd)
                    state = "MENU"

        if e.type == pygame.KEYDOWN:
            if state == "PLAYING":
                if e.key == pygame.K_SPACE and round_winner is not None:
                    if current_round < TOTAL_ROUNDS:
                        current_round += 1
                        bikes, scores, round_winner, finished_order, start_time, win_step, heat, overheated = start_round(current_round, False)
                    else:
                        current_round = 1
                        bikes, scores, round_winner, finished_order, start_time, win_step, heat, overheated = start_round(1, True)
                if e.key == pygame.K_ESCAPE:
                    engine_channel.stop()
                    state = "MENU"

    # ==================== MENU SCREEN ====================
    if state == "MENU":
        screen.fill((30, 34, 42))
        pygame.draw.rect(screen, (45, 50, 60), (0, 125, 800, 290))
        title_surf = font_title.render("BIKE RACE PRO", True, (255, 215, 0))
        screen.blit(title_surf, title_surf.get_rect(center=(400, 75)))

        draw_button(btn_start, "START CHAMPIONSHIP", (40, 165, 95), (55, 200, 115), mouse_pos)
        draw_button(btn_settings, "SETTINGS", (50, 115, 195), (70, 145, 230), mouse_pos)
        draw_button(btn_exit, "EXIT", (185, 55, 55), (220, 75, 75), mouse_pos)

    # ==================== SETTINGS SCREEN ====================
    elif state == "SETTINGS":
        screen.fill((30, 34, 42))
        title_surf = font_title.render("SETTINGS", True, (100, 200, 255))
        screen.blit(title_surf, title_surf.get_rect(center=(400, 70)))

        sound_txt = "Sound: ON" if sound_enabled else "Sound: OFF"
        diff_txt = f"Difficulty: {DIFFS[difficulty][0]}"
        map_label = "AUTO (4 Maps)" if selected_map_mode == 0 else MAPS[selected_map_mode - 1]["name"]

        draw_button(btn_sound, sound_txt, (55, 145, 125), (75, 180, 155), mouse_pos)
        draw_button(btn_diff, diff_txt, (175, 120, 45), (210, 145, 60), mouse_pos)
        draw_button(btn_map, f"Map: {map_label}", (125, 75, 175), (155, 95, 210), mouse_pos)
        draw_button(btn_back, "BACK TO MENU", (140, 60, 60), (180, 80, 80), mouse_pos)

    # ==================== PLAYING SCREEN ====================
    elif state == "PLAYING":
        map_idx = (current_round - 1) % 4 if selected_map_mode == 0 else (selected_map_mode - 1)
        cur_map = MAPS[map_idx]
        is_curvy = cur_map["curvy"]

        cam_x = max(0, min(int(bikes[0][0]) - 160, TRACK_LENGTH - 720))

        screen.fill((28, 32, 38))

        step = 20
        first_wx = (cam_x // step) * step
        for wx in range(first_wx, cam_x + 840, step):
            sx = wx - cam_x
            dy = get_curve_offset(wx, is_curvy)
            road_top = 124 + dy
            road_h = 304

            pygame.draw.rect(screen, cur_map["road"], (sx, road_top, step + 1, road_h))

            b_col = cur_map["border"] if (wx // 40) % 2 == 0 else "white"
            pygame.draw.rect(screen, b_col, (sx, road_top - 7, step + 1, 7))
            pygame.draw.rect(screen, b_col, (sx, road_top + road_h, step + 1, 7))

            if (wx // 40) % 2 == 0 and 60 <= wx <= TRACK_LENGTH:
                for lane in range(1, 8):
                    ly = road_top + lane * 37
                    pygame.draw.line(screen, cur_map["line"], (sx, ly), (sx + step, ly), 2)

            if wx % 180 == 0 and 100 <= wx <= TRACK_LENGTH - 100:
                if map_idx == 1:
                    pygame.draw.rect(screen, cur_map["prop"], (sx, road_top + road_h + 10, 7, 14))
                elif map_idx == 2:
                    pygame.draw.circle(screen, (0, 255, 220), (sx, road_top + road_h + 14), 5)
                elif map_idx == 3:
                    pygame.draw.polygon(screen, (255, 215, 0), [(sx, road_top - 18), (sx + 12, road_top - 13), (sx, road_top - 8)])

        for y in range(124, 428, 16):
            c = "white" if (y // 16) % 2 == 0 else "black"
            if 50 - cam_x >= -20:
                pygame.draw.rect(screen, c, (50 - cam_x, y, 10, 16))
            fx = TRACK_LENGTH - cam_x
            if -20 <= fx <= 820:
                pygame.draw.rect(screen, c, (fx, y, 14, 16))

        diff_name, min_spd, max_spd, diff_color = DIFFS[difficulty]
        if round_winner is None:
            elapsed = (now - start_time) / 1000.0

            keys = pygame.key.get_pressed()
            if keys[pygame.K_RIGHT] and not overheated:
                bikes[0][2] = min(bikes[0][2] + 0.35, 12.5)
                heat = min(heat + 0.65, 100.0)
                if heat >= 100.0:
                    overheated = True
                    play_sfx(overheat_snd)
            else:
                bikes[0][2] *= 0.94
                heat = max(heat - 1.35, 0.0)
                if overheated and heat <= 20.0:
                    overheated = False

            bikes[0][0] += bikes[0][2]
            if bikes[0][0] + 43 >= TRACK_LENGTH and 0 not in finished_order:
                finished_order.append(0)

            for i in range(1, 8):
                bikes[i][0] += randint(min_spd, max_spd)
                if bikes[i][0] + 43 >= TRACK_LENGTH and i not in finished_order:
                    finished_order.append(i)

            if len(finished_order) > 0 and (0 in finished_order or len(finished_order) >= 3):
                remaining = sorted([i for i in range(8) if i not in finished_order], key=lambda idx: bikes[idx][0], reverse=True)
                full_rank = finished_order + remaining
                for pos, bike_idx in enumerate(full_rank):
                    scores[bike_idx] += POINTS_TABLE[pos]
                first_idx = full_rank[0]
                round_winner = "YOU (#1)" if first_idx == 0 else f"Bike #{first_idx + 1}"

            if sound_enabled:
                if overheated:
                    engine_channel.stop()
                else:
                    gear = min(int((bikes[0][2] / 12.5) * 5.99), 5)
                    if not engine_channel.get_busy():
                        engine_channel.play(engine_sounds[gear])
        else:
            engine_channel.stop()
            if sound_enabled and win_step < len(win_notes) and now - last_note_time > 120:
                sfx_channel.play(win_notes[win_step])
                win_step += 1
                last_note_time = now

        colors = [
            (235, 65, 65), (65, 165, 245), (65, 215, 115), (245, 205, 55),
            (245, 135, 55), (175, 85, 235), (55, 215, 225), (235, 85, 165),
        ]
        for i, b in enumerate(bikes):
            dy = get_curve_offset(b[0], is_curvy)
            draw_bike(screen, int(b[0]) - cam_x, b[1] + dy, colors[i], i + 1, is_player=(i == 0), speed=b[2], overheated=overheated)

        # ==================== Top HUD + Minimap ====================
        pygame.draw.rect(screen, (20, 23, 28), (0, 0, 800, 90))

        screen.blit(font_hud.render(f"ROUND {current_round}/{TOTAL_ROUNDS}", True, (255, 215, 0)), (15, 8))
        screen.blit(font_hud.render(f"MAP: {cur_map['name']}", True, (110, 210, 255)), (140, 8))
        screen.blit(font_hud.render(f"PTS: {scores[0]}", True, (80, 255, 140)), (365, 8))
        screen.blit(font_hud.render(f"LVL: {diff_name}", True, diff_color), (465, 8))
        screen.blit(font_hud.render(f"{elapsed:.1f}s", True, (220, 220, 220)), (720, 8))

        pygame.draw.rect(screen, (45, 50, 60), (15, 34, 770, 14), border_radius=4)
        for i, b in enumerate(bikes):
            dot_x = 18 + int(min(b[0] / TRACK_LENGTH, 1.0) * 760)
            dot_r = 5 if i == 0 else 3
            pygame.draw.circle(screen, colors[i], (dot_x, 41), dot_r)

        speed_ratio = min(bikes[0][2] / 12.5, 1.0)
        screen.blit(font_hud.render("SPEED:", True, (200, 200, 200)), (15, 60))
        pygame.draw.rect(screen, (50, 55, 65), (78, 62, 125, 16), border_radius=4)
        pygame.draw.rect(screen, (60, 220, 130), (78, 62, int(125 * speed_ratio), 16), border_radius=4)
        screen.blit(font_hud.render(f"{int(speed_ratio * 240)} km/h", True, (60, 220, 130)), (210, 60))

        heat_col = (255, 60, 60) if (heat > 75 or overheated) else (255, 185, 50)
        heat_label = "OVERHEAT!" if overheated else "HEAT:"
        screen.blit(font_hud.render(heat_label, True, heat_col), (305, 60))
        pygame.draw.rect(screen, (50, 55, 65), (395, 62, 135, 16), border_radius=4)
        pygame.draw.rect(screen, heat_col, (395, 62, int(135 * (heat / 100.0)), 16), border_radius=4)

        my_rank = sorted(range(8), key=lambda i: bikes[i][0], reverse=True).index(0) + 1
        screen.blit(font_hud.render(f"POS: #{my_rank}/8", True, (255, 215, 0)), (565, 60))

        m_col = (200, 70, 70) if btn_menu_hud.collidepoint(mouse_pos) else (150, 50, 50)
        pygame.draw.rect(screen, m_col, btn_menu_hud, border_radius=6)
        m_txt = font_hud.render("MENU", True, "white")
        screen.blit(m_txt, m_txt.get_rect(center=btn_menu_hud.center))

        # ==================== End of Round / Championship Banner ====================
        if round_winner is not None:
            banner = pygame.Surface((620, 120), pygame.SRCALPHA)
            banner.fill((0, 0, 0, 215))
            screen.blit(banner, (90, 210))

            if current_round < TOTAL_ROUNDS:
                t1 = font_big.render(f"Round {current_round} Winner: {round_winner}", True, "yellow")
                t2 = font_hud.render(f"Your Total Points: {scores[0]} pts  |  Press SPACE for Round {current_round + 1}", True, "white")
            else:
                champ_idx = max(range(8), key=lambda i: scores[i])
                champ_name = "YOU (#1)" if champ_idx == 0 else f"Bike #{champ_idx + 1}"
                t1 = font_big.render(f"CHAMPION: {champ_name} ({scores[champ_idx]} pts)!", True, (80, 255, 140))
                t2 = font_hud.render("Championship Finished! Press SPACE to Play Again", True, "yellow")

            screen.blit(t1, t1.get_rect(center=(400, 248)))
            screen.blit(t2, t2.get_rect(center=(400, 295)))

    pygame.display.flip()
    clock.tick(60)
