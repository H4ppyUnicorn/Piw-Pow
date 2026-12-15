import json
import math
import os
import random
import sys
import threading

import pygame

from lang import TEXTS, get_card_text
from playlist_data import SONGS, load_song_pair
from sprites import GameSprite, Player, draw_shadow_text
from upgrades import TIER_RANK, TIER_STYLES, UPGRADE_POOL, roll_draft_cards

if getattr(sys, "frozen", False):
    RESOURCE_DIR = sys._MEIPASS
    APP_DIR = os.path.dirname(sys.executable)
else:
    RESOURCE_DIR = os.path.dirname(os.path.abspath(__file__))
    APP_DIR = RESOURCE_DIR

IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
MOD_SUBFOLDERS = [
    "background",
    "ball",
    "bonus_ball_1",
    "bonus_ball_2",
    "paddle_left",
    "paddle_right",
    "popups",
]

MODS_DIR = os.path.join(APP_DIR, "mods")
for sub in MOD_SUBFOLDERS:
    os.makedirs(os.path.join(MODS_DIR, sub), exist_ok=True)


def get_mod_images(subfolder):
    folder = os.path.join(MODS_DIR, subfolder)
    if not os.path.exists(folder):
        return []
    return sorted(
        os.path.join(folder, f)
        for f in os.listdir(folder)
        if f.lower().endswith(IMAGE_EXTS)
    )


def resolve_sprite_path(mod_subfolder, default_rel_path):
    mod_imgs = get_mod_images(mod_subfolder)
    if mod_imgs:
        return mod_imgs[0]  # Берём первую найденную картинку любого имени
    return os.path.join(RESOURCE_DIR, default_rel_path)


pygame.display.set_caption("CRACK-POW")
icon_surf = pygame.image.load(os.path.join(RESOURCE_DIR, "sprites", "Balls.png"))
pygame.display.set_icon(icon_surf)
win_width = 700
win_height = 500
window = pygame.display.set_mode((win_width, win_height), pygame.SCALED)
bg_path = resolve_sprite_path("background", os.path.join("sprites", "pongreal.png"))
background = pygame.transform.scale(
    pygame.image.load(bg_path).convert(), (win_width, win_height)
)
pygame.mixer.init()


def load_sfx(filename):
    return pygame.mixer.Sound(os.path.join(RESOURCE_DIR, "sfx", filename))


def load_json(path, default):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, ValueError):
            pass
    return default


cas_insert = load_sfx("casins.ogg")
cas_eject = load_sfx("casej.ogg")
skip_sound = load_sfx("CRocket.ogg")
cas_insert.set_volume(0.3)
cas_eject.set_volume(0.3)
skip_sound.set_volume(0.3)

recent_songs = []
current_song_name = ""
music_state = "inserting"
ch_muffled = pygame.mixer.Channel(0)
ch_cassette = pygame.mixer.Channel(1)
pygame.mixer.set_reserved(2)
ch_cassette.play(cas_insert, maxtime=1000)
music_clarity = 0.0
max_music_vol = 0.05
vol_hud_until = 0
ssound = load_sfx("Rocket.ogg")
ssound.set_volume(0.2)
csound = load_sfx("Crit1.ogg")
csound.set_volume(0.2)
tscrit_sounds = [load_sfx(f"TSCrit{i}.ogg") for i in range(1, 7)]
for s in tscrit_sounds:
    s.set_volume(0.25)
max_speed_bounces = 0
display_volley = 0
volley_alpha = 0
best_max_volley = 0
dsound = load_sfx("Dash.ogg")
dsound.set_volume(0.2)
sad_sounds = [load_sfx(f"Sad{i}.ogg") for i in range(1, 4)]
yum_sounds = [load_sfx(f"Yum{i}.ogg") for i in range(1, 4)]
author_notes = [load_sfx(f"AuthorNote{i}.ogg") for i in range(1, 4)]
for s in author_notes:
    s.set_volume(0.35)
rsound = load_sfx("restart.ogg")
rsound.set_volume(0.2)
boo_sound = load_sfx("Boo.ogg")
cheer_sound = load_sfx("Cheer.ogg")
boo_sound.set_volume(0.25)
cheer_sound.set_volume(0.25)
r_hold_start = None
last_sad = None
last_yum = None
last_crit = None
for s in sad_sounds + yum_sounds:
    s.set_volume(0.3)
game = True
finish = False
clock = pygame.time.Clock()
FPS = 90
pygame.font.init()
font = pygame.font.SysFont("arial", 28, bold=True)
small_font = pygame.font.SysFont("arial", 18, bold=True)
title_font = pygame.font.SysFont("arial", 46, bold=True)
Pscore1 = 0

Pong1 = Player(
    resolve_sprite_path("paddle_left", os.path.join("sprites", "rocketaL.png")),
    0,
    180,
    80,
    150,
    4,
    net_offset=22,
)
Pong2 = Player(
    resolve_sprite_path("paddle_right", os.path.join("sprites", "rocketaR.png")),
    win_width - 80,
    180,
    80,
    150,
    3,
    net_offset=-2,
)
BallsInYoJaws = GameSprite(
    resolve_sprite_path("ball", os.path.join("sprites", "Balls.png")),
    250,
    200,
    40,
    40,
    30,
)

dx = 3
dy = 3

particles = []
ball_trail = []


def spawn_crit_particles(x, y):
    for _ in range(25):
        particles.append(
            {
                "x": x,
                "y": y,
                "vx": random.uniform(-6, 6),
                "vy": random.uniform(-6, 6),
                "size": random.randint(4, 8),
                "color": random.choice(
                    [(255, 255, 255), (255, 220, 50), (255, 140, 0)]
                ),
            }
        )


menu = True
paused = False
show_controls = False
show_gallery = False
gallery_index = 0
gallery_tab = "base"


def maybe_play_author_note(chance=50):
    if random.randint(1, chance) == 1:
        note = random.choices(author_notes, weights=[10, 10, 2], k=1)[0]
        note.play()


def get_active_gallery_list():
    if gallery_tab == "mods" and mod_list:
        return mod_list
    return builtin_list


def mark_current_popup_seen():
    active_list = get_active_gallery_list()
    if active_list:
        save_key = active_list[gallery_index][0]
        if save_key in new_popups:
            new_popups.discard(save_key)
            save_popups()


def get_swing_dy(paddle_vy, is_dashing=False):
    if is_dashing and paddle_vy == 0:
        return random.choice([-1, 0, 1])
    elif paddle_vy < 0:
        return random.choice([-6, -5, -4, -3, -2])
    elif paddle_vy > 0:
        return random.choice([2, 3, 4, 5, 6])
    else:
        return random.choice([-5, -4, -3, -2, 2, 3, 4, 5])


