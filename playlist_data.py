import os

import pygame

SONGS = [
    ("FFS.ogg", "SeyNoe - FFS"),
    ("JET.ogg", "SeyNoe - J e t"),
    ("Najimi.ogg", "Goreshit - Najimi Breakers"),
    ("DoingItWrong.ogg", "MIMIDEATH - doing it wrong"),
    ("when_you_drink.ogg", "SeyNoe - when you drink the mountain dew in club boates"),
    ("discord_kitten.ogg", "SeyNoe - discord kitten"),
    ("JAPANESE_GO_BO_LIN.ogg", "SeyNoe - JAPANESE GO BO LIN"),
    ("wildchild_hurricane.ogg", "SeyNoe - wildchild hurricane"),
    ("Missed(Bootleg).ogg", "SeyNoe - DJ Delph - Missed (Bootleg)"),
    ("PROJECTILE.ogg", "SeyNoe - PROJECTILE (SWAGCOMP)"),
    ("bell.ogg", "SeyNoe - bell"),
    ("drakecore.ogg", "SeyNoe - drakecore special"),
    ("chemistry.ogg", "SeyNoe - chemistry"),
    ("BLE.ogg", "SeyNoe - big loser energy"),
    ("3DAYS.ogg", "Waqq2669 - IN 3 DAYS I WILL DIE"),
    ("RUREADY.ogg", "Waqq2669 - RU READY"),
    ("hardhop.ogg", "BANDETTO - hard hop 9th system (SSR ver.)"),
    ("Batmeats.ogg", "Rotteen - Batmeats (HappyUnicorn cut ver.)"),
    ("TRP.ogg", "Emoticon - The Right Place (HappyUnicorn cut ver.)"),
    ("Bumblefuck.ogg", "Renard - Bumblefuck"),
    ("LOONYLEGS.ogg", "4lung - DR. LOONYLEGS GETS E COLI AND DIES")
]

def load_song_pair(index):
    fname, title = SONGS[index]
    clear_snd = pygame.mixer.Sound(os.path.join("music", "normal", fname))
    muf_snd = pygame.mixer.Sound(os.path.join("music", "muffled", fname))
    return clear_snd, muf_snd, title
