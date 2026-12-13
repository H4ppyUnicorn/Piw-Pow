import glob
import json
import math
import os
import random
import sys

import pygame

from lang import TEXTS, get_card_text
from playlist_data import load_playlist
from sprites import GameSprite, Player, draw_shadow_text
from upgrades import TIER_RANK, TIER_STYLES, UPGRADE_POOL, roll_draft_cards

if getattr(sys, "frozen", False):
    os.chdir(sys._MEIPASS)

pygame.display.set_caption("(don't) kill yourself")
win_width = 700
win_height = 500
window = pygame.display.set_mode((win_width, win_height), pygame.SCALED)
background = pygame.transform.scale(
    pygame.image.load("pongreal.png"), (win_width, win_height)
)
pygame.mixer.init()
pygame.mixer.set_reserved(
    3
)  # Reserve Ch 0 (clear), Ch 1 (muffled), Ch 2 (cassette SFX)
cas_insert = pygame.mixer.Sound("casins.ogg")
cas_eject = pygame.mixer.Sound("casej.ogg")
skip_sound = pygame.mixer.Sound("CRocket.ogg")
cas_insert.set_volume(0.3)
cas_eject.set_volume(0.3)
skip_sound.set_volume(0.3)

playlist = load_playlist()

recent_songs = []
current_song_name = ""
music_state = "inserting"  # States: "inserting", "playing", "ejecting"
ch_clear = pygame.mixer.Channel(0)
ch_muffled = pygame.mixer.Channel(1)
ch_cassette = pygame.mixer.Channel(2)
# Start the very first tape insert sound immediately
ch_cassette.play(cas_insert, maxtime=1000)
music_clarity = 0.0
max_music_vol = 0.05
vol_hud_until = 0
ssound = pygame.mixer.Sound("Rocket.ogg")
ssound.set_volume(0.2)
csound = pygame.mixer.Sound("Crit1.ogg")
csound.set_volume(0.2)
tscrit_sounds = [pygame.mixer.Sound(f"TSCrit{i}.ogg") for i in range(1, 7)]
for s in tscrit_sounds:
    s.set_volume(0.25)
max_speed_bounces = 0
display_volley = 0  # Holds the number on screen while fading out
volley_alpha = 0  # Current opacity (0 to 220)
best_max_volley = 0  # Tracks the highest volley streak in the run
dsound = pygame.mixer.Sound("Dash.ogg")
dsound.set_volume(0.2)
sad_sounds = [pygame.mixer.Sound(f"Sad{i}.ogg") for i in range(1, 4)]
yum_sounds = [pygame.mixer.Sound(f"Yum{i}.ogg") for i in range(1, 4)]
rsound = pygame.mixer.Sound("restart.ogg")
rsound.set_volume(0.2)
boo_sound = pygame.mixer.Sound("Boo.ogg")
cheer_sound = pygame.mixer.Sound("Cheer.ogg")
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

Pong1 = Player("rocketaL.png", 0, 180, 80, 150, 4, net_offset=22)
Pong2 = Player("rocketaR.png", win_width - 80, 180, 80, 150, 3, net_offset=-2)
BallsInYoJaws = GameSprite("Balls.png", 250, 200, 40, 40, 30)

dx = 3
dy = 3
ballspeed = -1

particles = []
ball_trail = []


def spawn_crit_particles(x, y):
    for _ in range(25):  # Spawn 25 sparks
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


def get_swing_dy(paddle_vy):
    if paddle_vy < 0:  # Swinging UP -> ball goes UP at a random angle
        return random.choice([-6, -5, -4, -3, -2])
    elif paddle_vy > 0:  # Swinging DOWN -> ball goes DOWN at a random angle
        return random.choice([2, 3, 4, 5, 6])
    else:  # Holding STILL -> completely unpredictable direction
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
        bonus_active, \
        next_draft_score, \
        build_page, \
        picked_card_idx, \
        pick_anim_until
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
    bonus_active = False
    max_speed_bounces = 0
    display_volley = 0  # Holds the number on screen while fading out
    volley_alpha = 0  # Current opacity (0 to 220)
    best_max_volley = 0  # Tracks the highest volley streak in the run
    show_controls = False
    picked_card_idx = -1
    pick_anim_until = 0