def reset_to_menu():
    global \
        show_controls, \
        Pscore1, \
        lives, \
        finish, \
        paused, \
        drafting, \
        menu, \
        dx, \
        dy, \
        r_hold_start, \
        max_speed_bounces, \
        display_volley, \
        volley_alpha, \
        best_max_volley, \
        crit_magnet_pull, \
        shield_charges, \
        next_draft_score, \
        build_page, \
        picked_card_idx, \
        pick_anim_until, \
        new_high_score, \
        new_best_volley
    global crit_height, dash_cd_ms, dash_bonus_mult, bot_react_x
    Pscore1 = 0
    lives = 10
    next_draft_score = 3
    build_page = 0
    finish = False
    paused = False
    drafting = False
    menu = True
    r_hold_start = None
    new_high_score = False
    new_best_volley = False
    crit_height = 80
    dash_cd_ms = 1200
    dash_bonus_mult = 0.10
    bot_react_x = win_width // 2
    Pong1.base_speed = 4
    Pong2.base_speed = 3
    Pong1.rect.y = 180
    Pong2.rect.y = 180
    BallsInYoJaws.rect.center = (win_width // 2, win_height // 2)
    ball_trail.clear()
    particles.clear()
    dx = random.choice([-3, 3])
    dy = random.choice([-4, -3, -2, 2, 3, 4])
    Pong1.dash_cooldown_until = 0
    collected_upgrades.clear()
    crit_magnet_pull = 0.0
    shield_charges = 0
    bonus_balls.clear()
    max_speed_bounces = 0
    display_volley = 0
    volley_alpha = 0
    best_max_volley = 0
    show_controls = False
    picked_card_idx = -1
    pick_anim_until = 0


SEEN_FILE = os.path.join(APP_DIR, "seen_popups.json")
raw_popups = load_json(SEEN_FILE, {"seen": [], "new": []})
if isinstance(raw_popups, dict):
    seen_popups = set(raw_popups.get("seen", []))
    new_popups = set(raw_popups.get("new", []))
else:
    seen_popups = set(raw_popups)
    new_popups = set()


def save_popups():
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(
            {"seen": list(seen_popups), "new": list(new_popups)},
            f,
            indent=2,
        )


builtin_popups_dir = os.path.join(RESOURCE_DIR, "popups")
builtin_list = (
    [
        (f, os.path.join(builtin_popups_dir, f), f)
        for f in sorted(os.listdir(builtin_popups_dir))
        if f.lower().endswith(IMAGE_EXTS)
    ]
    if os.path.exists(builtin_popups_dir)
    else []
)

mod_list = [
    (f"mod:{os.path.basename(p)}", p, f"[MOD] {os.path.basename(p)}")
    for p in get_mod_images("popups")
]

# Каждый элемент: (save_key, full_path, display_name)
popup_entries = builtin_list + mod_list
popup_cache = {}


def get_popup_surface(full_path):
    if full_path not in popup_cache:
        img = pygame.image.load(full_path).convert_alpha()
        w, h = img.get_size()
        ratio = min(420 / w, 320 / h)
        new_size = (int(w * ratio), int(h * ratio))
        popup_cache[full_path] = pygame.transform.scale(img, new_size)
    return popup_cache[full_path]


active_popup = None
popup_start = 0
last_popup_name = None
active_popup_is_new = False

SONGS_FILE = os.path.join(APP_DIR, "seen_songs.json")
seen_songs = set(load_json(SONGS_FILE, []))


def save_seen_songs():
    with open(SONGS_FILE, "w", encoding="utf-8") as f:
        json.dump(list(seen_songs), f, indent=2)


flush_sound = load_sfx("flush.ogg")
flush_sound.set_volume(0.3)

n_hold_start = None
flush_playing = False
last_song_idx = None

SCORES_FILE = os.path.join(APP_DIR, "highscores.json")
records_data = load_json(
    SCORES_FILE, {"high_score": 0, "best_volley": 0, "best_build": []}
)


def save_records():
    with open(SCORES_FILE, "w", encoding="utf-8") as f:
        json.dump(records_data, f, indent=2)


show_records = False
new_high_score = False
new_best_volley = False

CONTROLS_FILE = os.path.join(APP_DIR, "controls.json")
DEFAULT_CONTROLS = {
    "up": pygame.K_w,
    "down": pygame.K_s,
    "dash": pygame.K_LSHIFT,
    "skip": pygame.K_n,
    "vol_down": pygame.K_q,
    "vol_up": pygame.K_e,
}

loaded_controls = load_json(CONTROLS_FILE, {})
controls = DEFAULT_CONTROLS.copy()
if isinstance(loaded_controls, dict):
    for k in DEFAULT_CONTROLS:
        if k in loaded_controls:
            controls[k] = loaded_controls[k]


def save_controls():
    with open(CONTROLS_FILE, "w", encoding="utf-8") as f:
        json.dump(controls, f, indent=2)


rebinding_action = None

SETTINGS_FILE = os.path.join(APP_DIR, "settings.json")
loaded_settings = load_json(SETTINGS_FILE, {})
current_lang = (
    loaded_settings.get("lang", "en") if isinstance(loaded_settings, dict) else "en"
)
streamer_mode = (
    loaded_settings.get("streamer_mode", False)
    if isinstance(loaded_settings, dict)
    else False
)


def save_settings():
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(
            {"lang": current_lang, "streamer_mode": streamer_mode},
            f,
            indent=2,
        )


show_lang = False

lives = 10
next_draft_score = 3
drafting = False
draft_choices = []
picked_card_idx = -1
pick_anim_until = 0

crit_height = 80
dash_cd_ms = 1200
dash_bonus_mult = 0.10
crit_magnet_pull = 0.0
shield_charges = 0

bonus_balls = []

bot_react_x = win_width // 2

collected_upgrades = {}

build_page = 0


def check_and_trigger_draft():
    global next_draft_score, draft_choices, drafting
    if Pscore1 >= next_draft_score:
        next_draft_score += 3
        available_cards = [
            c
            for c in UPGRADE_POOL
            if not (c["id"] == "crit_zone" and crit_height >= 140)
            and not (c["id"] == "dash_cd" and dash_cd_ms <= 400)
            and not (c["id"] == "bot_nerf" and bot_react_x >= win_width - 230)
            and not (c["id"] == "crit_magnet" and crit_magnet_pull > 0)
        ]
        draft_choices = roll_draft_cards(available_cards, 3)
        drafting = True


def apply_upgrade(card):
    global lives, crit_height, dash_cd_ms, dash_bonus_mult, bot_react_x
    global crit_magnet_pull, shield_charges

    card_id = card["id"]
    val = card["val"]
    tier = card["tier"]

    key = (card_id, val, tier)
    collected_upgrades[key] = collected_upgrades.get(key, 0) + 1

    if card_id == "crit_zone":
        crit_height = min(140, crit_height + val)
    elif card_id == "dash_cd":
        dash_cd_ms = max(400, dash_cd_ms - val)
    elif card_id == "dash_pow":
        dash_bonus_mult += val
    elif card_id == "spd_up":
        Pong1.base_speed += val
    elif card_id == "heal":
        lives = min(10, lives + val)
    elif card_id == "bot_nerf":
        bot_react_x = min(win_width - 230, bot_react_x + val)
    elif card_id == "double_ball":
        score_rew = val
        life_rew = 1 if val == 2 else (2 if val == 3 else 3)
        if len(bonus_balls) >= 1:
            sprite_path = resolve_sprite_path(
                "bonus_ball_2", os.path.join("sprites", "BonusBall2.png")
            )
        else:
            sprite_path = resolve_sprite_path(
                "bonus_ball_1", os.path.join("sprites", "BonusBall.png")
            )
        new_ball = GameSprite(
            sprite_path, win_width // 2 - 19, win_height // 2 - 19, 38, 38, 30
        )

        bonus_balls.append(
            {
                "sprite": new_ball,
                "dx": random.choice([-4, 4]),
                "dy": random.choice([-4, -3, 3, 4]),
                "score_reward": score_rew,
                "life_reward": life_rew,
            }
        )
    elif card_id == "crit_magnet":
        crit_magnet_pull += val
    elif card_id == "shield":
        shield_charges += val

    Pong2.base_speed += 0.15


def draw_upgrade_list(y_start=120, show_box=True):
    global build_page
    t = TEXTS[current_lang]
    items = sorted(
        collected_upgrades.items(),
        key=lambda x: TIER_RANK[x[0][2]],
        reverse=True,
    )

    per_page = 6
    total_pages = max(1, (len(items) + per_page - 1) // per_page)
    build_page = max(0, min(build_page, total_pages - 1))

    if show_box:
        box = pygame.Surface((420, 290), pygame.SRCALPHA)
        box.fill((0, 0, 0, 235))
        box_rect = box.get_rect(center=(win_width // 2, y_start + 125))
        window.blit(box, box_rect)
        pygame.draw.rect(window, (255, 215, 0), box_rect, 2)

    header = (
        t["build_page"].format(page=build_page + 1, total=total_pages)
        if total_pages > 1
        else t["build_title"]
    )
    draw_shadow_text(
        window, header, font, (255, 215, 0), (100, 80, 0), (win_width // 2, y_start)
    )

    if not items:
        draw_shadow_text(
            window,
            t["no_upgrades"],
            small_font,
            (180, 180, 180),
            (50, 50, 50),
            (win_width // 2, y_start + 45),
        )
        return

    page_items = items[build_page * per_page : (build_page + 1) * per_page]
    for idx, ((cid, cval, tier), count) in enumerate(page_items):
        style = TIER_STYLES[tier]
        c_title, _ = get_card_text(current_lang, cid, cval)
        tier_label = t["tiers"][tier]
        line = f"{c_title}  x{count}  [{tier_label}]"
        draw_shadow_text(
            window,
            line,
            small_font,
            style["color"],
            style["shadow"],
            (win_width // 2, y_start + 40 + idx * 28),
        )

    if total_pages > 1:
        draw_shadow_text(
            window,
            t["flip_page"],
            small_font,
            (180, 220, 255),
            (40, 60, 80),
            (win_width // 2, y_start + 40 + per_page * 28 + 8),
            offset=1,
        )


preloaded_track = None
is_loading_song = False


def preload_song_worker(pick_idx):
    global preloaded_track, is_loading_song
    clear_path, muf_snd, title = load_song_pair(pick_idx)
    preloaded_track = (pick_idx, clear_path, muf_snd, title)
    is_loading_song = False


def start_next_song_preload():
    global is_loading_song, preloaded_track  # noqa: PLW0602
    if is_loading_song or preloaded_track is not None:
        return
    pool = (
        [i for i in range(len(SONGS)) if i != last_song_idx] if len(SONGS) > 1 else [0]
    )
    weights = [10 if SONGS[i][1] not in seen_songs else 1 for i in pool]
    pick = random.choices(pool, weights=weights, k=1)[0]
    is_loading_song = True
    threading.Thread(target=preload_song_worker, args=(pick,), daemon=True).start()


start_next_song_preload()
maybe_play_author_note(chance=25)
np_scroll_start = 0
last_np_text = ""

while game:
    if music_state == "inserting":
        if preloaded_track is None and not is_loading_song:
            start_next_song_preload()
        elif not ch_cassette.get_busy() and preloaded_track is not None:
            pick, clear_path, muf_snd, current_song_name = preloaded_track
            preloaded_track = None
            last_song_idx = pick

            seen_songs.add(current_song_name)
            all_titles = {track[1] for track in SONGS}
            if all_titles.issubset(seen_songs):
                seen_songs.clear()
                seen_songs.add(current_song_name)
            save_seen_songs()

            pygame.mixer.music.load(clear_path)
            pygame.mixer.music.play(loops=0)
            ch_muffled.play(muf_snd, loops=0)
            music_state = "playing"

    elif music_state == "playing":
        if not pygame.mixer.music.get_busy():
            current_song_name = ""
            ch_cassette.play(cas_eject, maxtime=1000)
            music_state = "ejecting"
            start_next_song_preload()

    elif music_state == "ejecting":
        if not ch_cassette.get_busy():
            ch_cassette.play(cas_insert, maxtime=1000)
            music_state = "inserting"
    elif music_state == "skipping" and not ch_cassette.get_busy():
        ch_cassette.play(cas_eject, maxtime=1000)
        music_state = "ejecting"

    target_clarity = (
        1.0 if (not menu and not finish and not paused and not drafting) else 0.0
    )

    step = 1.0 / FPS
    if music_clarity < target_clarity:
        music_clarity = min(1.0, music_clarity + step)
    elif music_clarity > target_clarity:
        music_clarity = max(0.0, music_clarity - step)

    if streamer_mode:
        pygame.mixer.music.set_volume(0.0)
        ch_muffled.set_volume(0.0)
    else:
        pygame.mixer.music.set_volume(max_music_vol * music_clarity)
        ch_muffled.set_volume((max_music_vol * 1.4) * (1.0 - music_clarity))

    for e in pygame.event.get():
        if e.type == pygame.QUIT:
            game = False
        if e.type == pygame.KEYUP:
            if e.key == pygame.K_F11 or (
                e.key == pygame.K_RETURN and (pygame.key.get_mods() & pygame.KMOD_ALT)
            ):
                pygame.display.toggle_fullscreen()
                continue

            if show_controls and rebinding_action is not None:
                if e.key != pygame.K_ESCAPE:
                    controls[rebinding_action] = e.key
                    save_controls()
                rebinding_action = None
                continue

            if e.key == controls["skip"] and music_state == "playing":
                if (
                    n_hold_start is not None
                    and (pygame.time.get_ticks() - n_hold_start) < 350
                ):
                    pygame.mixer.music.stop()
                    ch_muffled.stop()
                    current_song_name = ""
                    ch_cassette.play(skip_sound, maxtime=1000)
                    music_state = "skipping"
                n_hold_start = None

            if menu:
                if (
                    e.key == pygame.K_c
                    and not show_gallery
                    and not show_records
                    and not show_lang
                ):
                    show_controls = not show_controls
                    rebinding_action = None
                elif (
                    e.key == pygame.K_m
                    and not show_controls
                    and not show_gallery
                    and not show_records
                    and not show_lang
                ):
                    streamer_mode = not streamer_mode
                    save_settings()

                elif show_controls:
                    bind_map = {
                        pygame.K_1: "up",
                        pygame.K_2: "down",
                        pygame.K_3: "dash",
                        pygame.K_4: "skip",
                        pygame.K_5: "vol_down",
                        pygame.K_6: "vol_up",
                    }
                    if e.key in bind_map:
                        rebinding_action = bind_map[e.key]
                    elif e.key == pygame.K_0:
                        controls = DEFAULT_CONTROLS.copy()
                        save_controls()
                    elif e.key == pygame.K_ESCAPE:
                        show_controls = False
                elif (
                    e.key == pygame.K_g
                    and not show_controls
                    and not show_records
                    and not show_lang
                ):
                    if show_gallery:
                        mark_current_popup_seen()
                    show_gallery = not show_gallery
                    gallery_index = 0
                    gallery_tab = "base"
                elif (
                    e.key == pygame.K_h
                    and not show_controls
                    and not show_gallery
                    and not show_lang
                ):
                    show_records = not show_records
                elif (
                    e.key == pygame.K_l
                    and not show_controls
                    and not show_gallery
                    and not show_records
                ):
                    show_lang = not show_lang
                elif show_lang:
                    if e.key == pygame.K_1:
                        current_lang = "en"
                        save_settings()
                        show_lang = False
                    elif e.key == pygame.K_2:
                        current_lang = "ru"
                        save_settings()
                        show_lang = False
                    elif e.key == pygame.K_ESCAPE:
                        show_lang = False
                elif (show_gallery or show_records) and e.key == pygame.K_ESCAPE:
                    if show_gallery:
                        mark_current_popup_seen()
                    show_gallery = False
                    show_records = False
                elif show_gallery:
                    if mod_list and e.key in (pygame.K_z, pygame.K_x, pygame.K_TAB):
                        mark_current_popup_seen()
                        gallery_tab = "mods" if gallery_tab == "base" else "base"
                        gallery_index = 0

                    active_list = get_active_gallery_list()
                    if active_list:
                        if e.key in (pygame.K_LEFT, pygame.K_a):
                            mark_current_popup_seen()
                            gallery_index = (gallery_index - 1) % len(active_list)
                        elif e.key in (pygame.K_RIGHT, pygame.K_d):
                            mark_current_popup_seen()
                            gallery_index = (gallery_index + 1) % len(active_list)
                        elif e.key in (pygame.K_DOWN, pygame.K_s) and new_popups:
                            mark_current_popup_seen()
                            for step in range(1, len(active_list) + 1):
                                cand = (gallery_index - step) % len(active_list)
                                if active_list[cand][0] in new_popups:
                                    gallery_index = cand
                                    break
                        elif e.key in (pygame.K_UP, pygame.K_w) and new_popups:
                            mark_current_popup_seen()
                            for step in range(1, len(active_list) + 1):
                                cand = (gallery_index + step) % len(active_list)
                                if active_list[cand][0] in new_popups:
                                    gallery_index = cand
                                    break

                elif (
                    not show_controls
                    and not show_gallery
                    and not show_records
                    and not show_lang
                    and e.key in (pygame.K_SPACE, pygame.K_RETURN)
                ):
                    menu = False

            elif drafting:
                if picked_card_idx == -1:
                    if e.key == pygame.K_1 and len(draft_choices) >= 1:
                        apply_upgrade(draft_choices[0])
                        picked_card_idx = 0
                        pick_anim_until = pygame.time.get_ticks() + 450
                        ssound.play()
                    elif e.key == pygame.K_2 and len(draft_choices) >= 2:
                        apply_upgrade(draft_choices[1])
                        picked_card_idx = 1
                        pick_anim_until = pygame.time.get_ticks() + 450
                        ssound.play()
                    elif e.key == pygame.K_3 and len(draft_choices) >= 3:
                        apply_upgrade(draft_choices[2])
                        picked_card_idx = 2
                        pick_anim_until = pygame.time.get_ticks() + 450
                        ssound.play()

            elif not finish:
                if e.key == pygame.K_SPACE:
                    paused = not paused
                elif not paused and e.key == controls["dash"]:
                    Pong1.trigger_dash(dash_cd_ms, dsound)
                elif pygame.key.get_pressed()[pygame.K_TAB]:
                    if e.key in (pygame.K_LEFT, pygame.K_a):
                        build_page -= 1
                    elif e.key in (pygame.K_RIGHT, pygame.K_d):
                        build_page += 1
            else:
                if e.key in (pygame.K_LEFT, pygame.K_a):
                    build_page -= 1
                elif e.key in (pygame.K_RIGHT, pygame.K_d):
                    build_page += 1
                elif e.key in (pygame.K_SPACE, pygame.K_RETURN):
                    reset_to_menu()

    t = TEXTS[current_lang]

    if menu:
        window.blit(background, (0, 0))
        Pong1.reset(window, crit_h=crit_height)
        Pong2.reset(window)

        base_total = len(builtin_list)
        base_unlocked = sum(1 for entry in builtin_list if entry[0] in seen_popups)

        mod_total = len(mod_list)
        mod_unlocked = sum(1 for entry in mod_list if entry[0] in seen_popups)

        if show_gallery:
            overlay = pygame.Surface((560, 410), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 205))
            overlay_rect = overlay.get_rect(center=(win_width // 2, win_height // 2))
            window.blit(overlay, overlay_rect)
            pygame.draw.rect(window, (255, 215, 0), overlay_rect, 2)

            active_list = get_active_gallery_list()
            tab_total = len(active_list)
            tab_unlocked = sum(1 for entry in active_list if entry[0] in seen_popups)

            draw_shadow_text(
                window,
                t["gallery_title"].format(unlocked=tab_unlocked, total=tab_total),
                font,
                (255, 215, 0),
                (120, 90, 0),
                (win_width // 2, 72),
            )

            if mod_total > 0:
                tab_name = t["tab_mods"] if gallery_tab == "mods" else t["tab_base"]
                tab_color = (0, 255, 255) if gallery_tab == "mods" else (255, 215, 130)
                draw_shadow_text(
                    window,
                    t["gallery_tabs"].format(current=tab_name),
                    small_font,
                    tab_color,
                    (30, 50, 70),
                    (win_width // 2, 100),
                    offset=1,
                )

            if tab_total > 0:
                save_key, full_path, display_name = active_list[gallery_index]
                is_unlocked = save_key in seen_popups

                if is_unlocked:
                    surf = get_popup_surface(full_path)
                    img_rect = surf.get_rect(center=(win_width // 2, 255))
                    window.blit(surf, img_rect)
                    if save_key in new_popups:
                        draw_shadow_text(
                            window,
                            t["gallery_new_badge"],
                            font,
                            (100, 255, 100),
                            (15, 80, 15),
                            (win_width // 2, 124 if mod_total > 0 else 108),
                        )
                    label = f"#{gallery_index + 1}: {display_name}"
                    label_color = (255, 255, 255)
                else:
                    lock_box = pygame.Surface((260, 200), pygame.SRCALPHA)
                    lock_box.fill((40, 40, 50, 180))
                    lock_rect = lock_box.get_rect(center=(win_width // 2, 248))
                    window.blit(lock_box, lock_rect)
                    pygame.draw.rect(window, (120, 120, 140), lock_rect, 2)
                    draw_shadow_text(
                        window,
                        "???",
                        title_font,
                        (150, 150, 170),
                        (30, 30, 40),
                        (win_width // 2, 248),
                    )
                    label = t["gallery_locked"].format(num=gallery_index + 1)
                    label_color = (160, 160, 160)

                draw_shadow_text(
                    window,
                    label,
                    small_font,
                    label_color,
                    (40, 40, 40),
                    (win_width // 2, 415),
                )
            else:
                draw_shadow_text(
                    window,
                    t["gallery_empty"],
                    small_font,
                    (200, 200, 200),
                    (50, 50, 50),
                    (win_width // 2, 245),
                )

            tab_new_count = sum(1 for entry in active_list if entry[0] in new_popups)
            nav_text = (
                t["gallery_nav_new"].format(count=tab_new_count)
                if tab_new_count > 0
                else t["gallery_nav"]
            )

            draw_shadow_text(
                window,
                nav_text,
                small_font,
                (180, 220, 255),
                (40, 60, 80),
                (win_width // 2, 442),
            )

        elif show_controls:
            overlay = pygame.Surface((560, 370), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 200))
            overlay_rect = overlay.get_rect(center=(win_width // 2, win_height // 2))
            window.blit(overlay, overlay_rect)
            pygame.draw.rect(window, (255, 215, 0), overlay_rect, 2)

            draw_shadow_text(
                window,
                t["ctrl_title"],
                font,
                (255, 215, 0),
                (120, 90, 0),
                (win_width // 2, 100),
            )

            bind_rows = [
                ("1", "up", t["ctrl_up"]),
                ("2", "down", t["ctrl_down"]),
                ("3", "dash", t["ctrl_dash"]),
                ("4", "skip", t["ctrl_skip"]),
                ("5", "vol_down", t["ctrl_vdown"]),
                ("6", "vol_up", t["ctrl_vup"]),
            ]

            for i, (num, action_key, label) in enumerate(bind_rows):
                if rebinding_action == action_key:
                    key_str = t["ctrl_press"]
                    row_color = (0, 255, 255)
                else:
                    key_str = pygame.key.name(controls[action_key]).upper()
                    row_color = (255, 255, 255)

                draw_shadow_text(
                    window,
                    f"[{num}] {label}:  {key_str}",
                    small_font,
                    row_color,
                    (50, 50, 50),
                    (win_width // 2, 145 + i * 28),
                )

            draw_shadow_text(
                window,
                t["ctrl_fixed"],
                small_font,
                (180, 180, 180),
                (40, 40, 40),
                (win_width // 2, 335),
            )
            draw_shadow_text(
                window,
                t["ctrl_footer"],
                small_font,
                (180, 220, 255),
                (40, 60, 80),
                (win_width // 2, 375),
            )

        elif show_records:
            overlay = pygame.Surface((500, 380), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 200))
            overlay_rect = overlay.get_rect(center=(win_width // 2, win_height // 2))
            window.blit(overlay, overlay_rect)
            pygame.draw.rect(window, (255, 215, 0), overlay_rect, 2)

            draw_shadow_text(
                window,
                t["records_title"],
                font,
                (255, 215, 0),
                (120, 90, 0),
                (win_width // 2, 95),
            )
            draw_shadow_text(
                window,
                t["rec_score"].format(score=records_data.get("high_score", 0)),
                font,
                (100, 255, 100),
                (20, 80, 20),
                (win_width // 2, 140),
            )
            draw_shadow_text(
                window,
                t["rec_volley"].format(volley=records_data.get("best_volley", 0)),
                font,
                (0, 255, 255),
                (0, 80, 90),
                (win_width // 2, 178),
            )

            draw_shadow_text(
                window,
                t["rec_build"],
                small_font,
                (255, 215, 0),
                (90, 70, 0),
                (win_width // 2, 222),
            )

            best_build = records_data.get("best_build", [])
            if not best_build:
                draw_shadow_text(
                    window,
                    t["rec_empty"],
                    small_font,
                    (180, 180, 180),
                    (50, 50, 50),
                    (win_width // 2, 260),
                )
            else:
                for idx, item in enumerate(best_build[:5]):
                    style = TIER_STYLES[item["tier"]]
                    tier_label = t["tiers"][item["tier"]]
                    if "id" in item:
                        c_title, _ = get_card_text(
                            current_lang, item["id"], item["val"]
                        )
                    else:
                        c_title = item.get("title", "UPGRADE")
                    line = f"{c_title}  x{item['count']}  [{tier_label}]"
                    draw_shadow_text(
                        window,
                        line,
                        small_font,
                        style["color"],
                        style["shadow"],
                        (win_width // 2, 252 + idx * 25),
                    )

            draw_shadow_text(
                window,
                t["rec_close"],
                small_font,
                (180, 220, 255),
                (40, 60, 80),
                (win_width // 2, 405),
            )

        elif show_lang:
            overlay = pygame.Surface((420, 210), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 205))
            overlay_rect = overlay.get_rect(center=(win_width // 2, win_height // 2))
            window.blit(overlay, overlay_rect)
            pygame.draw.rect(window, (255, 215, 0), overlay_rect, 2)

            draw_shadow_text(
                window,
                t["lang_title"],
                font,
                (255, 215, 0),
                (120, 90, 0),
                (win_width // 2, 185),
            )

            c1 = (100, 255, 100) if current_lang == "en" else (255, 255, 255)
            c2 = (100, 255, 100) if current_lang == "ru" else (255, 255, 255)
            draw_shadow_text(
                window,
                t["lang_opt1"],
                small_font,
                c1,
                (40, 40, 40),
                (win_width // 2, 235),
            )
            draw_shadow_text(
                window,
                t["lang_opt2"],
                small_font,
                c2,
                (40, 40, 40),
                (win_width // 2, 268),
            )
            draw_shadow_text(
                window,
                t["lang_close"],
                small_font,
                (180, 220, 255),
                (40, 60, 80),
                (win_width // 2, 315),
            )

        else:
            overlay = pygame.Surface((490, 275), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 175))
            overlay_rect = overlay.get_rect(center=(win_width // 2, win_height // 2))
            window.blit(overlay, overlay_rect)
            pygame.draw.rect(window, (255, 215, 0), overlay_rect, 2)

            draw_shadow_text(
                window,
                "CRACK-POW",
                title_font,
                (255, 215, 0),
                (130, 100, 0),
                (win_width // 2, 165),
            )
            draw_shadow_text(
                window,
                t["start"],
                font,
                (255, 255, 255),
                (100, 100, 100),
                (win_width // 2, 215),
            )
            draw_shadow_text(
                window,
                t["controls_btn"],
                small_font,
                (180, 220, 255),
                (40, 60, 80),
                (win_width // 2, 258),
            )

            if mod_total > 0:
                gallery_label = t["gallery_btn_mods"].format(
                    unlocked=base_unlocked,
                    total=base_total,
                    m_unlocked=mod_unlocked,
                    m_total=mod_total,
                )
            else:
                gallery_label = t["gallery_btn"].format(
                    unlocked=base_unlocked,
                    total=base_total,
                )

            if new_popups:
                gallery_label += t["gallery_new_suffix"].format(count=len(new_popups))

            draw_shadow_text(
                window,
                gallery_label,
                small_font,
                (100, 255, 100) if new_popups else (255, 215, 130),
                (20, 60, 20) if new_popups else (60, 45, 20),
                (win_width // 2, 286),
            )
            draw_shadow_text(
                window,
                t["records_btn"].format(best=records_data.get("high_score", 0)),
                small_font,
                (130, 255, 150),
                (30, 70, 35),
                (win_width // 2, 314),
            )
            draw_shadow_text(
                window,
                t["lang_btn"],
                small_font,
                (255, 180, 255),
                (70, 30, 70),
                (win_width // 2, 342),
            )
            st_state = t["state_on"] if streamer_mode else t["state_off"]
            draw_shadow_text(
                window,
                t["streamer_btn"].format(state=st_state),
                small_font,
                (100, 255, 255) if streamer_mode else (180, 180, 180),
                (20, 60, 60) if streamer_mode else (45, 45, 45),
                (win_width // 2, 370),
            )

    elif paused:
        window.blit(background, (0, 0))
        Pong1.reset(window, crit_h=crit_height)
        Pong2.reset(window)
        BallsInYoJaws.reset(window)

        overlay = pygame.Surface((win_width, win_height), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 120))
        window.blit(overlay, (0, 0))

        draw_shadow_text(
            window,
            t["paused_title"],
            title_font,
            (255, 215, 0),
            (130, 100, 0),
            (win_width // 2, win_height // 2 - 20),
        )
        draw_shadow_text(
            window,
            t["paused_sub"],
            font,
            (255, 255, 255),
            (100, 100, 100),
            (win_width // 2, win_height // 2 + 25),
        )

    elif drafting:
        if picked_card_idx != -1 and pygame.time.get_ticks() >= pick_anim_until:
            drafting = False
            picked_card_idx = -1

        window.blit(background, (0, 0))
        Pong1.reset(window, crit_h=crit_height)
        Pong2.reset(window)

        overlay = pygame.Surface((win_width, win_height), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 175))
        window.blit(overlay, (0, 0))

        draw_shadow_text(
            window,
            t["draft_title"],
            font,
            (255, 215, 0),
            (120, 90, 0),
            (win_width // 2, 80),
        )
        life_color = (255, 60, 60) if lives <= 3 else (100, 255, 100)
        draw_shadow_text(
            window,
            t["lives"].format(lives=lives),
            font,
            life_color,
            (80, 30, 30),
            (win_width - 75, 25),
        )
        if shield_charges > 0:
            draw_shadow_text(
                window,
                t["shields"].format(shields=shield_charges),
                small_font,
                (0, 255, 255),
                (0, 80, 90),
                (win_width - 75, 50),
                offset=1,
            )

        card_w, card_h = 200, 240
        spacing = 20
        start_x = (win_width - (card_w * 3 + spacing * 2)) // 2

        for idx, card in enumerate(draft_choices):
            is_picked = idx == picked_card_idx
            is_dimmed = picked_card_idx != -1 and not is_picked

            grow = 12 if is_picked else 0
            cw = card_w + grow
            ch = card_h + grow
            cx = start_x + idx * (card_w + spacing) - (grow // 2)
            cy = 150 - (grow // 2) - (8 if is_picked else 0)

            style = TIER_STYLES[card["tier"]]
            bg_color = (45, 55, 70) if is_picked else (30, 30, 40)
            border_color = (0, 255, 255) if is_picked else style["color"]
            border_w = 5 if is_picked else 3

            pygame.draw.rect(window, bg_color, (cx, cy, cw, ch))
            pygame.draw.rect(window, border_color, (cx, cy, cw, ch), border_w)

            top_badge = t["picked"] if is_picked else f"[{idx + 1}]"
            badge_color = (100, 255, 100) if is_picked else (0, 255, 255)
            c_title, c_desc = get_card_text(current_lang, card["id"], card["val"])
            tier_label = t["tiers"][card["tier"]]

            draw_shadow_text(
                window,
                top_badge,
                font,
                badge_color,
                (0, 80, 80),
                (cx + cw // 2, cy + 32),
            )
            draw_shadow_text(
                window,
                c_title,
                small_font,
                style["color"],
                style["shadow"],
                (cx + cw // 2, cy + 95),
            )
            draw_shadow_text(
                window,
                c_desc,
                small_font,
                (255, 255, 255),
                (60, 60, 60),
                (cx + cw // 2, cy + 148),
            )
            draw_shadow_text(
                window,
                tier_label,
                small_font,
                style["color"],
                style["shadow"],
                (cx + cw // 2, cy + 212),
                offset=1,
            )

            if is_dimmed:
                dim = pygame.Surface((cw, ch), pygame.SRCALPHA)
                dim.fill((0, 0, 0, 135))
                window.blit(dim, (cx, cy))

    elif not finish:
        window.blit(background, (0, 0))
        if shield_charges > 0:
            pulse = int(math.sin(pygame.time.get_ticks() * 0.008) * 25)
            glow_alpha = max(30, min(140, 75 + pulse))

            barrier_w = min(24, 8 + shield_charges * 4)
            barrier_surf = pygame.Surface((barrier_w, win_height), pygame.SRCALPHA)
            barrier_surf.fill((0, 255, 255, glow_alpha))
            window.blit(barrier_surf, (0, 0))

            pygame.draw.line(window, (150, 255, 255), (2, 0), (2, win_height), 3)

        if active_popup is not None:
            elapsed = pygame.time.get_ticks() - popup_start
            duration = 1500

            if elapsed >= duration:
                active_popup = None
            else:
                if elapsed < 300:
                    alpha = int((elapsed / 300) * 190)
                elif elapsed < 1100:
                    alpha = 190
                else:
                    alpha = int(((duration - elapsed) / 400) * 190)

                temp_img = active_popup.copy()
                temp_img.set_alpha(alpha)
                popup_rect = temp_img.get_rect(center=(win_width // 2, win_height // 2))
                window.blit(temp_img, popup_rect)

                if active_popup_is_new:
                    # 1. Fading green border around the popup
                    border_surf = pygame.Surface(popup_rect.size, pygame.SRCALPHA)
                    pygame.draw.rect(
                        border_surf,
                        (100, 255, 100, min(255, alpha + 45)),
                        border_surf.get_rect(),
                        4,
                    )
                    window.blit(border_surf, popup_rect.topleft)

                    # 2. Fading "NEW!" badge above the popup
                    badge_text = t["gallery_new_badge"]
                    badge_surf = font.render(badge_text, True, (100, 255, 100))
                    badge_shadow = font.render(badge_text, True, (15, 80, 15))
                    badge_alpha = min(255, alpha + 55)
                    badge_surf.set_alpha(badge_alpha)
                    badge_shadow.set_alpha(badge_alpha)

                    badge_pos = (popup_rect.centerx, popup_rect.top - 18)
                    window.blit(
                        badge_shadow,
                        badge_shadow.get_rect(
                            center=(badge_pos[0] + 2, badge_pos[1] + 2)
                        ),
                    )
                    window.blit(badge_surf, badge_surf.get_rect(center=badge_pos))

        Pong1.update_l(win_height, controls)
        Pong2.update_ai(
            BallsInYoJaws,
            dx,
            bot_react_x,
            win_width,
            win_height,
            dsound,
            bonus_balls,
        )

        BallsInYoJaws.rect.x += dx
        BallsInYoJaws.rect.y += dy

        magnet_zone_x = int(win_width * 0.30)
        if crit_magnet_pull > 0 and dx < 0 and BallsInYoJaws.rect.x < magnet_zone_x:
            sweetspot_y = Pong1.rect.top + (crit_height // 2)
            diff_y = sweetspot_y - BallsInYoJaws.rect.centery

            dist_x = max(1, BallsInYoJaws.rect.left - Pong1.rect.right)
            frames_to_impact = dist_x / abs(dx)

            ideal_dy = max(-7.0, min(7.0, diff_y / frames_to_impact))

            proximity = 1.0 - (dist_x / magnet_zone_x)
            turn_rate = min(0.10, (crit_magnet_pull * 0.022) * (0.4 + proximity))
            dy += (ideal_dy - dy) * turn_rate

        now = pygame.time.get_ticks()

        if pygame.sprite.collide_rect(Pong1, BallsInYoJaws) and dx < 0:
            BallsInYoJaws.rect.left = Pong1.rect.right
            is_dashing = now < Pong1.dash_until
            dy = get_swing_dy(Pong1.vy, is_dashing)
            dash_bonus = dash_bonus_mult if is_dashing else 0.0

            is_crit = BallsInYoJaws.rect.centery < Pong1.rect.top + crit_height
            if is_crit:
                dx *= -(1.15 + dash_bonus)
                spawn_crit_particles(
                    BallsInYoJaws.rect.centerx, BallsInYoJaws.rect.centery
                )
            else:
                dx *= -(1.10 + dash_bonus)

            if abs(dx) >= 15.0:
                max_speed_bounces += 1
                display_volley = max_speed_bounces
                best_max_volley = max(best_max_volley, max_speed_bounces)
                idx = min(5, max_speed_bounces - 1)
                tscrit_sounds[idx].play()
            else:
                if is_crit:
                    csound.play()
                    maybe_play_author_note(chance=50)
                else:
                    ssound.play()

        if pygame.sprite.collide_rect(Pong2, BallsInYoJaws) and dx > 0:
            BallsInYoJaws.rect.right = Pong2.rect.left
            is_dashing = now < Pong2.dash_until
            dy = get_swing_dy(Pong2.vy, is_dashing)
            dash_bonus = 0.10 if is_dashing else 0.0

            is_crit = BallsInYoJaws.rect.centery < Pong2.rect.top + 80
            if is_crit:
                dx *= -(1.15 + dash_bonus)
                spawn_crit_particles(
                    BallsInYoJaws.rect.centerx, BallsInYoJaws.rect.centery
                )
            else:
                dx *= -(1.10 + dash_bonus)

            if abs(dx) >= 15.0:
                max_speed_bounces += 1
                display_volley = max_speed_bounces
                best_max_volley = max(best_max_volley, max_speed_bounces)
                idx = min(5, max_speed_bounces - 1)
                tscrit_sounds[idx].play()
            else:
                if is_crit:
                    csound.play()
                else:
                    ssound.play()

        dx = max(-15, min(15, dx))

        if BallsInYoJaws.rect.top < 0:
            BallsInYoJaws.rect.top = 0
            dy *= -1
        elif BallsInYoJaws.rect.bottom > win_height:
            BallsInYoJaws.rect.bottom = win_height
            dy *= -1

        draw_shadow_text(
            window,
            t["score"].format(score=Pscore1),
            font,
            (255, 255, 255),
            (120, 120, 120),
            (75, 25),
        )
        life_color = (255, 60, 60) if lives <= 3 else (100, 255, 100)
        draw_shadow_text(
            window,
            t["lives"].format(lives=lives),
            font,
            life_color,
            (80, 30, 30),
            (win_width - 75, 25),
        )
        if shield_charges > 0:
            draw_shadow_text(
                window,
                t["shields"].format(shields=shield_charges),
                small_font,
                (0, 255, 255),
                (0, 80, 90),
                (win_width - 75, 50),
                offset=1,
            )

        now = pygame.time.get_ticks()
        total_cd = float(dash_cd_ms)
        remaining = max(0, Pong1.dash_cooldown_until - now)
        dash_ratio = 1.0 - (remaining / total_cd)

        bar_x, bar_y, bar_w, bar_h = 16, 48, 52, 8
        bar_color = (0, 255, 255) if dash_ratio >= 1.0 else (100, 160, 180)
        pygame.draw.rect(window, (30, 30, 30), (bar_x, bar_y, bar_w, bar_h))
        pygame.draw.rect(
            window, bar_color, (bar_x, bar_y, int(bar_w * dash_ratio), bar_h)
        )
        pygame.draw.rect(window, (255, 255, 255), (bar_x, bar_y, bar_w, bar_h), 1)

        if BallsInYoJaws.rect.x < -50:
            last_sad = random.choice([s for s in sad_sounds if s != last_sad])
            if last_sad == sad_sounds[2]:
                last_sad.play(maxtime=2000)
            else:
                last_sad.play()
            boo_sound.play()
            if popup_entries:
                pool = (
                    [entry for entry in popup_entries if entry[0] != last_popup_name]
                    if len(popup_entries) > 1
                    else popup_entries
                )
                weights = [10 if entry[0] not in seen_popups else 1 for entry in pool]
                picked_key, picked_path, _ = random.choices(pool, weights=weights, k=1)[
                    0
                ]

                last_popup_name = picked_key
                active_popup = get_popup_surface(picked_path)
                popup_start = pygame.time.get_ticks()
                active_popup_is_new = picked_key not in seen_popups

                if active_popup_is_new:
                    seen_popups.add(picked_key)
                    new_popups.add(picked_key)
                    save_popups()

            if shield_charges > 0:
                shield_charges -= 1
                BallsInYoJaws.rect.left = 20
                dx = abs(dx)
                spawn_crit_particles(30, BallsInYoJaws.rect.centery)
                csound.play()
                continue
            lives -= 1
            BallsInYoJaws.rect.center = (win_width // 2, win_height // 2)
            dx = random.choice([-3, 3])
            dy = random.choice([-4, -3, -2, 2, 3, 4])
            ball_trail.clear()
            max_speed_bounces = 0

            if lives <= 0:
                finish = True
                volley_alpha = 0
                max_speed_bounces = 0

                if Pscore1 > records_data.get("high_score", 0):
                    records_data["high_score"] = Pscore1
                    new_high_score = True
                    sorted_items = sorted(
                        collected_upgrades.items(),
                        key=lambda x: TIER_RANK[x[0][2]],
                        reverse=True,
                    )
                    records_data["best_build"] = [
                        {"id": cid, "val": cval, "tier": tier, "count": count}
                        for (cid, cval, tier), count in sorted_items
                    ]

                if best_max_volley > records_data.get("best_volley", 0):
                    records_data["best_volley"] = best_max_volley
                    new_best_volley = True

                if new_high_score or new_best_volley:
                    save_records()

                BallsInYoJaws.rect.x = -50
                BallsInYoJaws.rect.y = -50
                crit_magnet_pull = 0.0
                shield_charges = 0
                bonus_balls.clear()
                max_speed_bounces = 0

        if BallsInYoJaws.rect.x > win_width + 10:
            last_yum = random.choice([s for s in yum_sounds if s != last_yum])
            last_yum.play()
            cheer_sound.play()
            Pscore1 += 1
            BallsInYoJaws.rect.center = (win_width // 2, win_height // 2)
            dx = random.choice([-3, 3])
            dy = random.choice([-4, -3, -2, 2, 3, 4])
            ball_trail.clear()
            max_speed_bounces = 0

            check_and_trigger_draft()

        target_alpha = (
            min(220, 35 + max_speed_bounces * 31) if max_speed_bounces > 0 else 0
        )

        if volley_alpha < target_alpha:
            volley_alpha = min(target_alpha, volley_alpha + 8)
        elif volley_alpha > target_alpha:
            volley_alpha = max(0, volley_alpha - 4)

        if volley_alpha > 0 and display_volley > 0:
            volley_str = t["max_volley"].format(volley=display_volley)
            label_surf = font.render(volley_str, True, (255, 215, 0))
            shadow_surf = font.render(volley_str, True, (100, 60, 0))

            label_surf.set_alpha(int(volley_alpha))
            shadow_surf.set_alpha(int(volley_alpha))

            center_pos = (win_width // 2, win_height // 2 - 45)
            window.blit(
                shadow_surf,
                shadow_surf.get_rect(center=(center_pos[0] + 2, center_pos[1] + 2)),
            )
            window.blit(label_surf, label_surf.get_rect(center=center_pos))

        Pong1.reset(window, abs(dx), crit_h=crit_height)
        Pong2.reset(window, abs(dx))

        speed = abs(dx)
        max_trail = int((speed - 3.2) * 1.5)

        if max_trail > 0:
            ball_trail.append((BallsInYoJaws.rect.x, BallsInYoJaws.rect.y))
        else:
            ball_trail.clear()

        while len(ball_trail) > max_trail:
            ball_trail.pop(0)

        for i, pos in enumerate(ball_trail):
            alpha = int(((i + 1) / (len(ball_trail) + 1)) * 140)
            ghost = BallsInYoJaws.image.copy()
            ghost.set_alpha(alpha)
            window.blit(ghost, pos)

        BallsInYoJaws.reset(window)
        for b in bonus_balls[:]:
            b_sprite = b["sprite"]
            b_sprite.rect.x += b["dx"]
            b_sprite.rect.y += b["dy"]

            if b_sprite.rect.top < 0 or b_sprite.rect.bottom > win_height:
                b["dy"] *= -1

            if pygame.sprite.collide_rect(Pong1, b_sprite) and b["dx"] < 0:
                b_sprite.rect.left = Pong1.rect.right
                b["dx"] *= -1.12
                b["dy"] = get_swing_dy(Pong1.vy, now < Pong1.dash_until)
                ssound.play()

            if pygame.sprite.collide_rect(Pong2, b_sprite) and b["dx"] > 0:
                b_sprite.rect.right = Pong2.rect.left
                b["dx"] *= -1.12
                b["dy"] = get_swing_dy(Pong2.vy, now < Pong2.dash_until)
                ssound.play()

            if b_sprite.rect.x < -50:
                bonus_balls.remove(b)
                lives = min(10, lives + b["life_reward"])
                cheer_sound.play()
                spawn_crit_particles(30, b_sprite.rect.centery)
            elif b_sprite.rect.x > win_width + 10:
                bonus_balls.remove(b)
                Pscore1 += b["score_reward"]
                cheer_sound.play()
                spawn_crit_particles(win_width - 30, b_sprite.rect.centery)

                check_and_trigger_draft()
            else:
                b_sprite.reset(window)

        for p in particles[:]:
            p["x"] += p["vx"]
            p["y"] += p["vy"]
            p["size"] -= 0.25
            if p["size"] <= 0:
                particles.remove(p)
            else:
                pygame.draw.circle(
                    window, p["color"], (int(p["x"]), int(p["y"])), int(p["size"])
                )

    else:
        window.blit(background, (0, 0))
        Pong1.reset(window, crit_h=crit_height)
        Pong2.reset(window)

        overlay = pygame.Surface((win_width, win_height), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 180))
        window.blit(overlay, (0, 0))

        draw_shadow_text(
            window,
            t["game_over"].format(score=Pscore1),
            font,
            (255, 50, 50),
            (130, 0, 0),
            (win_width // 2, 65),
        )
        draw_shadow_text(
            window,
            t["best_volley"].format(volley=best_max_volley),
            font,
            (255, 215, 0),
            (120, 90, 0),
            (win_width // 2, 102),
        )
        draw_shadow_text(
            window,
            t["play_again"],
            font,
            (255, 255, 255),
            (120, 120, 120),
            (win_width // 2, 140),
        )

        draw_upgrade_list(y_start=195, show_box=False)

    keys = pygame.key.get_pressed()

    if not menu and not finish and keys[pygame.K_TAB]:
        draw_upgrade_list(y_start=115, show_box=True)

    if not menu and keys[pygame.K_r]:
        if r_hold_start is None:
            r_hold_start = pygame.time.get_ticks()
            rsound.play()

        held_ms = pygame.time.get_ticks() - r_hold_start
        progress = min(1.0, held_ms / 1800.0)

        bar_w, bar_h = 260, 22
        bar_x = (win_width - bar_w) // 2
        bar_y = 20

        pygame.draw.rect(window, (40, 40, 40), (bar_x, bar_y, bar_w, bar_h))
        pygame.draw.rect(
            window, (255, 215, 0), (bar_x, bar_y, int(bar_w * progress), bar_h)
        )
        pygame.draw.rect(window, (255, 255, 255), (bar_x, bar_y, bar_w, bar_h), 2)

        draw_shadow_text(
            window,
            t["restarting"],
            font,
            (255, 255, 255),
            (100, 100, 100),
            (win_width // 2, bar_y + bar_h + 18),
        )

        if held_ms >= 1800:
            reset_to_menu()
    else:
        if r_hold_start is not None:
            rsound.stop()
            r_hold_start = None

    if keys[controls["skip"]]:
        if n_hold_start is None:
            n_hold_start = pygame.time.get_ticks()

        held_n = pygame.time.get_ticks() - n_hold_start
        if held_n >= 350:
            if not flush_playing:
                flush_sound.play()
                flush_playing = True

            n_prog = min(1.0, (held_n - 350) / 1150.0)
            n_bar_w, n_bar_h = 220, 12
            n_bar_x = (win_width - n_bar_w) // 2
            n_bar_y = win_height - 46

            pygame.draw.rect(window, (40, 40, 40), (n_bar_x, n_bar_y, n_bar_w, n_bar_h))
            pygame.draw.rect(
                window,
                (0, 255, 255),
                (n_bar_x, n_bar_y, int(n_bar_w * n_prog), n_bar_h),
            )
            pygame.draw.rect(
                window, (255, 255, 255), (n_bar_x, n_bar_y, n_bar_w, n_bar_h), 1
            )
            draw_shadow_text(
                window,
                t["flushing"],
                small_font,
                (0, 255, 255),
                (20, 60, 60),
                (win_width // 2, n_bar_y - 12),
                offset=1,
            )

            if held_n >= 1500:
                seen_songs.clear()
                if current_song_name:
                    seen_songs.add(current_song_name)
                save_seen_songs()
                n_hold_start = pygame.time.get_ticks() + 999999
    else:
        if flush_playing:
            flush_sound.stop()
            flush_playing = False
        n_hold_start = None

    vol_step = 0.003
    if keys[controls["vol_down"]]:
        max_music_vol = max(0.0, max_music_vol - vol_step)
        vol_hud_until = pygame.time.get_ticks() + 1200
    if keys[controls["vol_up"]]:
        max_music_vol = min(0.50, max_music_vol + vol_step)
        vol_hud_until = pygame.time.get_ticks() + 1200

    if pygame.time.get_ticks() < vol_hud_until:
        vol_pct = int((max_music_vol / 0.50) * 100)
        v_bar_w, v_bar_h = 180, 10
        v_bar_x = (win_width - v_bar_w) // 2
        v_bar_y = win_height - 42

        pygame.draw.rect(window, (40, 40, 40), (v_bar_x, v_bar_y, v_bar_w, v_bar_h))
        pygame.draw.rect(
            window,
            (255, 215, 0),
            (v_bar_x, v_bar_y, int(v_bar_w * (max_music_vol / 0.50)), v_bar_h),
        )
        pygame.draw.rect(
            window, (255, 255, 255), (v_bar_x, v_bar_y, v_bar_w, v_bar_h), 1
        )
        v_down_name = pygame.key.name(controls["vol_down"]).upper()
        v_up_name = pygame.key.name(controls["vol_up"]).upper()
        draw_shadow_text(
            window,
            t["vol_hud"].format(pct=vol_pct, down=v_down_name, up=v_up_name),
            small_font,
            (255, 215, 0),
            (60, 45, 0),
            (win_width // 2, v_bar_y - 12),
            offset=1,
        )

    if streamer_mode:
        np_text = t["streamer_np"]
    elif music_state == "playing":
        np_text = t["now_playing"].format(song=current_song_name)
    else:
        np_text = t["switching"]

    if np_text != last_np_text:
        last_np_text = np_text
        np_scroll_start = pygame.time.get_ticks()

    text_w = small_font.size(np_text)[0]
    max_np_width = win_width - 30

    if text_w <= max_np_width:
        # Short titles stay centered as usual
        draw_shadow_text(
            window,
            np_text,
            small_font,
            (220, 220, 220),
            (40, 40, 40),
            (win_width // 2, win_height - 16),
            offset=1,
        )
    else:
        # Long titles pause 1.5s, then scroll left seamlessly with a repeat gap
        gap = 80
        cycle_w = text_w + gap
        elapsed_ms = max(0, pygame.time.get_ticks() - np_scroll_start - 1500)
        offset_x = int((elapsed_ms * 0.045) % cycle_w)  # ~45 px/sec

        ticker_surf = pygame.Surface((max_np_width, 26), pygame.SRCALPHA)
        for copy_x in (-offset_x, -offset_x + cycle_w):
            if copy_x < max_np_width and copy_x + text_w > 0:
                shd = small_font.render(np_text, True, (40, 40, 40))
                txt = small_font.render(np_text, True, (220, 220, 220))
                ticker_surf.blit(shd, (copy_x + 1, 3))
                ticker_surf.blit(txt, (copy_x, 2))

        window.blit(ticker_surf, (15, win_height - 28))


    pygame.display.update()
    clock.tick(FPS)
