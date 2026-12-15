import math
import os
import random
import sys

import pygame

RESOURCE_DIR = (
    sys._MEIPASS
    if getattr(sys, "frozen", False)
    else os.path.dirname(os.path.abspath(__file__))
)


def draw_shadow_text(
    window, text, font_obj, color, shadow_color, center_pos, offset=2, line_spacing=5
):
    lines = text.split("\n")
    line_height = font_obj.get_height() + line_spacing
    total_height = line_height * len(lines) - line_spacing
    start_y = center_pos[1] - total_height // 2 + font_obj.get_height() // 2

    for i, line in enumerate(lines):
        y = start_y + i * line_height
        shadow_surf = font_obj.render(line, True, shadow_color)
        shadow_rect = shadow_surf.get_rect(center=(center_pos[0] + offset, y + offset))
        window.blit(shadow_surf, shadow_rect)

        main_surf = font_obj.render(line, True, color)
        main_rect = main_surf.get_rect(center=(center_pos[0], y))
        window.blit(main_surf, main_rect)


class GameSprite(pygame.sprite.Sprite):
    def __init__(self, player_image, player_x, player_y, size_x, size_y, player_speed):
        super().__init__()
        img_path = (
            player_image
            if os.path.isabs(player_image)
            else os.path.join(RESOURCE_DIR, "sprites", player_image)
        )
        self.image = pygame.transform.scale(
            pygame.image.load(img_path).convert_alpha(), (size_x, size_y)
        )

        self.speed = player_speed
        self.rect = self.image.get_rect()
        self.rect.x = player_x
        self.rect.y = player_y

    def reset(self, window):
        window.blit(self.image, (self.rect.x, self.rect.y))


class Player(GameSprite):
    def __init__(
        self,
        player_image,
        player_x,
        player_y,
        size_x,
        size_y,
        player_speed,
        net_offset=18,
        net_width=60,
    ):
        super().__init__(player_image, player_x, player_y, size_x, size_y, player_speed)
        self.base_speed = player_speed
        self.dash_until = 0
        self.dash_cooldown_until = 0
        self.afterimages = []
        self.net_offset = net_offset
        self.net_width = net_width
        self.vy = 0
        self.feint_until = 0
        self.feint_dir = 0

    def trigger_dash(self, dash_cd_ms, dash_sound):
        now = pygame.time.get_ticks()
        if now >= self.dash_cooldown_until:
            self.dash_until = now + 500
            self.dash_cooldown_until = now + dash_cd_ms
            dash_sound.play()

    def get_current_speed(self):
        if pygame.time.get_ticks() < self.dash_until:
            return self.base_speed * 2
        return self.base_speed

    def update_l(self, win_height, controls):
        keys = pygame.key.get_pressed()
        current_speed = self.get_current_speed()
        self.vy = 0
        if (keys[controls["up"]] or keys[pygame.K_UP]) and self.rect.y > -10:
            self.rect.y -= current_speed
            self.vy = -1
        if (
            keys[controls["down"]] or keys[pygame.K_DOWN]
        ) and self.rect.y < win_height - 100:
            self.rect.y += current_speed
            self.vy = 1

    def update_ai(
        self, ball, dx, bot_react_x, win_width, win_height, dash_sound, bonus_balls=None
    ):
        now = pygame.time.get_ticks()
        self.vy = 0

        target_ball = None
        target_dx = 0
        if dx > 0 and ball.rect.x > bot_react_x:
            target_ball = ball
            target_dx = dx
        if bonus_balls:
            for b in bonus_balls:
                b_spr = b["sprite"]
                if b["dx"] > 0 and b_spr.rect.x > bot_react_x:  # noqa: SIM102
                    if target_ball is None or b_spr.rect.x > target_ball.rect.x:
                        target_ball = b_spr
                        target_dx = b["dx"]

        if target_ball is not None:
            aim_y = self.rect.top + 40
            distance = target_ball.rect.centery - aim_y
            current_speed = self.get_current_speed()

            if (
                target_ball.rect.x > win_width - 150
                and abs(distance) < 40
                and now > self.feint_until + 600
                and random.random() < 0.45
            ):
                self.feint_until = now + 120
                self.feint_dir = random.choice([-1, 1])

            if now < self.feint_until:
                if self.feint_dir == -1 and self.rect.y > -10:
                    self.rect.y -= current_speed
                    self.vy = -1
                elif self.feint_dir == 1 and self.rect.y < win_height - 100:
                    self.rect.y += current_speed
                    self.vy = 1
                return

            if (
                abs(distance) > 75 or abs(target_dx) >= 12
            ) and now > self.dash_cooldown_until:
                self.dash_until = now + 450
                self.dash_cooldown_until = now + 1600
                dash_sound.play()

            if distance < -15 and self.rect.y > -10:
                self.rect.y -= current_speed
                self.vy = -1
            elif distance > 15 and self.rect.y < win_height - 100:
                self.rect.y += current_speed
                self.vy = 1
        else:
            beat_step = (now // 350) % 2
            if beat_step == 0 and self.rect.y > 40:
                self.rect.y -= self.base_speed * 0.9
                self.vy = -1
            elif beat_step == 1 and self.rect.y < win_height - 190:
                self.rect.y += self.base_speed * 0.9
                self.vy = 1

    def reset(self, window, ball_speed=0, crit_h=80):
        now = pygame.time.get_ticks()
        pad = 4
        combined_img = pygame.Surface(
            (self.rect.width + pad * 2, self.rect.height + pad * 2), pygame.SRCALPHA
        )
        combined_img.blit(self.image, (pad, pad))

        crit_zone = pygame.Surface((self.net_width, crit_h), pygame.SRCALPHA)
        crit_zone.fill((255, 215, 0, 70))
        combined_img.blit(crit_zone, (self.net_offset + pad, pad))
        pygame.draw.rect(
            combined_img,
            (255, 215, 0),
            (self.net_offset + pad, pad, self.net_width, crit_h),
            2,
        )

        tilt_angle = math.sin(now * 0.009) * 10
        rotated_img = pygame.transform.rotate(combined_img, tilt_angle)
        rotated_rect = rotated_img.get_rect(center=self.rect.center)

        shake_intensity = max(0, int((ball_speed - 5.5) * 0.75))
        shake_x = (
            random.randint(-shake_intensity, shake_intensity)
            if shake_intensity > 0
            else 0
        )
        shake_y = (
            random.randint(-shake_intensity, shake_intensity)
            if shake_intensity > 0
            else 0
        )
        draw_pos = (rotated_rect.x + shake_x, rotated_rect.y + shake_y)

        if now < self.dash_until:
            self.afterimages.append([rotated_img, draw_pos, 140])

        for ghost in self.afterimages[:]:
            ghost_copy = ghost[0].copy()
            ghost_copy.set_alpha(ghost[2])
            window.blit(ghost_copy, ghost[1])
            ghost[2] -= 12
            if ghost[2] <= 0:
                self.afterimages.remove(ghost)

        window.blit(rotated_img, draw_pos)