# Automatically loads any image starting with 'popup_' (e.g., popup_snorlax.png, popup_2.jpg)
SEEN_FILE = "seen_popups.json"

# Load previously seen filenames from disk (if the file exists)
if os.path.exists(SEEN_FILE):
    try:
        with open(SEEN_FILE, "r", encoding="utf-8") as f:
            seen_popups = set(json.load(f))
    except (json.JSONDecodeError, ValueError):
        seen_popups = set()
else:
    seen_popups = set()

# Store tuples of (filename, scaled_surface)
popup_images = []
for file in glob.glob("popup_*.*"):
    img = pygame.image.load(file).convert_alpha()
    w, h = img.get_size()
    ratio = min(420 / w, 320 / h)
    new_size = (int(w * ratio), int(h * ratio))
    popup_images.append((os.path.basename(file), pygame.transform.scale(img, new_size)))

active_popup = None
popup_start = 0
last_popup = None

SONGS_FILE = "seen_songs.json"

if os.path.exists(SONGS_FILE):
    try:
        with open(SONGS_FILE, "r", encoding="utf-8") as f:
            seen_songs = set(json.load(f))
    except (json.JSONDecodeError, ValueError):
        seen_songs = set()
else:
    seen_songs = set()


def save_seen_songs():
    with open(SONGS_FILE, "w", encoding="utf-8") as f:
        json.dump(list(seen_songs), f, indent=2)


flush_sound = pygame.mixer.Sound("flush.ogg")
flush_sound.set_volume(0.3)

n_hold_start = None
flush_playing = False
last_song_idx = None

SCORES_FILE = "highscores.json"

if os.path.exists(SCORES_FILE):
    try:
        with open(SCORES_FILE, "r", encoding="utf-8") as f:
            records_data = json.load(f)
    except (json.JSONDecodeError, ValueError):
        records_data = {"high_score": 0, "best_volley": 0, "best_build": []}
else:
    records_data = {"high_score": 0, "best_volley": 0, "best_build": []}


def save_records():
    with open(SCORES_FILE, "w", encoding="utf-8") as f:
        json.dump(records_data, f, indent=2)


show_records = False
new_high_score = False
new_best_volley = False

CONTROLS_FILE = "controls.json"
DEFAULT_CONTROLS = {
    "up": pygame.K_w,
    "down": pygame.K_s,
    "dash": pygame.K_LSHIFT,
    "skip": pygame.K_n,
    "vol_down": pygame.K_q,
    "vol_up": pygame.K_e,
}

if os.path.exists(CONTROLS_FILE):
    try:
        with open(CONTROLS_FILE, "r", encoding="utf-8") as f:
            controls = json.load(f)
        # Ensure all keys exist if new ones are added later
        for k, v in DEFAULT_CONTROLS.items():
            controls.setdefault(k, v)
    except (json.JSONDecodeError, ValueError):
        controls = DEFAULT_CONTROLS.copy()
else:
    controls = DEFAULT_CONTROLS.copy()


def save_controls():
    with open(CONTROLS_FILE, "w", encoding="utf-8") as f:
        json.dump(controls, f, indent=2)


rebinding_action = (
    None  # Tracks which action ("up", "down", "dash", etc.) is waiting for a key press
)

SETTINGS_FILE = "settings.json"
if os.path.exists(SETTINGS_FILE):
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            current_lang = json.load(f).get("lang", "en")
    except (json.JSONDecodeError, ValueError):
        current_lang = "en"
else:
    current_lang = "en"


def save_lang():
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump({"lang": current_lang}, f, indent=2)


show_lang = False

lives = 10
next_draft_score = 3
drafting = False
draft_choices = []
picked_card_idx = -1
pick_anim_until = 0

# Upgrade modifiers that cards will buff during the run
crit_height = 80
dash_cd_ms = 1200
dash_bonus_mult = 0.10
crit_magnet_pull = 0.0  # Pulls incoming ball Y toward your crit zone
shield_charges = 0  # Blocks a missed ball once per charge!

