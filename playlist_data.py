import os

import pygame

SONGS = [
    ("FFS.ogg", "FFSMUF.ogg", "SeyNoe - FFS"),
    ("JET.ogg", "JETMUF.ogg", "SeyNoe - J e t"),
    ("Najimi.ogg", "NajimiMUF.ogg", "Goreshit - Najimi Breakers"),
    ("DoingItWrong.ogg", "DoingItWrongMUF.ogg", "MIMIDEATH - doing it wrong"),
    ("when_you_drink.ogg", "when_you_drinkMUF.ogg", "SeyNoe - when you drink the mountain dew in club boates"),
    ("discord_kitten.ogg", "discord_kittenMUF.ogg", "SeyNoe - discord kitten"),
    ("JAPANESE_GO_BO_LIN.ogg", "JAPANESE_GO_BO_LINMUF.ogg", "SeyNoe - JAPANESE GO BO LIN"),
    ("wildchild_hurricane.ogg", "wildchild_hurricaneMUF.ogg", "SeyNoe - wildchild hurricane"),
    ("Missed(Bootleg).ogg", "Missed(Bootleg)MUF.ogg", "SeyNoe - DJ Delph - Missed (Bootleg)"),
    ("PROJECTILE.ogg", "PROJECTILEMUF.ogg", "SeyNoe - PROJECTILE (SWAGCOMP)"),
    ("bell.ogg", "bellMUF.ogg", "SeyNoe - bell"),
    ("drakecore.ogg", "drakecoreMUF.ogg", "SeyNoe - drakecore special"),
    ("chemistry.ogg", "chemistryMUF.ogg", "SeyNoe - chemistry"),
    ("BLE.ogg", "BLEMUF.ogg", "SeyNoe - big loser energy"),
    ("3DAYS.ogg", "3DAYSMUF.ogg", "Waqq2669 - IN 3 DAYS I WILL DIE"),
    ("RUREADY.ogg", "RUREADYMUF.ogg", "Waqq2669 - RU READY"),
    ("hardhop.ogg", "hardhopMUF.ogg", "BANDETTO - hard hop 9th system (SSR ver.)"),
    ("Batmeats.ogg", "BatmeatsMUF.ogg", "Rotteen - Batmeats (HappyUnicorn cut ver.)"),
    ("TRP.ogg", "TRPMUF.ogg", "Emoticon - The Right Place (HappyUnicorn cut ver.)"),
    ("Bumblefuck.ogg", "BumblefuckMUF.ogg", "Renard - Bumblefuck")
]

def load_playlist():
    return [
        (
            pygame.mixer.Sound(os.path.join("music", "normal", clear_file)),
            pygame.mixer.Sound(os.path.join("music", "muffled", muf_file)),
            title,
        )
        for clear_file, muf_file, title in SONGS
    ]