# Bonus square ball state (active until scored or missed)
bonus_ball = GameSprite("BonusBall.png", -100, -100, 38, 38, 30)
bonus_active = False
bdx, bdy = 4, -3

bot_react_x = win_width // 2  # Starts at center screen; cards can push this right!

collected_upgrades = {}  # Tracks {"CARD TITLE": count}

bonus_score_reward = 2
bonus_life_reward = 1

build_page = 0


def apply_upgrade(card):
    global lives, crit_height, dash_cd_ms, dash_bonus_mult, bot_react_x
    global crit_magnet_pull, shield_charges, bonus_active, bdx, bdy
    global bonus_score_reward, bonus_life_reward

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
        bonus_score_reward = val
        bonus_life_reward = 1 if val == 2 else (2 if val == 3 else 3)
        bonus_active = True
        bonus_ball.rect.center = (win_width // 2, win_height // 2)
        bdx = random.choice([-4, 4])
        bdy = random.choice([-4, -3, 3, 4])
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


while game:
    if music_state == "inserting":
        if not ch_cassette.get_busy():
            # Avoid immediate back-to-back repeat if playlist has > 1 song
            pool = (
                [i for i in range(len(playlist)) if i != last_song_idx]
                if len(playlist) > 1
                else [0]
            )

            # Weight 10 for songs not yet played in this cycle, Weight 1 for already-played songs
            weights = [10 if playlist[i][2] not in seen_songs else 1 for i in pool]
            pick = random.choices(pool, weights=weights, k=1)[0]
            last_song_idx = pick

            clear_snd, muf_snd, current_song_name = playlist[pick]
            seen_songs.add(current_song_name)

            # Auto-flush if every song in the playlist has now been heard!
            all_titles = {track[2] for track in playlist}
            if all_titles.issubset(seen_songs):
                seen_songs.clear()
                seen_songs.add(
                    current_song_name
                )  # Keep current song marked so it won't immediately repeat

            save_seen_songs()

            ch_clear.play(clear_snd, loops=0)
            ch_muffled.play(muf_snd, loops=0)
            music_state = "playing"

    elif music_state == "playing":
        if not ch_clear.get_busy():
            # Song finished! Pop the tape out
            current_song_name = ""
            ch_cassette.play(cas_eject, maxtime=1000)
            music_state = "ejecting"

    elif music_state == "ejecting":
        if not ch_cassette.get_busy():
            # Eject finished! Put the next tape in
            ch_cassette.play(cas_insert, maxtime=1000)
            music_state = "inserting"
    elif music_state == "skipping" and not ch_cassette.get_busy():
        # 1.0s skip voice line finished! Now eject the tape
        ch_cassette.play(cas_eject, maxtime=1000)
        music_state = "ejecting"

    # Muffle the music on the menu, pause screen, OR game-over screen
    target_clarity = (
        1.0 if (not menu and not finish and not paused and not drafting) else 0.0
    )

    step = 1.0 / FPS
    if music_clarity < target_clarity:
        music_clarity = min(1.0, music_clarity + step)
    elif music_clarity > target_clarity:
        music_clarity = max(0.0, music_clarity - step)

    ch_clear.set_volume(max_music_vol * music_clarity)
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

            if e.key == controls["vol_down"]:
                max_music_vol = round(max(0.0, max_music_vol - 0.01), 2)
                vol_hud_until = pygame.time.get_ticks() + 1500
            elif e.key == controls["vol_up"]:
                max_music_vol = round(min(0.50, max_music_vol + 0.01), 2)
                vol_hud_until = pygame.time.get_ticks() + 1500

            if e.key == controls["skip"] and music_state == "playing":
                if (
                    n_hold_start is not None
                    and (pygame.time.get_ticks() - n_hold_start) < 350
                ):
                    ch_clear.stop()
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
                    show_gallery = not show_gallery
                    gallery_index = 0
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
                        save_lang()
                        show_lang = False
                    elif e.key == pygame.K_2:
                        current_lang = "ru"
                        save_lang()
                        show_lang = False
                    elif e.key == pygame.K_ESCAPE:
                        show_lang = False
                elif (show_gallery or show_records) and e.key == pygame.K_ESCAPE:
                    show_gallery = False
                    show_records = False
                elif show_gallery and popup_images:
                    if e.key in (pygame.K_LEFT, pygame.K_a):
                        gallery_index = (gallery_index - 1) % len(popup_images)
                    elif e.key in (pygame.K_RIGHT, pygame.K_d):
                        gallery_index = (gallery_index + 1) % len(popup_images)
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
                        csound.play()
                    elif e.key == pygame.K_2 and len(draft_choices) >= 2:
                        apply_upgrade(draft_choices[1])
                        picked_card_idx = 1
                        pick_anim_until = pygame.time.get_ticks() + 450
                        csound.play()
                    elif e.key == pygame.K_3 and len(draft_choices) >= 3:
                        apply_upgrade(draft_choices[2])
                        picked_card_idx = 2
                        pick_anim_until = pygame.time.get_ticks() + 450
                        csound.play()

            elif not finish:
                if e.key == pygame.K_SPACE:
                    paused = not paused
                elif not paused and e.key == controls["dash"]:
                    keys = pygame.key.get_pressed()
                    if (
                        keys[controls["up"]]
                        or keys[controls["down"]]
                        or keys[pygame.K_UP]
                        or keys[pygame.K_DOWN]
                    ):
                        Pong1.trigger_dash(dash_cd_ms, dsound)

                elif pygame.key.get_pressed()[pygame.K_TAB]:
                    if e.key in (pygame.K_LEFT, pygame.K_a):
                        build_page -= 1
                    elif e.key in (pygame.K_RIGHT, pygame.K_d):
                        build_page += 1
            else:  # Game-over screen: flip pages with A/D or restart with SPACE!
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

        total_popups = len(popup_images)
        unlocked_count = sum(1 for fname, _ in popup_images if fname in seen_popups)

        if show_gallery:
            overlay = pygame.Surface((560, 410), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 205))
            overlay_rect = overlay.get_rect(center=(win_width // 2, win_height // 2))
            window.blit(overlay, overlay_rect)
            pygame.draw.rect(window, (255, 215, 0), overlay_rect, 2)

            draw_shadow_text(
                window,
                t["gallery_title"].format(unlocked=unlocked_count, total=total_popups),
                font,
                (255, 215, 0),
                (120, 90, 0),
                (win_width // 2, 75),
            )

            if total_popups > 0:
                fname, surf = popup_images[gallery_index]
                is_unlocked = fname in seen_popups

                if is_unlocked:
                    img_rect = surf.get_rect(center=(win_width // 2, 250))
                    window.blit(surf, img_rect)
                    clean_name = fname.removeprefix("popup_")
                    label = f"#{gallery_index + 1}: {clean_name}"
                    label_color = (255, 255, 255)
                else:
                    lock_box = pygame.Surface((260, 200), pygame.SRCALPHA)
                    lock_box.fill((40, 40, 50, 180))
                    lock_rect = lock_box.get_rect(center=(win_width // 2, 245))
                    window.blit(lock_box, lock_rect)
                    pygame.draw.rect(window, (120, 120, 140), lock_rect, 2)
                    draw_shadow_text(
                        window,
                        "???",
                        title_font,
                        (150, 150, 170),
                        (30, 30, 40),
                        (win_width // 2, 245),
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

            draw_shadow_text(
                window,
                t["gallery_nav"],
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

            draw_shadow_text(
                window,
                t["gallery_btn"].format(unlocked=unlocked_count, total=total_popups),
                small_font,
                (255, 215, 130),
                (60, 45, 20),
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

    elif finish != True:
        window.blit(background, (0, 0))
        if shield_charges > 0:
            # Subtle pulse effect using sine wave
            pulse = int(math.sin(pygame.time.get_ticks() * 0.008) * 25)
            glow_alpha = max(30, min(140, 75 + pulse))

            # Translucent cyan energy field along your goal line
            barrier_w = min(24, 8 + shield_charges * 4)
            barrier_surf = pygame.Surface((barrier_w, win_height), pygame.SRCALPHA)
            barrier_surf.fill((0, 255, 255, glow_alpha))
            window.blit(barrier_surf, (0, 0))

            # Crisp bright core line on the far-left edge
            pygame.draw.line(window, (150, 255, 255), (2, 0), (2, win_height), 3)

        if active_popup is not None:
            elapsed = pygame.time.get_ticks() - popup_start
            duration = 1500  # Total time on screen: 1.5 seconds (1500ms)

            if elapsed >= duration:
                active_popup = None
            else:
                # 0–300ms: fade in | 300–1100ms: stay at max opacity | 1100–1500ms: fade out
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

        Pong1.update_l(win_height, controls)
        Pong2.update_ai(BallsInYoJaws, dx, bot_react_x, win_width, win_height, dsound)

        BallsInYoJaws.rect.x += dx
        BallsInYoJaws.rect.y += dy

        # Only activates very close to your racket (last ~210px) instead of half the court
        magnet_zone_x = int(win_width * 0.30)
        if crit_magnet_pull > 0 and dx < 0 and BallsInYoJaws.rect.x < magnet_zone_x:
            sweetspot_y = Pong1.rect.top + (crit_height // 2)
            diff_y = sweetspot_y - BallsInYoJaws.rect.centery

            dist_x = max(1, BallsInYoJaws.rect.left - Pong1.rect.right)
            frames_to_impact = dist_x / abs(dx)

            # Clamp ideal_dy so the magnet can't make impossible 90-degree snaps
            ideal_dy = max(-7.0, min(7.0, diff_y / frames_to_impact))

            # Much gentler steering (about 1/4th the previous pull strength)
            proximity = 1.0 - (dist_x / magnet_zone_x)
            turn_rate = min(0.10, (crit_magnet_pull * 0.022) * (0.4 + proximity))
            dy += (ideal_dy - dy) * turn_rate

        now = pygame.time.get_ticks()

        # Left paddle collision
        if pygame.sprite.collide_rect(Pong1, BallsInYoJaws) and dx < 0:
            BallsInYoJaws.rect.left = Pong1.rect.right
            dy = get_swing_dy(Pong1.vy)
            is_dashing = now < Pong1.dash_until
            dash_bonus = dash_bonus_mult if is_dashing else 0.0

            is_crit = BallsInYoJaws.rect.centery < Pong1.rect.top + crit_height
            if is_crit:
                dx *= -(1.15 + dash_bonus)
                spawn_crit_particles(
                    BallsInYoJaws.rect.centerx, BallsInYoJaws.rect.centery
                )
            else:
                dx *= -(1.10 + dash_bonus)

            # Check if the ball is now at full top speed (15.0)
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

        # Right paddle collision
        if pygame.sprite.collide_rect(Pong2, BallsInYoJaws) and dx > 0:
            BallsInYoJaws.rect.right = Pong2.rect.left
            dy = get_swing_dy(Pong2.vy)
            is_dashing = now < Pong2.dash_until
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

        # Cap max horizontal speed so the ball never tunnels through paddles
        dx = max(-15, min(15, dx))

        # Top & bottom wall bounce
        if BallsInYoJaws.rect.top < 0:
            BallsInYoJaws.rect.top = 0
            dy *= -1
        elif BallsInYoJaws.rect.bottom > win_height:
            BallsInYoJaws.rect.bottom = win_height
            dy *= -1

        # HUD: Score on left, Lives on right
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

        # Mini Dash Cooldown Bar under Score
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

        # Ball passed Player 1 -> Lose 1 Life!
        if BallsInYoJaws.rect.x < -50:
            last_sad = random.choice([s for s in sad_sounds if s != last_sad])
            if last_sad == sad_sounds[2]:  # Sad3.ogg (index 2)
                last_sad.play(maxtime=2000)
            else:
                last_sad.play()
            boo_sound.play()
            if popup_images:
                # Avoid immediate back-to-back repeats
                pool = (
                    [item for item in popup_images if item[1] != last_popup]
                    if len(popup_images) > 1
                    else popup_images
                )

                # Weight 10 for unseen images, Weight 1 for already-seen images
                weights = [10 if fname not in seen_popups else 1 for fname, _ in pool]
                picked_name, picked_img = random.choices(pool, weights=weights, k=1)[0]

                last_popup = picked_img
                active_popup = picked_img
                popup_start = pygame.time.get_ticks()

                # Record and save to disk if this was a brand-new image
                if picked_name not in seen_popups:
                    seen_popups.add(picked_name)
                    with open(SEEN_FILE, "w", encoding="utf-8") as f:
                        json.dump(list(seen_popups), f, indent=2)

            if shield_charges > 0:
                shield_charges -= 1
                BallsInYoJaws.rect.left = 20
                dx = abs(dx)  # Fires the ball right back at the bot!
                spawn_crit_particles(30, BallsInYoJaws.rect.centery)
                csound.play()
                continue  # Skips losing a life!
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
                bonus_active = False
                max_speed_bounces = 0

        # Ball passed Bot -> +1 Score, trigger 3-card draft every 3 points!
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

        target_alpha = (
            min(220, 35 + max_speed_bounces * 31) if max_speed_bounces > 0 else 0
        )

        if volley_alpha < target_alpha:
            volley_alpha = min(target_alpha, volley_alpha + 8)
        elif volley_alpha > target_alpha:
            volley_alpha = max(
                0, volley_alpha - 4
            )  # Smoothly fades out when max_speed_bounces hits 0!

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

        # Calculate how many afterimages to keep based on horizontal speed (0 at speed 3, up to ~18 at max speed)
        speed = abs(dx)
        max_trail = int((speed - 3.2) * 1.5)

        if max_trail > 0:
            ball_trail.append((BallsInYoJaws.rect.x, BallsInYoJaws.rect.y))
        else:
            ball_trail.clear()

        # Trim oldest positions so the trail length matches the current speed
        while len(ball_trail) > max_trail:
            ball_trail.pop(0)

        # Draw older positions fainter and newer positions brighter
        for i, pos in enumerate(ball_trail):
            alpha = int(((i + 1) / (len(ball_trail) + 1)) * 140)
            ghost = BallsInYoJaws.image.copy()
            ghost.set_alpha(alpha)
            window.blit(ghost, pos)

        BallsInYoJaws.reset(window)
        if bonus_active:
            bonus_ball.rect.x += bdx
            bonus_ball.rect.y += bdy

            if bonus_ball.rect.top < 0 or bonus_ball.rect.bottom > win_height:
                bdy *= -1

            if pygame.sprite.collide_rect(Pong1, bonus_ball) and bdx < 0:
                bonus_ball.rect.left = Pong1.rect.right
                bdx *= -1.12
                bdy = get_swing_dy(Pong1.vy)
                ssound.play()

            if pygame.sprite.collide_rect(Pong2, bonus_ball) and bdx > 0:
                bonus_ball.rect.right = Pong2.rect.left
                bdx *= -1.12
                bdy = get_swing_dy(Pong2.vy)
                ssound.play()

            if bonus_ball.rect.x < -50:
                bonus_active = False
                lives = min(10, lives + bonus_life_reward)
                cheer_sound.play()
                spawn_crit_particles(30, bonus_ball.rect.centery)
            elif bonus_ball.rect.x > win_width + 10:
                bonus_active = False
                Pscore1 += bonus_score_reward
                cheer_sound.play()
                spawn_crit_particles(win_width - 30, bonus_ball.rect.centery)

                if Pscore1 >= next_draft_score:
                    next_draft_score += 3
                    available_cards = [
                        c
                        for c in UPGRADE_POOL
                        if not (c["id"] == "crit_zone" and crit_height >= 140)
                        and not (c["id"] == "dash_cd" and dash_cd_ms <= 400)
                        and not (
                            c["id"] == "bot_nerf" and bot_react_x >= win_width - 230
                        )
                        and not (c["id"] == "crit_magnet" and crit_magnet_pull > 0)
                    ]

                    draft_choices = roll_draft_cards(available_cards, 3)
                    drafting = True

            else:
                bonus_ball.reset(window)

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

    if music_state == "playing":
        np_text = t["now_playing"].format(song=current_song_name)
    else:
        np_text = t["switching"]

    draw_shadow_text(
        window,
        np_text,
        small_font,
        (220, 220, 220),
        (40, 40, 40),
        (win_width // 2, win_height - 16),
        offset=1,
    )

    pygame.display.update()
    clock.tick(FPS)
    