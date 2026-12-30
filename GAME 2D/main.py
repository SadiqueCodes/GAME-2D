import os
import sys
import json
import math
import random
import asyncio
from collections import defaultdict
import pygame
import mp_net
import mp_game
try:
    import platform as _platform
    IS_WEB = sys.platform == "emscripten"
    IS_TOUCH_DEVICE = bool(
        _platform.window.matchMedia("(pointer: coarse)").matches
    ) if IS_WEB else False
except Exception:
    IS_WEB = False
    IS_TOUCH_DEVICE = False

# ---------------------------------------------------------------------------
# Initialization & Paths
# ---------------------------------------------------------------------------
pygame.init()
# Native 48 kHz matches browser Web Audio hardware; all bundled .wav files are
# 48 kHz PCM decoded straight from the original sources (no lossy re-encoding,
# no runtime resampling, no Vorbis grain, seamless loop fades).
try:
    pygame.mixer.init(frequency=48000, size=-16, channels=2, buffer=2048)
except pygame.error:
    try:
        pygame.mixer.init()
    except pygame.error:
        pass
AUDIO_AVAILABLE = pygame.mixer.get_init() is not None
if AUDIO_AVAILABLE:
    try:
        pygame.mixer.set_num_channels(16)
    except pygame.error:
        pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def asset_path(*parts):
    return os.path.join(BASE_DIR, *parts)


MP_BUILD = "mp12"
MP_DEBUG = False
if IS_WEB:
    try:
        MP_DEBUG = "mpdebug=1" in str(_platform.window.location.search)
    except Exception:
        MP_DEBUG = False
WIDTH = 1000
HEIGHT = 600
GROUND_Y = 340
FPS = 60 if IS_WEB else 120

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("THE LAST KNIGHT")

# ---------------------------------------------------------------------------
# Colors & Fonts (pre-created once for smooth frame times)
# ---------------------------------------------------------------------------
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
GOLD = (240, 195, 80)
GOLD_BRIGHT = (255, 225, 120)
CRIMSON = (205, 55, 65)
EMERALD = (55, 205, 95)
SKY_BLUE = (100, 180, 245)
SLATE_BG = (16, 18, 28)
PANEL_BG = (22, 24, 36)
PANEL_BORDER = (95, 105, 135)
MUTED_TEXT = (175, 182, 200)


def make_font(names, size, bold=False):
    for name in names:
        font = pygame.font.SysFont(name, size, bold=bold)
        if font:
            return font
    return pygame.font.SysFont(None, size, bold=bold)


title_font = make_font(["Engravers MT", "Georgia", "Times New Roman"], 58, bold=True)
subtitle_font = make_font(["Georgia", "Arial"], 20, bold=True)
menu_title_font = make_font(["Engravers MT", "Georgia", "Arial"], 42, bold=True)
button_font = make_font(["Georgia", "Arial"], 24, bold=True)
health_font = make_font(["Engravers MT", "Arial"], 28, bold=True)
score_font = make_font(["Engravers MT", "Arial"], 32, bold=True)
high_font = make_font(["Arial"], 14, bold=True)
hud_small_font = make_font(["Arial"], 15, bold=True)
hint_font = make_font(["Arial"], 16, bold=False)
popup_font = make_font(["Arial"], 20, bold=True)
gameover_score_font = make_font(["Engravers MT", "Georgia", "Arial"], 46, bold=True)
gameover_high_font = make_font(["Arial"], 24, bold=True)

# ---------------------------------------------------------------------------
# Helpers for High Score & Settings
# ---------------------------------------------------------------------------
HIGHSCORE_FILE = asset_path("highscore.json")


def _web_storage():
    if not IS_WEB:
        return None
    try:
        import platform
        return platform.window.localStorage
    except Exception:
        return None


def load_high_score():
    storage = _web_storage()
    if storage is not None:
        try:
            saved = storage.getItem("last_knight_high_score")
            if saved is not None:
                return int(saved)
        except Exception:
            pass
    try:
        with open(HIGHSCORE_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)
            return int(data.get("high_score", 0))
    except (FileNotFoundError, json.JSONDecodeError, ValueError, TypeError):
        return 0


def save_high_score(value):
    storage = _web_storage()
    if storage is not None:
        try:
            storage.setItem("last_knight_high_score", str(int(value)))
        except Exception:
            pass
    try:
        with open(HIGHSCORE_FILE, "w", encoding="utf-8") as file:
            json.dump({"high_score": int(value)}, file)
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Load Assets (done cleanly with BASE_DIR)
# ---------------------------------------------------------------------------
def load_frames(sheet, count, w, h, y_offset, scale=(192, 128)):
    frames = []
    for i in range(count):
        frame = sheet.subsurface(pygame.Rect(i * w, y_offset, w, h)).copy()
        frame = pygame.transform.scale(frame, scale)
        frames.append(frame)
    return frames


background = pygame.image.load(asset_path("background", "backgroundgame.png")).convert_alpha()
background = pygame.transform.scale(background, (WIDTH, HEIGHT))

start_menu_bg = pygame.image.load(asset_path("background", "start_menu.jpg")).convert()
start_menu_bg = pygame.transform.scale(start_menu_bg, (WIDTH, HEIGHT))

# Seamlessly hide the baked-in START button (around 414, 266, 170, 68) on start_menu.jpg
_patch_rect = pygame.Rect(408, 260, 184, 78)
_left_strip = pygame.transform.smoothscale(
    start_menu_bg.subsurface(pygame.Rect(380, _patch_rect.y, 28, _patch_rect.height)),
    (_patch_rect.width, _patch_rect.height),
)
_right_strip = pygame.transform.smoothscale(
    start_menu_bg.subsurface(pygame.Rect(592, _patch_rect.y, 28, _patch_rect.height)),
    (_patch_rect.width, _patch_rect.height),
).convert_alpha()
for _px in range(_patch_rect.width):
    _a = int(255 * (_px / max(1, _patch_rect.width - 1)))
    _right_strip.fill((255, 255, 255, _a), rect=pygame.Rect(_px, 0, 1, _patch_rect.height), special_flags=pygame.BLEND_RGBA_MULT)
start_menu_bg.blit(_left_strip, _patch_rect.topleft)
start_menu_bg.blit(_right_strip, _patch_rect.topleft)

over_menu_bg = pygame.image.load(asset_path("background", "over_menu.jpg")).convert()
over_menu_bg = pygame.transform.scale(over_menu_bg, (WIDTH, HEIGHT))

character_sheet = pygame.image.load(asset_path("background", "Character1.png")).convert_alpha()
idle_frames = load_frames(character_sheet, 4, 48, 32, 0)
walk_frames = load_frames(character_sheet, 4, 48, 32, 64)
attack_frames = load_frames(character_sheet, 9, 48, 32, 224)
dash_frames = load_frames(character_sheet, 15, 48, 32, 256)

# Playable Character Packs (Original Knight + 12 Top-Down Heroes)
CHARACTER_PACKS = [
    {"id": "classic", "name": "Last Knight", "type": "classic"},
    {"id": "archer", "name": "Archer", "type": "hero"},
    {"id": "berserker", "name": "Berserker", "type": "hero"},
    {"id": "brawler", "name": "Brawler", "type": "hero"},
    {"id": "gunner", "name": "Gunner", "type": "hero"},
    {"id": "gunslinger", "name": "Gunslinger", "type": "hero"},
    {"id": "knight", "name": "Knight", "type": "hero"},
    {"id": "mage", "name": "Mage", "type": "hero"},
    {"id": "mechanic", "name": "Mechanic", "type": "hero"},
    {"id": "medic", "name": "Medic", "type": "hero"},
    {"id": "rogue", "name": "Rogue", "type": "hero"},
    {"id": "spearman", "name": "Spearman", "type": "hero"},
    {"id": "warden", "name": "Warden", "type": "hero"},
]
_loaded_char_cache = {}


def get_character_pack(idx):
    if idx in _loaded_char_cache:
        return _loaded_char_cache[idx]
    pack = CHARACTER_PACKS[idx]
    if pack["type"] == "classic":
        data = {
            "idle": idle_frames,
            "walk": walk_frames,
            "attack": attack_frames,
            "dash": dash_frames,
            "offset": (0, 0),
        }
    else:
        cdir = asset_path("background", "top-down-heroes-v3.0", "characters", pack["id"])

        def _load_hero_row(fname):
            sheet = pygame.image.load(os.path.join(cdir, fname)).convert_alpha()
            count = max(1, sheet.get_width() // 128)
            # Row 2 (y=256) is right-facing; flip handles left-facing
            return load_frames(sheet, count, 128, 128, 256, scale=(300, 300))

        data = {
            "idle": _load_hero_row("idle.png"),
            "walk": _load_hero_row("walk.png"),
            "attack": _load_hero_row("attack.png"),
            "dash": _load_hero_row("run.png"),
            "offset": (-54, -98),
        }
    _loaded_char_cache[idx] = data
    return data


selected_character_idx = 0
player_sprite_offset = (0, 0)

skeleton_idle_sheet = pygame.image.load(asset_path("background", "idle.png")).convert_alpha()
skeleton_walk_sheet = pygame.image.load(asset_path("background", "walk.png")).convert_alpha()
skeleton_attack_sheet = pygame.image.load(asset_path("background", "attack.png")).convert_alpha()
skeleton_die_sheet = pygame.image.load(asset_path("background", "die.png")).convert_alpha()

idle_skeleton = load_frames(skeleton_idle_sheet, 8, 96, 64, 0)
walk_skeleton = load_frames(skeleton_walk_sheet, 10, 96, 64, 0)
attack_skeleton = load_frames(skeleton_attack_sheet, 9, 96, 64, 0)
die_skeleton = load_frames(skeleton_die_sheet, 13, 96, 64, 0)

# Dragon Lord Boss Assets
_dragon_dir = asset_path("background", "END_USER_DRAGON_LORD_BASIC")
_dragon_sheets = os.path.join(_dragon_dir, "Spritesheets")
dragon_idle_frames = load_frames(
    pygame.image.load(os.path.join(_dragon_sheets, "dragon_lord_idle_basic_74x74.png")).convert_alpha(),
    4, 74, 74, 0, scale=(178, 178),
)
dragon_walk_frames = load_frames(
    pygame.image.load(os.path.join(_dragon_sheets, "dragon_lord_walk_basic_74x74.png")).convert_alpha(),
    8, 74, 74, 0, scale=(178, 178),
)
dragon_attack_frames = load_frames(
    pygame.image.load(os.path.join(_dragon_sheets, "dragon_lord_attack_arms_90x70.png")).convert_alpha(),
    16, 90, 70, 0, scale=(216, 168),
)
dragon_hurt_frames = load_frames(
    pygame.image.load(os.path.join(_dragon_sheets, "dragon_lord_hurt_basic_130x130.png")).convert_alpha(),
    5, 130, 130, 0, scale=(312, 312),
)
dragon_death_frames = load_frames(
    pygame.image.load(os.path.join(_dragon_sheets, "dragon_lord_death_160x160.png")).convert_alpha(),
    36, 160, 160, 0, scale=(384, 384),
)
dragon_portrait = pygame.transform.smoothscale(
    pygame.image.load(os.path.join(_dragon_dir, "dragon_lord_portrait_64x64.png")).convert_alpha(),
    (48, 48),
)

# Subtle crimson edge vignette for boss fights
boss_vignette = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
pygame.draw.rect(boss_vignette, (120, 12, 24, 48), (0, 0, WIDTH, HEIGHT), width=28)
pygame.draw.rect(boss_vignette, (90, 8, 18, 75), (0, 0, WIDTH, HEIGHT), width=12)

slash_sound = None
boss_growl_sound = None
hero_hit_sound = None
boss_hit_sound = None
_sfx_last_played = {}
_audio_watchdog_timer = 0.0


def _load_sfx(filename_stem):
    # Uncompressed 48 kHz WAV avoids lossy re-encoding grain in the browser's
    # Web Audio decoder; .ogg/.mp3 remain only as fallbacks.
    for ext in ("wav", "ogg", "mp3"):
        try:
            s = pygame.mixer.Sound(asset_path("background", f"{filename_stem}.{ext}"))
            s.set_volume(0.6)
            return s
        except Exception:
            continue
    return None


if AUDIO_AVAILABLE:
    _music_loaded = False
    for _ext in ("wav", "ogg", "mp3"):
        try:
            pygame.mixer.music.load(asset_path("background", f"background_music.{_ext}"))
            pygame.mixer.music.set_volume(0.6)
            pygame.mixer.music.play(-1)
            _music_loaded = True
            break
        except Exception:
            continue

    slash_sound = _load_sfx("dragon-studio-violent-sword-slice-2-393841")
    boss_growl_sound = _load_sfx("dragon-studio-monster-growl-390285")
    hero_hit_sound = _load_sfx("universfield-dramatic-death-collapse-352720")
    boss_hit_sound = _load_sfx("phatphrogstudio-monster-demon-voice-death-defeat-scream-582531")


def play_sfx(sound, restart=False, min_gap=0.05):
    if not AUDIO_AVAILABLE or sound is None or settings["muted"] or settings["volume"] <= 0.0:
        return
    now = pygame.time.get_ticks() * 0.001
    key = id(sound)
    if restart and now - _sfx_last_played.get(key, -10.0) < min_gap:
        return
    _sfx_last_played[key] = now
    sound.set_volume(settings["volume"])
    try:
        if restart:
            sound.stop()
        sound.play()
    except pygame.error:
        pass


def ensure_audio_running(dt):
    """Restart music if browser audio unlocked after boot or mixer stopped."""
    global _audio_watchdog_timer
    if not AUDIO_AVAILABLE:
        return
    _audio_watchdog_timer += dt
    if _audio_watchdog_timer < 0.5:
        return
    _audio_watchdog_timer = 0.0
    apply_audio_settings()
    try:
        if not pygame.mixer.music.get_busy():
            pygame.mixer.music.play(-1)
    except pygame.error:
        pass

# ---------------------------------------------------------------------------
# Visual Effects: Particles, Floating Popups, Afterimages, Screen Shake
# ---------------------------------------------------------------------------
class Particle:
    def __init__(self, x, y, vx, vy, radius, color, life, gravity=0.0):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.radius = radius
        self.color = color
        self.life = life
        self.max_life = life
        self.gravity = gravity

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += self.gravity * dt
        self.life -= dt

    def draw(self, surf, ox=0, oy=0):
        if self.life <= 0:
            return
        alpha = max(0, min(255, int(255 * (self.life / self.max_life))))
        r = max(1, int(self.radius * (0.4 + 0.6 * (self.life / self.max_life))))
        dot = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
        pygame.draw.circle(dot, (*self.color, alpha), (r + 1, r + 1), r)
        surf.blit(dot, (int(self.x + ox) - r - 1, int(self.y + oy) - r - 1))


class FloatingText:
    def __init__(self, x, y, text, color=GOLD_BRIGHT):
        self.x = x
        self.y = y
        self.text = text
        self.color = color
        self.life = 0.85
        self.max_life = 0.85

    def update(self, dt):
        self.y -= 48 * dt
        self.life -= dt

    def draw(self, surf, ox=0, oy=0):
        if self.life <= 0:
            return
        alpha = max(0, min(255, int(255 * (self.life / self.max_life))))
        rendered = popup_font.render(self.text, True, self.color)
        rendered.set_alpha(alpha)
        rect = rendered.get_rect(center=(int(self.x + ox), int(self.y + oy)))
        surf.blit(rendered, rect)


class Afterimage:
    def __init__(self, image, x, y):
        self.image = image.copy()
        self.x = x
        self.y = y
        self.life = 0.22
        self.max_life = 0.22

    def update(self, dt):
        self.life -= dt

    def draw(self, surf, ox=0, oy=0):
        if self.life <= 0:
            return
        alpha = int(120 * (self.life / self.max_life))
        self.image.set_alpha(alpha)
        surf.blit(self.image, (int(self.x + ox), int(self.y + oy)))


class AmbientEmbers:
    """Floating background embers for menus, loading screen, and arena."""

    def __init__(self, count=36):
        self.embers = []
        for _ in range(count):
            self.embers.append(self._spawn(random_y=True))

    def _spawn(self, random_y=False):
        return {
            "x": random.uniform(0, WIDTH),
            "y": random.uniform(0, HEIGHT) if random_y else HEIGHT + random.uniform(5, 40),
            "vx": random.uniform(-18, 18),
            "vy": random.uniform(-55, -20),
            "r": random.uniform(1.5, 3.6),
            "alpha": random.randint(90, 210),
            "phase": random.uniform(0, math.tau),
            "color": random.choice([(255, 190, 85), (255, 130, 60), (240, 215, 140)]),
        }

    def update(self, dt):
        for e in self.embers:
            e["phase"] += dt * 2.5
            e["x"] += (e["vx"] + math.sin(e["phase"]) * 12) * dt
            e["y"] += e["vy"] * dt
            if e["y"] < -10 or e["x"] < -20 or e["x"] > WIDTH + 20:
                new_e = self._spawn(random_y=False)
                e.update(new_e)

    def draw(self, surf):
        for e in self.embers:
            r = max(1, int(e["r"]))
            dot = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
            pygame.draw.circle(dot, (*e["color"], e["alpha"]), (r + 1, r + 1), r)
            surf.blit(dot, (int(e["x"]) - r - 1, int(e["y"]) - r - 1))


class Pickup:
    """Collectible Heart (health) or Dash Orb (full dash meter) dropped in the arena."""

    FLOOR_Y = GROUND_Y + 94

    def __init__(self, x, kind):
        self.x = float(max(60, min(WIDTH - 60, x)))
        self.y = float(self.FLOOR_Y - 24)
        self.vy = -210.0
        self.kind = kind  # "heart" or "dash"
        self.phase = random.uniform(0, math.tau)
        self.life = 18.0
        self.alive = True
        self.rect = pygame.Rect(int(self.x) - 20, int(self.y) - 20, 40, 40)

    def update(self, dt):
        self.phase += dt * 4.5
        self.life -= dt
        if self.life <= 0:
            self.alive = False
            return

        if self.y < self.FLOOR_Y or self.vy < 0:
            self.vy += 880.0 * dt
            self.y += self.vy * dt
            if self.y >= self.FLOOR_Y:
                self.y = float(self.FLOOR_Y)
                self.vy = 0.0

        bob = math.sin(self.phase) * 5.0
        self.rect.center = (int(self.x), int(self.y + bob))

    def draw(self, surf, ox=0, oy=0):
        if not self.alive:
            return
        # Blink gently in final 3 seconds
        if self.life < 3.0 and int(self.life * 8) % 2 == 0:
            return

        cx = int(self.rect.centerx + ox)
        cy = int(self.rect.centery + oy)
        pulse = 1.0 + 0.14 * math.sin(self.phase * 1.4)

        if self.kind == "heart":
            glow_r = int(24 * pulse)
            glow = pygame.Surface((glow_r * 2, glow_r * 2), pygame.SRCALPHA)
            pygame.draw.circle(glow, (235, 60, 85, 85), (glow_r, glow_r), glow_r)
            surf.blit(glow, (cx - glow_r, cy - glow_r))

            # Heart shape
            r = 8
            pygame.draw.circle(surf, CRIMSON, (cx - 6, cy - 3), r)
            pygame.draw.circle(surf, CRIMSON, (cx + 6, cy - 3), r)
            pygame.draw.polygon(surf, CRIMSON, [(cx - 14, cy - 1), (cx + 14, cy - 1), (cx, cy + 13)])
            pygame.draw.circle(surf, (255, 165, 180), (cx - 7, cy - 5), 3)
        else:
            glow_r = int(24 * pulse)
            glow = pygame.Surface((glow_r * 2, glow_r * 2), pygame.SRCALPHA)
            pygame.draw.circle(glow, (80, 195, 255, 95), (glow_r, glow_r), glow_r)
            surf.blit(glow, (cx - glow_r, cy - glow_r))

            pygame.draw.circle(surf, SKY_BLUE, (cx, cy), 14)
            pygame.draw.circle(surf, WHITE, (cx, cy), 14, 2)
            # Lightning bolt inside orb
            bolt = [
                (cx + 2, cy - 9),
                (cx - 5, cy + 1),
                (cx, cy + 1),
                (cx - 2, cy + 9),
                (cx + 5, cy - 1),
                (cx, cy - 1),
            ]
            pygame.draw.polygon(surf, GOLD_BRIGHT, bolt)


# ---------------------------------------------------------------------------
# Entities: Fighter & Skeleton (Delta-time driven, smooth physics)
# ---------------------------------------------------------------------------
class Fighter:
    def __init__(self, x, y):
        self.x = float(x)
        self.y = float(y)
        self.vx = 0.0
        self.vy = 0.0

        self.max_speed = 310.0
        self.accel = 2400.0
        self.friction = 2100.0
        self.gravity = 1950.0
        self.jump_velocity = -660.0
        self.on_ground = True
        self.coyote_timer = 0.0
        self.jump_buffer_timer = 0.0

        self.direction = 1
        self.animation_list = idle_frames
        self.frame_index = 0
        self.anim_timer = 0.0
        self.animation_cooldown = 0.12

        self.attacking = False
        self.attack_timer = 0.0
        self.attack_duration = 0.54  # 9 frames * 0.06s = crisp swing
        self.attack_active = False
        self.hit_enemies = set()

        self.body_hitbox = pygame.Rect(int(self.x) + 25, int(self.y) + 15, 80, 145)
        self.attack_hitbox = pygame.Rect(0, 0, 70, 60)

        self.dashing = False
        self.dash_kills = 0
        self.dash_speed = 760.0
        self.dash_duration = 0.34
        self.dash_cooldown = 2.5
        self.dash_timer = 0.0
        self.dash_cooldown_timer = self.dash_cooldown
        self.afterimage_timer = 0.0

        self.max_health = 100
        self.health = 100
        self.display_health = 100.0
        self.hurt_flash_timer = 0.0
        self.score = 0
        self.high_score = 0

        # Co-op additions (solo uses defaults, so solo behavior is identical)
        self.sprite_offset = (0, 0)
        self.hero_frames = {
            "idle": idle_frames,
            "walk": walk_frames,
            "attack": attack_frames,
            "dash": dash_frames,
        }
        self.anim_tag = "idle"
        self.char_idx = selected_character_idx
        self.dead = False
        self.fade_alpha = 255.0

    def reset(self):
        self.health = self.max_health
        self.display_health = float(self.max_health)
        self.score = 0
        self.dead = False
        self.fade_alpha = 255.0
        self.x = 100.0
        self.y = float(GROUND_Y)
        self.vx = 0.0
        self.vy = 0.0
        self.on_ground = True
        self.coyote_timer = 0.0
        self.jump_buffer_timer = 0.0
        self.direction = 1
        self.attacking = False
        self.attack_active = False
        self.attack_timer = 0.0
        self.hit_enemies.clear()
        self.dashing = False
        self.dash_kills = 0
        self.dash_timer = 0.0
        self.dash_cooldown_timer = self.dash_cooldown
        self.hurt_flash_timer = 0.0
        self.frame_index = 0
        self.anim_timer = 0.0
        self.animation_list = self.hero_frames["idle"]
        self.anim_tag = "idle"
        self.change_animation(self.hero_frames["idle"], cooldown=0.14)
        self.update_hitbox()

    def queue_jump(self):
        self.jump_buffer_timer = 0.12

    def start_attack(self):
        if not self.attacking and not self.dashing:
            self.attacking = True
            self.attack_timer = 0.0
            self.attack_active = True
            self.hit_enemies.clear()
            atk_frames = self.hero_frames["attack"]
            atk_cd = max(0.025, self.attack_duration / max(1, len(atk_frames)))
            self.change_animation(atk_frames, cooldown=atk_cd)
            play_sfx(slash_sound, restart=True)

    def start_dash(self):
        if not self.dashing and not self.attacking and self.dash_cooldown_timer >= self.dash_cooldown:
            self.dashing = True
            self.dash_kills = 0
            self.dash_timer = 0.0
            self.dash_cooldown_timer = 0.0
            self.afterimage_timer = 0.0
            self.change_animation(self.hero_frames["dash"], cooldown=0.035)

    def change_animation(self, animation, cooldown=0.12):
        if self.animation_list is not animation:
            self.animation_list = animation
            self.frame_index = 0
            self.anim_timer = 0.0
        self.animation_cooldown = cooldown
        for tag, frames in self.hero_frames.items():
            if animation is frames:
                self.anim_tag = tag
                break

    def update(self, dt, keys, particles, afterimages, touch_dir=0):
        # Smooth health bar interpolation
        self.display_health += (self.health - self.display_health) * min(1.0, dt * 10.0)
        if self.hurt_flash_timer > 0:
            self.hurt_flash_timer = max(0.0, self.hurt_flash_timer - dt)

        # Cooldowns & timers
        if self.dash_cooldown_timer < self.dash_cooldown:
            self.dash_cooldown_timer = min(self.dash_cooldown, self.dash_cooldown_timer + dt)

        if self.on_ground:
            self.coyote_timer = 0.10
        else:
            self.coyote_timer = max(0.0, self.coyote_timer - dt)

        if self.jump_buffer_timer > 0:
            self.jump_buffer_timer = max(0.0, self.jump_buffer_timer - dt)

        # Execute buffered jump
        if self.jump_buffer_timer > 0 and self.coyote_timer > 0 and not self.dashing:
            self.vy = self.jump_velocity
            self.on_ground = False
            self.coyote_timer = 0.0
            self.jump_buffer_timer = 0.0
            for _ in range(7):
                particles.append(
                    Particle(
                        self.x + 96 + random.uniform(-20, 20),
                        self.y + 122,
                        random.uniform(-90, 90),
                        random.uniform(-80, -10),
                        random.uniform(2.5, 4.5),
                        (210, 205, 190),
                        random.uniform(0.25, 0.45),
                        gravity=220.0,
                    )
                )

        # Dash state
        if self.dashing:
            self.dash_timer += dt
            progress = min(1.0, self.dash_timer / self.dash_duration)
            # Smooth ease-out burst
            ease = 1.0 - (progress * progress)
            self.vx = self.direction * (self.dash_speed * (0.35 + 0.65 * ease))
            self.x += self.vx * dt

            self.afterimage_timer += dt
            if self.afterimage_timer >= 0.045:
                self.afterimage_timer = 0.0
                img = self.animation_list[self.frame_index]
                if self.direction == -1:
                    img = pygame.transform.flip(img, True, False)
                sx, sy = self.sprite_offset
                afterimages.append(Afterimage(img, self.x + sx, self.y + sy))

            if self.dash_timer >= self.dash_duration:
                self.dashing = False
                self.vx = self.direction * 110.0
                self.change_animation(self.hero_frames["idle"], cooldown=0.13)
        else:
            # Horizontal movement (Arrow keys OR A/D OR mobile hold left/right)
            move_left = keys[pygame.K_LEFT] or keys[pygame.K_a] or touch_dir < 0
            move_right = keys[pygame.K_RIGHT] or keys[pygame.K_d] or touch_dir > 0
            move_dir = (1 if move_right else 0) - (1 if move_left else 0)

            if move_dir != 0:
                self.direction = move_dir
                self.vx += move_dir * self.accel * dt
                if abs(self.vx) > self.max_speed:
                    self.vx = math.copysign(self.max_speed, self.vx)
                if self.on_ground and not self.attacking:
                    self.change_animation(self.hero_frames["walk"], cooldown=0.10)
                if self.on_ground and random.random() < 0.18:
                    particles.append(
                        Particle(
                            self.x + 96 - self.direction * 18,
                            self.y + 122,
                            -self.direction * random.uniform(20, 60),
                            random.uniform(-35, -5),
                            random.uniform(2.0, 3.5),
                            (175, 168, 155),
                            random.uniform(0.2, 0.38),
                        )
                    )
            else:
                # Smooth friction deceleration
                decel = self.friction * dt
                if abs(self.vx) <= decel:
                    self.vx = 0.0
                else:
                    self.vx -= math.copysign(decel, self.vx)
                if self.on_ground and not self.attacking:
                    self.change_animation(self.hero_frames["idle"], cooldown=0.14)

            self.x += self.vx * dt

        # Fast-fall with DOWN / S
        if not self.on_ground and (keys[pygame.K_DOWN] or keys[pygame.K_s]):
            self.vy += self.gravity * 1.45 * dt

        # Vertical physics
        if not self.on_ground or self.vy != 0:
            self.vy += self.gravity * dt
            self.y += self.vy * dt
            if self.y >= GROUND_Y:
                if not self.on_ground and self.vy > 220:
                    for _ in range(6):
                        particles.append(
                            Particle(
                                self.x + 96 + random.uniform(-22, 22),
                                GROUND_Y + 122,
                                random.uniform(-85, 85),
                                random.uniform(-55, -10),
                                random.uniform(2.0, 4.0),
                                (190, 182, 165),
                                random.uniform(0.2, 0.35),
                            )
                        )
                self.y = float(GROUND_Y)
                self.vy = 0.0
                self.on_ground = True

        # Screen bounds
        if self.x < 0:
            self.x = 0.0
            self.vx = 0.0
        elif self.x > WIDTH - 192:
            self.x = float(WIDTH - 192)
            self.vx = 0.0

        # Attack timer
        if self.attacking:
            self.attack_timer += dt
            # Active hit window during the middle/end of the swing
            self.attack_active = 0.12 <= self.attack_timer <= self.attack_duration
            if self.attack_timer >= self.attack_duration:
                self.attacking = False
                self.attack_active = False
                self.change_animation(self.hero_frames["idle"], cooldown=0.14)

        # Animation frame advance
        self.anim_timer += dt
        while self.anim_timer >= self.animation_cooldown:
            self.anim_timer -= self.animation_cooldown
            self.frame_index += 1
            if self.frame_index >= len(self.animation_list):
                if self.attacking:
                    self.frame_index = len(self.animation_list) - 1
                else:
                    self.frame_index = 0

        self.update_hitbox()

    def update_hitbox(self):
        ix = int(self.x)
        iy = int(self.y)
        if self.direction == 1:
            self.body_hitbox.topleft = (ix + 25, iy + 15)
            self.attack_hitbox.width = max(40, (ix + 188) - self.body_hitbox.right)
            self.attack_hitbox.left = self.body_hitbox.right
        else:
            self.body_hitbox.topleft = (ix + 192 - 25 - self.body_hitbox.width, iy + 15)
            self.attack_hitbox.width = max(40, self.body_hitbox.left - (ix + 4))
            self.attack_hitbox.right = self.body_hitbox.left
        self.attack_hitbox.top = iy + 65

    def draw(self, surf, ox=0, oy=0):
        if self.dead and self.fade_alpha <= 0:
            return
        image = self.animation_list[self.frame_index]
        if self.direction == -1:
            image = pygame.transform.flip(image, True, False)
        if self.hurt_flash_timer > 0 and int(self.hurt_flash_timer * 20) % 2 == 0:
            tinted = image.copy()
            tinted.fill((255, 90, 90, 255), special_flags=pygame.BLEND_RGBA_MULT)
            image = tinted
        if self.dead and self.fade_alpha < 255:
            image = image.copy()
            image.set_alpha(int(self.fade_alpha))
        sx, sy = self.sprite_offset
        surf.blit(image, (int(self.x + sx + ox), int(self.y + sy + oy)))


def _nearest_fighter(targets, x):
    """Accept one Fighter or a list of Fighters; return the one closest to x."""
    if isinstance(targets, (list, tuple)):
        alive = [f for f in targets if not f.dead and f.health > 0]
        if alive:
            return min(alive, key=lambda f: abs((f.x + 96) - x))
        return targets[0]
    return targets


def record_high_score(value):
    """Only the host writes shared high score during co-op."""
    if mp_active and mp_net.net.role == "guest":
        return
    save_high_score(value)


class Skeleton:
    def __init__(self, x, y, speed_mult=1.0):
        self.x = float(x)
        self.y = float(y)
        self.speed = 118.0 * speed_mult
        self.direction = -1
        self.animation_list = idle_skeleton
        self.frame_index = 0
        self.anim_timer = 0.0
        self.animation_cooldown = 0.11

        self.attacking = False
        self.attack_timer = 0.0
        self.attack_duration = 0.85
        self.attack_cooldown = 1.65
        self.attack_cooldown_timer = self.attack_cooldown

        self.body_hitbox = pygame.Rect(0, 0, 76, 120)
        self.attack_hitbox = pygame.Rect(0, 0, 76, 60)
        self.alive = True
        self.hit_registered = False
        self.dying = False
        self.death_timer = 0.0
        self.death_duration = 1.05

    def change_animation(self, animation, cooldown=0.11):
        if self.animation_list is not animation:
            self.animation_list = animation
            self.frame_index = 0
            self.anim_timer = 0.0
        self.animation_cooldown = cooldown

    def start_death(self, player_obj, particles, popups):
        if not self.dying:
            self.dying = True
            self.death_timer = 0.0
            self.attacking = False
            self.change_animation(die_skeleton, cooldown=0.08)
            player_obj.score += 5
            if player_obj.score > player_obj.high_score:
                player_obj.high_score = player_obj.score
                record_high_score(player_obj.high_score)
            popups.append(FloatingText(self.x + 96, self.y + 30, "+5", GOLD_BRIGHT))
            for _ in range(10):
                particles.append(
                    Particle(
                        self.x + 96 + random.uniform(-25, 25),
                        self.y + 70 + random.uniform(-25, 25),
                        random.uniform(-140, 140),
                        random.uniform(-160, -20),
                        random.uniform(2.5, 4.8),
                        random.choice([(235, 235, 220), (240, 195, 80)]),
                        random.uniform(0.3, 0.6),
                        gravity=400.0,
                    )
                )

    def start_attack(self):
        if self.attack_cooldown_timer >= self.attack_cooldown:
            self.attacking = True
            self.attack_timer = 0.0
            self.attack_cooldown_timer = 0.0
            self.hit_registered = False
            self.change_animation(attack_skeleton, cooldown=0.095)

    def update_hitbox(self):
        ix = int(self.x)
        iy = int(self.y)
        if self.direction == 1:
            self.body_hitbox.topleft = (ix + 60, iy + 15)
            self.attack_hitbox.left = self.body_hitbox.right
        else:
            self.body_hitbox.topleft = (ix + 192 - 60 - self.body_hitbox.width, iy + 15)
            self.attack_hitbox.right = self.body_hitbox.left
        self.attack_hitbox.top = iy + 70

    def update(self, dt, player_obj):
        if self.dying:
            self.death_timer += dt
            if self.death_timer >= self.death_duration:
                self.alive = False
        else:
            if self.attack_cooldown_timer < self.attack_cooldown:
                self.attack_cooldown_timer += dt

            if self.attacking:
                self.attack_timer += dt
                if self.attack_timer >= self.attack_duration:
                    self.attacking = False
                    self.change_animation(idle_skeleton, cooldown=0.11)
            else:
                target = _nearest_fighter(player_obj, self.x + 96)
                distance = target.x - self.x
                self.direction = -1 if distance < 0 else 1
                if abs(distance) > 115:
                    self.x += self.speed * self.direction * dt
                    self.change_animation(walk_skeleton, cooldown=0.09)
                else:
                    self.change_animation(idle_skeleton, cooldown=0.11)
                    self.start_attack()

            self.update_hitbox()

        self.anim_timer += dt
        while self.anim_timer >= self.animation_cooldown:
            self.anim_timer -= self.animation_cooldown
            self.frame_index += 1
            if self.frame_index >= len(self.animation_list):
                if self.dying or self.attacking:
                    self.frame_index = len(self.animation_list) - 1
                else:
                    self.frame_index = 0

    def draw(self, surf, ox=0, oy=0):
        image = self.animation_list[self.frame_index]
        if self.direction == -1:
            image = pygame.transform.flip(image, True, False)
        surf.blit(image, (int(self.x + ox), int(self.y + oy)))


class DragonLord:
    """Boss enemy spawning after every 5 waves, scaled by boss tier and difficulty."""

    FOOT_Y = GROUND_Y + 128

    def __init__(self, x, tier, diff_cfg):
        self.foot_x = float(x)
        self.foot_y = float(self.FOOT_Y)
        self.tier = tier
        self.direction = -1

        self.max_hp = int(round((120 + (tier - 1) * 80) * diff_cfg["boss_hp_mult"]))
        self.hp = self.max_hp
        self.display_hp = float(self.max_hp)
        self.damage = int(round((10 + (tier - 1) * 2) * diff_cfg["boss_dmg_mult"]))
        self.speed = (105.0 + (tier - 1) * 12.0) * diff_cfg["speed_mult"]

        self.animation_list = dragon_idle_frames
        self.frame_index = 0
        self.anim_timer = 0.0
        self.animation_cooldown = 0.13

        self.attacking = False
        self.attack_timer = 0.0
        self.attack_duration = 0.96
        self.attack_cooldown = max(1.1, 1.85 - (tier - 1) * 0.12)
        self.attack_cooldown_timer = self.attack_cooldown
        self.hit_registered = False

        self.hurting = False
        self.hurt_timer = 0.0
        self.hurt_flash_timer = 0.0

        self.dying = False
        self.death_timer = 0.0
        self.death_duration = 1.62
        self.alive = True
        self.dash_hit_cooldown = 0.0

        self.body_hitbox = pygame.Rect(0, 0, 96, 148)
        self.attack_hitbox = pygame.Rect(0, 0, 95, 95)
        self.update_hitbox()

    def change_animation(self, animation, cooldown=0.12):
        if self.animation_list is not animation:
            self.animation_list = animation
            self.frame_index = 0
            self.anim_timer = 0.0
        self.animation_cooldown = cooldown

    def update_hitbox(self):
        fx = int(self.foot_x)
        fy = int(self.foot_y)
        self.body_hitbox.midbottom = (fx, fy)
        if self.direction == 1:
            self.attack_hitbox.midleft = (self.body_hitbox.right - 10, fy - 72)
        else:
            self.attack_hitbox.midright = (self.body_hitbox.left + 10, fy - 72)

    def take_damage(self, amount, player_obj, particles, popups):
        if self.dying or not self.alive:
            return
        self.hp = max(0, self.hp - amount)
        self.hurt_flash_timer = 0.22
        popups.append(FloatingText(self.foot_x, self.foot_y - 165, f"-{amount}", GOLD_BRIGHT))
        for _ in range(8):
            particles.append(
                Particle(
                    self.foot_x + random.uniform(-25, 25),
                    self.foot_y - 80 + random.uniform(-30, 30),
                    random.uniform(-140, 140),
                    random.uniform(-140, -10),
                    random.uniform(2.5, 4.5),
                    random.choice([CRIMSON, GOLD_BRIGHT]),
                    random.uniform(0.25, 0.5),
                    gravity=340.0,
                )
            )
        if self.hp <= 0:
            self.dying = True
            self.attacking = False
            self.hurting = False
            self.death_timer = 0.0
            self.change_animation(dragon_death_frames, cooldown=0.045)
            if boss_hit_sound is not None:
                boss_hit_sound.stop()
            play_sfx(boss_growl_sound, restart=True)
            bonus = 50 * self.tier
            player_obj.score += bonus
            if player_obj.score > player_obj.high_score:
                player_obj.high_score = player_obj.score
                record_high_score(player_obj.high_score)
            popups.append(FloatingText(self.foot_x, self.foot_y - 195, f"+{bonus}", GOLD_BRIGHT))
        else:
            play_sfx(boss_hit_sound, restart=True)
            if not self.attacking:
                self.hurting = True
                self.hurt_timer = 0.0
                self.change_animation(dragon_hurt_frames, cooldown=0.065)

    def start_attack(self):
        if self.attack_cooldown_timer >= self.attack_cooldown:
            self.attacking = True
            self.attack_timer = 0.0
            self.attack_cooldown_timer = 0.0
            self.hit_registered = False
            self.change_animation(dragon_attack_frames, cooldown=0.06)

    def update(self, dt, player_obj):
        self.display_hp += (self.hp - self.display_hp) * min(1.0, dt * 8.0)
        if self.hurt_flash_timer > 0:
            self.hurt_flash_timer = max(0.0, self.hurt_flash_timer - dt)
        if self.dash_hit_cooldown > 0:
            self.dash_hit_cooldown = max(0.0, self.dash_hit_cooldown - dt)

        if self.dying:
            self.death_timer += dt
            if self.death_timer >= self.death_duration:
                self.alive = False
        elif self.hurting:
            self.hurt_timer += dt
            if self.hurt_timer >= 0.32:
                self.hurting = False
                self.change_animation(dragon_idle_frames, cooldown=0.13)
        else:
            if self.attack_cooldown_timer < self.attack_cooldown:
                self.attack_cooldown_timer += dt

            if self.attacking:
                self.attack_timer += dt
                if self.attack_timer >= self.attack_duration:
                    self.attacking = False
                    self.change_animation(dragon_idle_frames, cooldown=0.13)
            else:
                target = _nearest_fighter(player_obj, self.foot_x)
                player_cx = target.x + 96
                dist = player_cx - self.foot_x
                self.direction = -1 if dist < 0 else 1
                if abs(dist) > 105:
                    self.foot_x += self.speed * self.direction * dt
                    self.foot_x = max(70.0, min(WIDTH - 70.0, self.foot_x))
                    self.change_animation(dragon_walk_frames, cooldown=0.09)
                else:
                    self.change_animation(dragon_idle_frames, cooldown=0.13)
                    self.start_attack()

            self.update_hitbox()

        self.anim_timer += dt
        while self.anim_timer >= self.animation_cooldown:
            self.anim_timer -= self.animation_cooldown
            self.frame_index += 1
            if self.frame_index >= len(self.animation_list):
                if self.dying or self.attacking or self.hurting:
                    self.frame_index = len(self.animation_list) - 1
                else:
                    self.frame_index = 0

    def draw(self, surf, ox=0, oy=0):
        image = self.animation_list[self.frame_index]
        if self.direction == -1:
            image = pygame.transform.flip(image, True, False)
        if self.hurt_flash_timer > 0 and int(self.hurt_flash_timer * 24) % 2 == 0:
            tinted = image.copy()
            tinted.fill((255, 110, 110, 255), special_flags=pygame.BLEND_RGBA_MULT)
            image = tinted
        rect = image.get_rect(midbottom=(int(self.foot_x + ox), int(self.foot_y + oy)))
        surf.blit(image, rect.topleft)


# ---------------------------------------------------------------------------
# UI Helpers (Smooth Animated Buttons, Panels, Transitions)
# ---------------------------------------------------------------------------
def draw_rounded_panel(surf, rect, bg_color=(20, 22, 34, 225), border_color=PANEL_BORDER, radius=14, border_w=2):
    panel = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
    pygame.draw.rect(panel, bg_color, (0, 0, rect.width, rect.height), border_radius=radius)
    pygame.draw.rect(panel, border_color, (0, 0, rect.width, rect.height), width=border_w, border_radius=radius)
    surf.blit(panel, rect.topleft)


def draw_menu_button(surf, rect, label, selected=False, hover_anim=0.0, accent=GOLD):
    # Subtle smooth horizontal slide & scale feel via hover_anim (0..1)
    expand = int(6 * hover_anim)
    draw_rect = rect.inflate(expand * 2, int(2 * hover_anim))
    bg_alpha = 215 if selected else 165
    bg_col = (44, 38, 28, bg_alpha) if selected else (24, 26, 40, bg_alpha)
    border_col = accent if selected else (90, 98, 125)
    draw_rounded_panel(surf, draw_rect, bg_col, border_col, radius=10, border_w=2 if selected else 1)

    text_col = GOLD_BRIGHT if selected else (225, 228, 238)
    txt = button_font.render(label, True, text_col)
    txt_rect = txt.get_rect(center=draw_rect.center)
    surf.blit(txt, txt_rect)

    if selected:
        # Left & right diamond/arrow markers
        lx = draw_rect.left + 18
        rx = draw_rect.right - 18
        cy = draw_rect.centery
        pygame.draw.polygon(surf, accent, [(lx, cy), (lx - 7, cy - 5), (lx - 7, cy + 5)])
        pygame.draw.polygon(surf, accent, [(rx, cy), (rx + 7, cy - 5), (rx + 7, cy + 5)])


# ---------------------------------------------------------------------------
# Game State & Settings
# ---------------------------------------------------------------------------
DIFFICULTIES = [
    {"name": "Easy", "skeleton_dmg": 1, "speed_mult": 1.00, "spawn_scale": 1.00, "count_mult": 1.00, "boss_hp_mult": 1.00, "boss_dmg_mult": 1.00},
    {"name": "Normal", "skeleton_dmg": 2, "speed_mult": 1.00, "spawn_scale": 1.00, "count_mult": 1.00, "boss_hp_mult": 1.00, "boss_dmg_mult": 1.00},
    {"name": "Hard", "skeleton_dmg": 5, "speed_mult": 1.00, "spawn_scale": 1.00, "count_mult": 1.00, "boss_hp_mult": 1.00, "boss_dmg_mult": 1.00},
]

settings = {
    "volume": 0.6,
    "muted": False,
    "difficulty_idx": 1,
}

# ---------------------------------------------------------------------------
# Mobile Touch Controls (active only on touch devices, desktop untouched)
# ---------------------------------------------------------------------------
MOBILE_CONTROLS = IS_TOUCH_DEVICE
MOBILE_SWIPE_DIST = 46
MOBILE_DOUBLE_TAP_WINDOW = 0.32
MOBILE_DOUBLE_TAP_DIST = 95
mobile_touches = {}
mobile_move_dir = 0
mobile_last_tap_time = -10.0
mobile_last_tap_pos = (0.0, 0.0)
mobile_last_finger_time = -10.0


def apply_audio_settings():
    if not AUDIO_AVAILABLE:
        return
    vol = 0.0 if settings["muted"] else settings["volume"]
    pygame.mixer.music.set_volume(vol)
    for sfx in (slash_sound, boss_growl_sound, hero_hit_sound, boss_hit_sound):
        if sfx is not None:
            sfx.set_volume(vol)


apply_audio_settings()

player = Fighter(100, GROUND_Y)
player.high_score = load_high_score()

# ---------------------------------------------------------------------------
# 2-Player Co-op State (host-authoritative; guest renders snapshots)
# ---------------------------------------------------------------------------
coop_player = Fighter(WIDTH - 292, GROUND_Y)
coop_player.direction = -1
coop_player.high_score = player.high_score
mp_active = False            # connected in a 2-player room
coop_gameover = False        # shared team game-over screen
active_player = player       # fighter controlled by this device
guest_input = {"dir": 0, "atk": 0, "jump": 0, "dash": 0}
guest_prev = {"atk": 0, "jump": 0, "dash": 0}
mp_state_timer = 0.0
mp_input_timer = 0.0
mp_hello_timer = 0.0
mp_fx = []
mp_sfx = []
mp_remote_skeletons = []
mp_remote_boss = None
mp_remote_pickups = []
mp_boss_view = None
mp_team_score = 0
mp_team_high = player.high_score
mp_high_at_start = player.high_score
mp_new_record = False
mp_pending_input = {"atk": False, "jump": False, "dash": False}
EMPTY_KEYS = defaultdict(bool)

# Partner disconnect / unresponsive detection -> 5s countdown -> Team Game Over
MP_SILENCE_LIMIT = 3.0       # seconds with zero packets before "not responding"
MP_PARTNER_TIMER_SEC = 5.0   # visible countdown seconds before game over
mp_partner_silence = 0.0
mp_ping_timer = 0.0
mp_disconnect_active = False
mp_disconnect_timer = 0.0
mp_disconnect_reason = ""
mp_disconnect_cancelable = False
mp_debug_mute = False
mp_game.init(sys.modules[__name__])


def set_fighter_character(fighter, idx):
    """Apply a character pack to any Fighter (P1 or P2)."""
    idx = idx % len(CHARACTER_PACKS)
    pack = get_character_pack(idx)
    fighter.char_idx = idx
    fighter.hero_frames = {
        "idle": pack["idle"],
        "walk": pack["walk"],
        "attack": pack["attack"],
        "dash": pack["dash"],
    }
    fighter.sprite_offset = pack["offset"]
    fighter.animation_list = pack["idle"]
    fighter.anim_tag = "idle"
    fighter.frame_index = 0
    fighter.anim_timer = 0.0


def local_fighter():
    return active_player if mp_active else player


def mp_emit_fx(kind, x, y, color=None, extra=None):
    if not mp_active or mp_net.net.role != "host":
        return
    if kind == "txt":
        mp_fx.append(["txt", round(x, 1), round(y, 1), tuple(color), extra])
    else:
        mp_fx.append(["burst", round(x, 1), round(y, 1), tuple(color), extra])


def mp_emit_sfx(name):
    if not mp_active or mp_net.net.role != "host":
        return
    if name not in mp_sfx:
        mp_sfx.append(name)


def local_attack(direction=None):
    f = local_fighter()
    if direction is not None:
        f.direction = direction
    if mp_active and mp_net.net.role == "guest":
        mp_pending_input["atk"] = True
        # Guest hears their own slash instantly; host plays it when processing input
        play_sfx(slash_sound, restart=True)
    else:
        f.start_attack()
        # Host's slash sound plays locally via start_attack; send it to the guest
        if mp_active:
            mp_emit_sfx("slash")


def local_jump():
    f = local_fighter()
    if mp_active and mp_net.net.role == "guest":
        mp_pending_input["jump"] = True
    else:
        f.queue_jump()


def local_dash(direction=None):
    f = local_fighter()
    if direction is not None:
        f.direction = direction
    if mp_active and mp_net.net.role == "guest":
        mp_pending_input["dash"] = True
    else:
        f.start_dash()


def damage_fighter(f, amount):
    global shake_timer, shake_intensity
    f.health = max(0, f.health - amount)
    f.hurt_flash_timer = 0.32
    play_sfx(hero_hit_sound, restart=True)
    mp_emit_sfx("hurt")
    mp_emit_fx("txt", f.x + 96, f.y + 20, CRIMSON, f"-{amount}")
    mp_emit_fx("burst", f.x + 96, f.y + 70, CRIMSON, 8)
    shake_timer = 0.18
    shake_intensity = 6.5


def mp_reset_disconnect_state():
    global mp_disconnect_active, mp_disconnect_timer, mp_disconnect_reason, mp_disconnect_cancelable
    global mp_partner_silence, mp_ping_timer
    mp_disconnect_active = False
    mp_disconnect_timer = 0.0
    mp_disconnect_reason = ""
    mp_disconnect_cancelable = False
    mp_partner_silence = 0.0
    mp_ping_timer = 0.0


def mp_begin_disconnect_countdown(reason, cancelable=False):
    global mp_disconnect_active, mp_disconnect_timer, mp_disconnect_reason, mp_disconnect_cancelable
    if not mp_active or game_state in ("game_over", "mp_lobby", "home") or coop_gameover:
        return
    if mp_disconnect_active:
        return
    mp_disconnect_active = True
    mp_disconnect_timer = 0.0
    mp_disconnect_reason = reason
    mp_disconnect_cancelable = bool(cancelable)
    mp_game.set_notice(reason, 5.0)


def mp_finish_disconnect_gameover(reason="Partner disconnected", notify=True):
    global coop_gameover, gameover_selected
    mp_debug_trace("finish_dc", reason)
    mp_reset_disconnect_state()
    net = mp_net.net
    if notify and net.status == "connected":
        net.send({"t": "end_inactive_match", "reason": reason})
    # Partner is gone/unresponsive: drop the dead connection so rematch cannot fire
    net.leave()
    coop_gameover = True
    gameover_selected = 0
    mp_game.mp_mode = "in_game"
    start_transition("game_over", force=True)


def mp_update_disconnect_timer(dt):
    global mp_partner_silence, mp_disconnect_timer
    if not mp_active:
        return
    mp_partner_silence += dt
    if game_state in ("game_over", "mp_lobby", "home") or coop_gameover:
        return
    net = mp_net.net
    if mp_disconnect_active:
        if mp_disconnect_cancelable and net.status == "connected" and mp_partner_silence < 0.2:
            mp_reset_disconnect_state()
            mp_game.set_notice("Partner reconnected!", 2.5)
            return
        mp_disconnect_timer += dt
        if mp_disconnect_timer >= MP_PARTNER_TIMER_SEC:
            mp_finish_disconnect_gameover(mp_disconnect_reason or "Partner disconnected")
    else:
        net_dead = net.status in ("disconnected", "error")
        if net_dead or mp_partner_silence >= MP_SILENCE_LIMIT:
            mp_begin_disconnect_countdown(
                "Partner disconnected" if net_dead else "Partner not responding",
                cancelable=(not net_dead),
            )


def mp_debug_trace(tag, detail=""):
    if not MP_DEBUG:
        return
    try:
        log = getattr(_platform.window, "__lk_trace", None)
        if log is None:
            log = []
            _platform.window.__lk_trace = log
        log.append(f"{pygame.time.get_ticks()} {tag} {detail} gs={game_state} coop={int(coop_gameover)} mp={int(mp_active)} st={mp_net.net.status} role={mp_net.net.role} sel={gameover_selected}")
        if len(log) > 60:
            del log[:-60]
    except Exception:
        pass


def mp_debug_tick():
    if not MP_DEBUG:
        return
    global mp_debug_mute, skeletons, boss, wave_between_timer, pending_boss_wave
    global wave_spawned_count, wave_total_enemies
    try:
        lf = local_fighter()
        _platform.window.__lk_state = (
            f"p1x={player.x:.0f},p2x={coop_player.x:.0f},sh={shake_timer:.3f},"
            f"hp1={player.health},hp2={coop_player.health},"
            f"cd1={player.dash_cooldown_timer:.2f},cd2={coop_player.dash_cooldown_timer:.2f},"
            f"lfc={lf.dash_cooldown_timer:.2f},gs={game_state},coop={int(coop_gameover)},"
            f"mp={int(mp_active)},dc={int(mp_disconnect_active)}:{mp_disconnect_timer:.2f}"
        )
        cmd_str = str(getattr(_platform.window, "__lk_cmd", "") or "")
        if not cmd_str:
            return
        _platform.window.__lk_cmd = ""
        if cmd_str == "spawn_target":
            f = local_fighter()
            f.direction = 1
            e = Skeleton(max(40, min(WIDTH - 300, f.x + 95)), GROUND_Y, speed_mult=0.0)
            e.update_hitbox()
            skeletons.append(e)
        elif cmd_str == "attack":
            local_attack(local_fighter().direction)
        elif cmd_str == "dash":
            local_dash(local_fighter().direction)
        elif cmd_str == "mute_on":
            mp_debug_mute = True
        elif cmd_str == "mute_off":
            mp_debug_mute = False
        elif cmd_str == "p2_target_left":
            coop_player.direction = -1
            if mp_net.net.role != "guest":
                skeletons.clear()
                e = Skeleton(max(40.0, coop_player.x - 115.0), GROUND_Y, speed_mult=0.0)
                e.update_hitbox()
                skeletons.append(e)
        elif cmd_str == "clear_enemies":
            skeletons.clear()
            boss = None
            pending_boss_wave = False
            wave_between_timer = 60.0
            wave_spawned_count = wave_total_enemies
    except Exception:
        pass


def mp_leave_to_home(notice=""):
    mp_debug_trace("leave_to_home", notice)
    global mp_active, coop_gameover, active_player, mp_boss_view
    if mp_net.net.status == "connected":
        mp_net.net.send({"t": "leave"})
    mp_net.net.leave()
    mp_active = False
    coop_gameover = False
    active_player = player
    mp_boss_view = None
    mp_reset_disconnect_state()
    mp_game.mp_mode = "menu"
    mp_game.mp_selected = 0
    if notice:
        mp_game.set_notice(notice, 4.0)
    start_transition("home", force=True)


skeletons = []
boss = None
pending_boss_wave = False
pickups = []
particles = []
popups = []
afterimages = []
embers = AmbientEmbers(40)

current_wave = 1
wave_total_enemies = 5
wave_spawned_count = 0
wave_killed_count = 0
wave_between_timer = 0.0
wave_banner_timer = 0.0
wave_banner_title = ""
wave_banner_sub = ""
last_kill_x = WIDTH // 2

spawn_timer = 0.0
shake_timer = 0.0
shake_intensity = 0.0
high_score_reset_flash = 0.0

# Screen states: "loading", "home", "playing", "paused", "menu", "game_over"
game_state = "loading"
menu_return_state = "home"

# Loading screen state
loading_progress = 0.0
loading_duration = 2.10
loading_target_state = "home"
loading_knight_x = -80.0
loading_anim_timer = 0.0
loading_frame_idx = 0
loading_messages = [
    "Forging the Knight's Blade...",
    "Summoning the Undead Horde...",
    "Polishing the Arena...",
    "Ready for Battle!",
]

# Smooth fade transition
fade_alpha = 255.0
fade_dir = -1  # -1 = fading in (revealing screen), 1 = fading out
fade_callback = None


def start_transition(next_state=None, use_loading=False, loading_time=1.15, force=False):
    global fade_dir, fade_callback
    if fade_dir == 1 and not force:
        return

    def _switch():
        global game_state, loading_progress, loading_duration, loading_target_state, loading_knight_x
        mp_debug_trace("switch", f"next={next_state},use_loading={use_loading}")
        if use_loading:
            loading_progress = 0.0
            loading_duration = loading_time
            loading_target_state = next_state
            loading_knight_x = 180.0
            game_state = "loading"
        else:
            game_state = next_state

    fade_dir = 1
    fade_callback = _switch


def get_wave_enemy_count(wave_num):
    count_mult = DIFFICULTIES[settings["difficulty_idx"]]["count_mult"]
    return max(3, int(round((3 + wave_num * 2) * count_mult)))


def get_wave_max_active(wave_num):
    return min(10, 4 + wave_num // 2)


def get_spawn_count():
    if current_wave == 1:
        return 1
    elif current_wave <= 3:
        return random.choice([1, 2])
    return random.choice([2, 3])


def get_spawn_interval():
    base = max(1.05, 2.5 - current_wave * 0.14)
    return base * DIFFICULTIES[settings["difficulty_idx"]]["spawn_scale"]


def start_wave(wave_num):
    global current_wave, wave_total_enemies, wave_spawned_count, wave_killed_count
    global wave_between_timer, wave_banner_timer, wave_banner_title, wave_banner_sub, spawn_timer
    current_wave = wave_num
    wave_total_enemies = get_wave_enemy_count(wave_num)
    wave_spawned_count = 0
    wave_killed_count = 0
    wave_between_timer = 0.0
    spawn_timer = get_spawn_interval() * 0.75
    wave_banner_timer = 2.4
    wave_banner_title = f"WAVE {current_wave}"
    wave_banner_sub = f"Defeat {wave_total_enemies} Skeletons"


def spawn_skeleton():
    global wave_spawned_count
    max_active = get_wave_max_active(current_wave)
    spawn_count = get_spawn_count()
    speed_mult = DIFFICULTIES[settings["difficulty_idx"]]["speed_mult"] * (1.0 + min(0.35, (current_wave - 1) * 0.04))

    for _ in range(spawn_count):
        if len(skeletons) >= max_active or wave_spawned_count >= wave_total_enemies:
            break
        # Spawn from both left and right sides from Wave 1 onward
        if random.random() < 0.5:
            x = random.randint(-90, -20)
        else:
            x = WIDTH - random.randint(150, 200)
        skeletons.append(Skeleton(x, GROUND_Y, speed_mult=speed_mult))
        wave_spawned_count += 1


def start_boss_fight(tier):
    global boss, pending_boss_wave, wave_banner_timer, wave_banner_title, wave_banner_sub
    pending_boss_wave = False
    diff_cfg = DIFFICULTIES[settings["difficulty_idx"]]
    boss = DragonLord(WIDTH - 140, tier, diff_cfg)
    wave_banner_timer = 2.6
    wave_banner_title = "DRAGON LORD"
    wave_banner_sub = f"Boss Tier {tier}  -  Defeat the Lord of Embers!"
    play_sfx(boss_growl_sound, restart=True)
    mp_emit_sfx("growl")


def begin_new_match(with_loading=True, force_transition=False):
    mp_debug_trace("begin_new_match", f"loading={with_loading}")
    global shake_timer, last_kill_x, boss, pending_boss_wave
    global coop_gameover, mp_fx, mp_sfx, mp_team_score, mp_new_record
    global mp_boss_view, shake_intensity
    player.reset()
    coop_player.reset()
    if mp_active:
        # Player 1 in left corner facing inward, Player 2 in right corner facing inward
        player.x = 70.0
        player.direction = 1
        coop_player.x = float(WIDTH - 192 - 70)
        coop_player.direction = -1
        player.update_hitbox()
        coop_player.update_hitbox()
    coop_gameover = False
    mp_fx.clear()
    mp_sfx.clear()
    mp_team_score = 0
    mp_new_record = False
    mp_boss_view = None
    shake_intensity = 0.0
    skeletons.clear()
    boss = None
    pending_boss_wave = False
    pickups.clear()
    particles.clear()
    popups.clear()
    afterimages.clear()
    last_kill_x = WIDTH // 2
    shake_timer = 0.0
    start_wave(1)
    if with_loading:
        start_transition("playing", use_loading=True, loading_time=1.65, force=force_transition)
    else:
        start_transition("playing", use_loading=False, force=force_transition)


def select_character(idx):
    global selected_character_idx, idle_frames, walk_frames, attack_frames, dash_frames, player_sprite_offset
    selected_character_idx = idx % len(CHARACTER_PACKS)
    pack = get_character_pack(selected_character_idx)
    idle_frames = pack["idle"]
    walk_frames = pack["walk"]
    attack_frames = pack["attack"]
    dash_frames = pack["dash"]
    player_sprite_offset = pack["offset"]
    set_fighter_character(player, selected_character_idx)


# Menu selection indices & smooth hover values
home_items = ["PLAY", "MULTIPLAYER", "CHARACTERS", "MENU", "QUIT"]
home_selected = 0
home_hover = [1.0, 0.0, 0.0, 0.0, 0.0]

char_cursor = 0
char_return_action = "home"
char_back_rect = pygame.Rect(WIDTH // 2 - 110, HEIGHT - 76, 220, 42)

pause_items = ["RESUME", "RESTART", "MENU", "HOME SCREEN"]
pause_selected = 0
pause_hover = [1.0, 0.0, 0.0, 0.0]

menu_items = ["MUSIC VOLUME", "MUTE AUDIO", "DIFFICULTY", "RESET HIGH SCORE", "BACK"]
menu_selected = 0
menu_hover = [1.0, 0.0, 0.0, 0.0, 0.0]

gameover_items = ["RESTART", "HOME SCREEN", "QUIT"]
gameover_selected = 0
gameover_hover = [1.0, 0.0, 0.0, 0.0]

# Cached HUD / Pause rects for mouse clicks
hud_pause_rect = pygame.Rect(WIDTH - 135, 16, 44, 34)
hud_reset_rect = pygame.Rect(WIDTH - 82, 16, 68, 34)


def get_button_rects(count, start_y, width=280, height=52, gap=16):
    rects = []
    cx = WIDTH // 2
    for i in range(count):
        y = start_y + i * (height + gap)
        rects.append(pygame.Rect(cx - width // 2, y, width, height))
    return rects


# ---------------------------------------------------------------------------
# HUD & Screen Renderers
# ---------------------------------------------------------------------------
def draw_hud():
    # Health bar(s): single for solo, two stacked labelled bars for 2-player co-op
    bar_x, bar_y = 26, 20
    bar_w, bar_h = 220, 22
    if mp_active:
        # Compact left-side bars so HP counts never overlap the scoreboard (x >= 385)
        mp_bar_w, mp_bar_h = 210, 16
        lf = local_fighter()
        for i, (f, tag, accent) in enumerate((
            (player, "P1", GOLD),
            (coop_player, "P2", SKY_BLUE),
        )):
            label = tag + (" (YOU)" if f is lf else "")
            by = 12 + i * 46
            name_txt = hud_small_font.render(label, True, accent)
            hp_str = "DOWN" if f.dead else f"{f.health}/{f.max_health}"
            health_txt = hud_small_font.render(hp_str, True, CRIMSON if f.dead else WHITE)
            screen.blit(name_txt, (bar_x, by))
            screen.blit(health_txt, (bar_x + mp_bar_w - health_txt.get_width(), by))
            yy = by + 20
            health_w = int((max(0.0, f.display_health) / f.max_health) * (mp_bar_w - 4))
            pygame.draw.rect(screen, (15, 16, 24), (bar_x - 2, yy - 2, mp_bar_w + 4, mp_bar_h + 4), border_radius=5)
            bar_color = CRIMSON if f.health <= 35 else accent
            if health_w > 0:
                pygame.draw.rect(screen, bar_color, (bar_x + 2, yy + 2, health_w, mp_bar_h - 4), border_radius=4)
            pygame.draw.rect(screen, WHITE, (bar_x, yy, mp_bar_w, mp_bar_h), 2, border_radius=5)
        # Each player only sees their own live dash bar on their own screen
        me = local_fighter()
        cd_y = 12 + 2 * 46 + 2
        cd_ratio = max(0.0, min(1.0, me.dash_cooldown_timer / me.dash_cooldown))
        pygame.draw.rect(screen, (20, 24, 34), (bar_x, cd_y, mp_bar_w, 7), border_radius=3)
        cd_col = SKY_BLUE if cd_ratio >= 1.0 else (80, 125, 175)
        if cd_ratio > 0:
            pygame.draw.rect(screen, cd_col, (bar_x, cd_y, int(mp_bar_w * cd_ratio), 7), border_radius=3)
        dash_label = hud_small_font.render("YOUR DASH: READY" if cd_ratio >= 1.0 else "YOUR DASH: CHARGING", True, WHITE)
        screen.blit(dash_label, (bar_x, cd_y + 10))
    else:
        health_w = int((max(0.0, player.display_health) / player.max_health) * (bar_w - 4))

        pygame.draw.rect(screen, (15, 16, 24), (bar_x - 2, bar_y - 2, bar_w + 4, bar_h + 4), border_radius=6)
        bar_color = EMERALD if player.health > 35 else CRIMSON
        if health_w > 0:
            pygame.draw.rect(screen, bar_color, (bar_x + 2, bar_y + 2, health_w, bar_h - 4), border_radius=4)
        pygame.draw.rect(screen, WHITE, (bar_x, bar_y, bar_w, bar_h), 2, border_radius=5)

        health_txt = health_font.render(f"{player.health}/{player.max_health}", True, WHITE)
        health_shadow = health_font.render(f"{player.health}/{player.max_health}", True, BLACK)
        screen.blit(health_shadow, (bar_x + bar_w + 14, bar_y - 3))
        screen.blit(health_txt, (bar_x + bar_w + 12, bar_y - 5))

        # Dash cooldown bar
        cd_y = bar_y + bar_h + 7
        cd_ratio = min(1.0, player.dash_cooldown_timer / player.dash_cooldown)
        pygame.draw.rect(screen, (20, 24, 34), (bar_x, cd_y, bar_w, 7), border_radius=3)
        cd_col = SKY_BLUE if cd_ratio >= 1.0 else (80, 125, 175)
        if cd_ratio > 0:
            pygame.draw.rect(screen, cd_col, (bar_x, cd_y, int(bar_w * cd_ratio), 7), border_radius=3)
        dash_label = hud_small_font.render("DASH READY (Q/Shift)" if cd_ratio >= 1.0 else "DASH CHARGING", True, WHITE)
        screen.blit(dash_label, (bar_x, cd_y + 10))

    # Scoreboard + Wave indicator
    sb_rect = pygame.Rect(WIDTH // 2 - 115, 14, 230, 88)
    draw_rounded_panel(screen, sb_rect, (12, 14, 22, 200), WHITE, radius=10, border_w=2)
    shown_score = str(mp_team_score) if mp_active else str(player.score)
    shown_high = str(mp_team_high) if mp_active else str(player.high_score)
    s_txt = score_font.render(shown_score, True, WHITE)
    screen.blit(s_txt, s_txt.get_rect(center=(WIDTH // 2, 38)))
    h_txt = high_font.render(f"HIGH SCORE: {shown_high}", True, GOLD)
    screen.blit(h_txt, h_txt.get_rect(center=(WIDTH // 2, 63)))

    shown_boss = (mp_boss_view if mp_active and mp_net.net.role == "guest" and mp_boss_view is not None else boss)
    if shown_boss is not None:
        w_txt = hud_small_font.render(f"BOSS FIGHT  |  TIER {shown_boss.tier}", True, CRIMSON)
    else:
        remaining = max(0, wave_total_enemies - wave_killed_count)
        w_txt = hud_small_font.render(f"WAVE {current_wave}  |  LEFT: {remaining}", True, SKY_BLUE)
    screen.blit(w_txt, w_txt.get_rect(center=(WIDTH // 2, 85)))

    # Pause & Reset HUD buttons (solo only; co-op never shows them)
    if not mp_active:
        draw_rounded_panel(screen, hud_pause_rect, (18, 20, 32, 200), PANEL_BORDER, radius=8, border_w=1)
        p_txt = hud_small_font.render("||", True, WHITE)
        screen.blit(p_txt, p_txt.get_rect(center=hud_pause_rect.center))

        draw_rounded_panel(screen, hud_reset_rect, (18, 20, 32, 200), PANEL_BORDER, radius=8, border_w=1)
        r_txt = hud_small_font.render("RESET", True, WHITE)
        screen.blit(r_txt, r_txt.get_rect(center=hud_reset_rect.center))


def draw_boss_health_bar():
    is_guest_view = mp_active and mp_net.net.role == "guest"
    boss = (mp_boss_view if mp_boss_view is not None else globals()["boss"]) if is_guest_view else globals()["boss"]
    if boss is None or not boss.alive:
        return
    panel_w, panel_h = 560, 62
    panel_x = WIDTH // 2 - panel_w // 2
    panel_y = HEIGHT - panel_h - 14
    panel_rect = pygame.Rect(panel_x, panel_y, panel_w, panel_h)
    draw_rounded_panel(screen, panel_rect, (16, 12, 20, 232), GOLD, radius=12, border_w=2)

    # Portrait frame on left
    port_rect = pygame.Rect(panel_x + 8, panel_y + 7, 48, 48)
    pygame.draw.rect(screen, (30, 16, 24), port_rect, border_radius=8)
    screen.blit(dragon_portrait, port_rect.topleft)
    pygame.draw.rect(screen, GOLD, port_rect, 1, border_radius=8)

    # Name & exact HP
    bar_x = panel_x + 68
    bar_w = panel_w - 84
    tier_roman = ["I", "II", "III", "IV", "V"][boss.tier - 1] if boss.tier <= 5 else str(boss.tier)
    name_txt = hud_small_font.render(f"DRAGON LORD  (TIER {tier_roman})", True, GOLD_BRIGHT)
    hp_txt = hud_small_font.render(f"{boss.hp} / {boss.max_hp}", True, WHITE)
    screen.blit(name_txt, (bar_x, panel_y + 9))
    screen.blit(hp_txt, hp_txt.get_rect(topright=(bar_x + bar_w, panel_y + 9)))

    # Smooth crimson HP bar
    bar_y = panel_y + 32
    bar_h = 18
    pygame.draw.rect(screen, (28, 16, 22), (bar_x, bar_y, bar_w, bar_h), border_radius=6)
    ratio = max(0.0, min(1.0, boss.display_hp / boss.max_hp))
    fill_w = int((bar_w - 4) * ratio)
    if fill_w > 0:
        pygame.draw.rect(screen, CRIMSON, (bar_x + 2, bar_y + 2, fill_w, bar_h - 4), border_radius=4)
        pygame.draw.rect(screen, (245, 115, 85), (bar_x + 3, bar_y + 3, max(0, fill_w - 2), 5), border_radius=3)
    pygame.draw.rect(screen, GOLD, (bar_x, bar_y, bar_w, bar_h), 1, border_radius=6)


def draw_arena(ox=0, oy=0):
    # Only the guest renders replicated snapshots; host simulates local skeletons/pickups/boss
    is_guest_view = mp_active and mp_net.net.role == "guest"
    screen.blit(background, (int(ox), int(oy)))
    shown_boss = (mp_remote_boss if mp_remote_boss is not None else boss) if is_guest_view else boss
    if shown_boss is not None and (is_guest_view or shown_boss.alive):
        screen.blit(boss_vignette, (0, 0))
    for img in afterimages:
        img.draw(screen, ox, oy)
    for item in (mp_remote_pickups if is_guest_view else pickups):
        item.draw(screen, ox, oy)
    for enemy in (mp_remote_skeletons if is_guest_view else skeletons):
        enemy.draw(screen, ox, oy)
    if shown_boss is not None and (is_guest_view or shown_boss.alive):
        shown_boss.draw(screen, ox, oy)
    player.draw(screen, ox, oy)
    if mp_active:
        coop_player.draw(screen, ox, oy)
    for p in particles:
        p.draw(screen, ox, oy)
    for pop in popups:
        pop.draw(screen, ox, oy)
    draw_hud()
    draw_boss_health_bar()

    if wave_banner_timer > 0 and wave_banner_title:
        alpha = min(255, int(255 * min(1.0, wave_banner_timer / 0.45)))
        banner_rect = pygame.Rect(WIDTH // 2 - 220, 128, 440, 82)
        panel = pygame.Surface((banner_rect.width, banner_rect.height), pygame.SRCALPHA)
        pygame.draw.rect(panel, (16, 18, 30, int(alpha * 0.86)), (0, 0, banner_rect.width, banner_rect.height), border_radius=14)
        pygame.draw.rect(panel, (*GOLD, alpha), (0, 0, banner_rect.width, banner_rect.height), width=2, border_radius=14)
        screen.blit(panel, banner_rect.topleft)

        bt = menu_title_font.render(wave_banner_title, True, GOLD_BRIGHT)
        bt.set_alpha(alpha)
        screen.blit(bt, bt.get_rect(center=(WIDTH // 2, 156)))
        if wave_banner_sub:
            bs = hud_small_font.render(wave_banner_sub, True, WHITE)
            bs.set_alpha(alpha)
            screen.blit(bs, bs.get_rect(center=(WIDTH // 2, 190)))

    draw_mobile_controls_hint()


def draw_loading_screen(dt):
    global loading_progress, loading_knight_x, loading_anim_timer, loading_frame_idx
    screen.fill(SLATE_BG)

    # Subtle vertical gradient glow
    glow = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    pygame.draw.ellipse(glow, (45, 36, 75, 95), (WIDTH // 2 - 360, HEIGHT // 2 - 220, 720, 440))
    screen.blit(glow, (0, 0))

    embers.update(dt)
    embers.draw(screen)

    # Update loading progress
    loading_progress = min(1.0, loading_progress + dt / loading_duration)
    # Smooth ease-in-out display progress
    t = loading_progress
    eased = t * t * (3.0 - 2.0 * t)

    # Title
    t_surf = menu_title_font.render("THE LAST KNIGHT", True, GOLD_BRIGHT)
    screen.blit(t_surf, t_surf.get_rect(center=(WIDTH // 2, 175)))

    # Progress bar geometry
    bar_w, bar_h = 560, 20
    bar_x = WIDTH // 2 - bar_w // 2
    bar_y = 355

    # Animated hero walking cleanly ABOVE the progress bar
    loading_anim_timer += dt
    if loading_anim_timer >= 0.09:
        loading_anim_timer = 0.0
        loading_frame_idx = (loading_frame_idx + 1) % len(walk_frames)
    knight_img = walk_frames[loading_frame_idx]
    target_kx = bar_x + eased * bar_w - 96
    loading_knight_x += (target_kx - loading_knight_x) * min(1.0, dt * 10.0)
    bob = math.sin(pygame.time.get_ticks() * 0.010) * 2.5
    sx, sy = player_sprite_offset
    screen.blit(knight_img, (int(loading_knight_x + sx), int(bar_y - 122 + sy + bob)))

    # Bar frame & glowing fill
    pygame.draw.rect(screen, (28, 30, 46), (bar_x, bar_y, bar_w, bar_h), border_radius=10)
    fill_w = int(bar_w * eased)
    if fill_w > 4:
        pygame.draw.rect(screen, GOLD, (bar_x + 2, bar_y + 2, fill_w - 4, bar_h - 4), border_radius=8)
        # Highlight streak
        pygame.draw.rect(screen, GOLD_BRIGHT, (bar_x + 4, bar_y + 4, max(0, fill_w - 8), 5), border_radius=4)
    pygame.draw.rect(screen, PANEL_BORDER, (bar_x, bar_y, bar_w, bar_h), 2, border_radius=10)

    # Status message & percentage
    msg_idx = min(len(loading_messages) - 1, int(eased * len(loading_messages)))
    msg_surf = subtitle_font.render(loading_messages[msg_idx], True, WHITE)
    screen.blit(msg_surf, msg_surf.get_rect(center=(WIDTH // 2, bar_y + 52)))

    pct_surf = hint_font.render(f"{int(eased * 100)}%", True, GOLD)
    screen.blit(pct_surf, pct_surf.get_rect(center=(WIDTH // 2, bar_y + 82)))

    tip_surf = hint_font.render(
        "Tip: Use Arrow Keys + Enter (or WASD + E/Q) for smooth combat & dashes!",
        True,
        MUTED_TEXT,
    )
    screen.blit(tip_surf, tip_surf.get_rect(center=(WIDTH // 2, HEIGHT - 45)))

    if loading_progress >= 1.0 and fade_dir != 1:
        start_transition(loading_target_state, use_loading=False)


def draw_home_screen(dt):
    # Keep the original "THE LAST KNIGHT" logo image completely clear & unblurred
    screen.blit(start_menu_bg, (0, 0))

    embers.update(dt)
    embers.draw(screen)

    # Animated idle preview of the currently selected hero on left
    preview_idx = (pygame.time.get_ticks() // 110) % len(idle_frames)
    sx, sy = player_sprite_offset
    screen.blit(idle_frames[preview_idx], (85 + sx, 345 + sy))
    hero_lbl = hud_small_font.render(CHARACTER_PACKS[selected_character_idx]["name"], True, GOLD_BRIGHT)
    lbl_x = 150 if CHARACTER_PACKS[selected_character_idx]["type"] == "classic" else 181
    screen.blit(hero_lbl, hero_lbl.get_rect(center=(lbl_x, 488)))

    rects = get_button_rects(len(home_items), 282 if len(home_items) > 4 else 252,
                             width=280, height=36 if len(home_items) > 4 else 46,
                             gap=6 if len(home_items) > 4 else 11)
    for i, (rect, label) in enumerate(zip(rects, home_items)):
        target = 1.0 if i == home_selected else 0.0
        home_hover[i] += (target - home_hover[i]) * min(1.0, dt * 14.0)
        draw_menu_button(screen, rect, label, selected=(i == home_selected), hover_anim=home_hover[i])

    # High score badge near the bottom
    sub = subtitle_font.render(f"HIGH SCORE: {player.high_score}", True, GOLD_BRIGHT)
    badge_rect = sub.get_rect(center=(WIDTH // 2, 515)).inflate(36, 14)
    draw_rounded_panel(screen, badge_rect, (18, 20, 32, 210), GOLD, radius=20, border_w=1)
    screen.blit(sub, sub.get_rect(center=badge_rect.center))

    hint = hint_font.render(
        "UP / DOWN: Navigate   |   ENTER: Select   |   Mouse Supported",
        True,
        WHITE,
    )
    screen.blit(hint, hint.get_rect(center=(WIDTH // 2, HEIGHT - 26)))
    return rects


def draw_characters_screen(dt):
    if char_return_action == "begin_match":
        draw_arena()
    else:
        screen.blit(start_menu_bg, (0, 0))
    dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    dim.fill((8, 10, 18, 195 if char_return_action == "begin_match" else 215))
    screen.blit(dim, (0, 0))

    embers.update(dt)
    embers.draw(screen)

    title_txt = menu_title_font.render("SELECT YOUR HERO", True, GOLD_BRIGHT)
    screen.blit(title_txt, title_txt.get_rect(center=(WIDTH // 2, 46)))

    cols = 5
    card_w, card_h = 166, 128
    gap_x, gap_y = 16, 14
    total_w = cols * card_w + (cols - 1) * gap_x
    start_x = WIDTH // 2 - total_w // 2
    start_y = 84

    card_rects = []
    ticks = pygame.time.get_ticks()
    for i, pack in enumerate(CHARACTER_PACKS):
        row = i // cols
        col = i % cols
        # Center the last partial row (3 items)
        if row == len(CHARACTER_PACKS) // cols:
            rem = len(CHARACTER_PACKS) % cols
            row_w = rem * card_w + (rem - 1) * gap_x
            rx = WIDTH // 2 - row_w // 2 + col * (card_w + gap_x)
        else:
            rx = start_x + col * (card_w + gap_x)
        ry = start_y + row * (card_h + gap_y)
        rect = pygame.Rect(rx, ry, card_w, card_h)
        card_rects.append(rect)

        is_cursor = (i == char_cursor)
        is_equipped = (i == selected_character_idx)
        bg_col = (46, 38, 24, 235) if is_cursor else (22, 24, 38, 215)
        border_col = GOLD_BRIGHT if is_cursor else (EMERALD if is_equipped else PANEL_BORDER)
        draw_rounded_panel(screen, rect, bg_col, border_col, radius=12, border_w=2 if (is_cursor or is_equipped) else 1)

        pdata = get_character_pack(i)
        frames = pdata["idle"]
        f_idx = (ticks // 110) % len(frames)
        img = frames[f_idx]
        if pack["type"] == "classic":
            thumb = pygame.transform.scale(img, (114, 76))
            screen.blit(thumb, thumb.get_rect(center=(rect.centerx + 16, rect.y + 52)))
        else:
            thumb = pygame.transform.scale(img, (150, 150))
            screen.blit(thumb, thumb.get_rect(center=(rect.centerx, rect.y + 42)))

        name_txt = hud_small_font.render(pack["name"], True, GOLD_BRIGHT if is_cursor else WHITE)
        screen.blit(name_txt, name_txt.get_rect(center=(rect.centerx, rect.bottom - 20)))

        if is_equipped:
            eq_txt = high_font.render("ACTIVE", True, EMERALD)
            screen.blit(eq_txt, eq_txt.get_rect(topright=(rect.right - 8, rect.top + 6)))

    back_hovered = char_back_rect.collidepoint(pygame.mouse.get_pos())
    draw_menu_button(screen, char_back_rect, "BACK", selected=back_hovered, hover_anim=1.0 if back_hovered else 0.0)

    hint = hint_font.render(
        "ARROWS: Browse   |   ENTER / Click: Equip Hero   |   ESC: Back",
        True,
        MUTED_TEXT,
    )
    screen.blit(hint, hint.get_rect(center=(WIDTH // 2, HEIGHT - 18)))
    return card_rects


def draw_pause_screen(dt):
    draw_arena()
    dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    dim.fill((6, 8, 16, 175))
    screen.blit(dim, (0, 0))

    panel_rect = pygame.Rect(WIDTH // 2 - 210, 95, 420, 415)
    draw_rounded_panel(screen, panel_rect, (18, 20, 32, 240), GOLD, radius=16, border_w=2)

    p_title = menu_title_font.render("PAUSED", True, GOLD_BRIGHT)
    screen.blit(p_title, p_title.get_rect(center=(WIDTH // 2, 148)))

    rects = get_button_rects(len(pause_items), 198, width=290, height=50, gap=14)
    for i, (rect, label) in enumerate(zip(rects, pause_items)):
        target = 1.0 if i == pause_selected else 0.0
        pause_hover[i] += (target - pause_hover[i]) * min(1.0, dt * 14.0)
        draw_menu_button(screen, rect, label, selected=(i == pause_selected), hover_anim=pause_hover[i])

    hint = hint_font.render("ESC / P: Resume   |   UP / DOWN + ENTER: Select", True, MUTED_TEXT)
    screen.blit(hint, hint.get_rect(center=(WIDTH // 2, HEIGHT - 32)))
    return rects


menu_arrow_rects = {}


def draw_menu_screen(dt):
    global high_score_reset_flash, menu_arrow_rects
    if high_score_reset_flash > 0:
        high_score_reset_flash = max(0.0, high_score_reset_flash - dt)

    if menu_return_state == "paused":
        draw_arena()
    else:
        screen.blit(start_menu_bg, (0, 0))

    dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    dim.fill((8, 10, 18, 205))
    screen.blit(dim, (0, 0))

    embers.update(dt)
    embers.draw(screen)

    panel_rect = pygame.Rect(WIDTH // 2 - 330, 50, 660, 500)
    draw_rounded_panel(screen, panel_rect, (18, 20, 32, 242), GOLD, radius=16, border_w=2)

    m_title = menu_title_font.render("MENU & SETTINGS", True, GOLD_BRIGHT)
    screen.blit(m_title, m_title.get_rect(center=(WIDTH // 2, 95)))

    vol_pct = int(round(settings["volume"] * 100))
    mute_str = "ON" if settings["muted"] else "OFF"
    diff_str = DIFFICULTIES[settings["difficulty_idx"]]["name"]
    reset_str = "HIGH SCORE CLEARED!" if high_score_reset_flash > 0 else f"RESET HIGH SCORE ({player.high_score})"

    setting_rows = [
        ("MUSIC VOLUME", f"{vol_pct}%"),
        ("MUTE AUDIO", mute_str),
        ("DIFFICULTY", diff_str),
    ]
    labels = [r[0] for r in setting_rows] + [reset_str, "BACK"]

    rects = get_button_rects(len(labels), 140, width=500, height=46, gap=12)
    menu_arrow_rects = {}
    mouse_pos = pygame.mouse.get_pos()

    for i, rect in enumerate(rects):
        target = 1.0 if i == menu_selected else 0.0
        menu_hover[i] += (target - menu_hover[i]) * min(1.0, dt * 14.0)

        if i < len(setting_rows):
            # Draw row background without centered text so label + arrow controls sit cleanly
            draw_menu_button(screen, rect, "", selected=(i == menu_selected), hover_anim=menu_hover[i])
            lbl_col = GOLD_BRIGHT if i == menu_selected else (225, 228, 238)
            lbl_surf = button_font.render(setting_rows[i][0], True, lbl_col)
            screen.blit(lbl_surf, lbl_surf.get_rect(midleft=(rect.left + 28, rect.centery)))

            # Clickable < and > arrow buttons around the value
            val_cx = rect.right - 118
            left_rect = pygame.Rect(val_cx - 94, rect.centery - 16, 34, 32)
            right_rect = pygame.Rect(val_cx + 60, rect.centery - 16, 34, 32)
            menu_arrow_rects[i] = (left_rect, right_rect)

            for arrow_rect, arrow_char in ((left_rect, "<"), (right_rect, ">")):
                hovered = arrow_rect.collidepoint(mouse_pos)
                a_bg = (68, 56, 34, 240) if hovered else (32, 35, 52, 220)
                a_border = GOLD_BRIGHT if hovered else PANEL_BORDER
                draw_rounded_panel(screen, arrow_rect, a_bg, a_border, radius=7, border_w=1)
                a_txt = button_font.render(arrow_char, True, GOLD_BRIGHT if hovered else WHITE)
                screen.blit(a_txt, a_txt.get_rect(center=arrow_rect.center))

            val_surf = button_font.render(setting_rows[i][1], True, WHITE)
            screen.blit(val_surf, val_surf.get_rect(center=(val_cx, rect.centery)))
        else:
            draw_menu_button(screen, rect, labels[i], selected=(i == menu_selected), hover_anim=menu_hover[i])

    # Controls reference box
    ctrl_rect = pygame.Rect(WIDTH // 2 - 280, 435, 560, 92)
    draw_rounded_panel(screen, ctrl_rect, (14, 16, 26, 210), PANEL_BORDER, radius=10, border_w=1)
    c1 = hud_small_font.render("CONTROLS:  LEFT / RIGHT (or A / D) Move   |   UP (or W / Space) Jump", True, WHITE)
    c2 = hud_small_font.render("ENTER (or E) Attack   |   Q / Shift Dash   |   DOWN Fast-Fall   |   ESC / P Pause", True, MUTED_TEXT)
    screen.blit(c1, c1.get_rect(center=(WIDTH // 2, 464)))
    screen.blit(c2, c2.get_rect(center=(WIDTH // 2, 496)))

    hint = hint_font.render("UP / DOWN: Select   |   LEFT / RIGHT: Adjust   |   ENTER / ESC: Confirm / Back", True, MUTED_TEXT)
    screen.blit(hint, hint.get_rect(center=(WIDTH // 2, HEIGHT - 24)))
    return rects


def draw_game_over_screen(dt):
    screen.blit(background, (0, 0))
    dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    dim.fill((12, 8, 16, 205))
    screen.blit(dim, (0, 0))

    embers.update(dt)
    embers.draw(screen)

    panel_rect = pygame.Rect(WIDTH // 2 - 220, 56, 440, 488)
    draw_rounded_panel(screen, panel_rect, (16, 16, 26, 244), GOLD, radius=16, border_w=2)

    title_txt = menu_title_font.render("GAME OVER", True, CRIMSON)
    screen.blit(title_txt, title_txt.get_rect(center=(WIDTH // 2, 105)))

    s_txt = gameover_score_font.render(f"SCORE: {player.score}", True, WHITE)
    h_txt = gameover_high_font.render(f"HIGH SCORE: {player.high_score}", True, GOLD)
    screen.blit(s_txt, s_txt.get_rect(center=(WIDTH // 2, 168)))
    screen.blit(h_txt, h_txt.get_rect(center=(WIDTH // 2, 214)))

    if player.score > 0 and player.score >= player.high_score:
        new_txt = subtitle_font.render("NEW HIGH SCORE!", True, GOLD_BRIGHT)
        screen.blit(new_txt, new_txt.get_rect(center=(WIDTH // 2, 246)))

    rects = get_button_rects(len(gameover_items), 285, width=280, height=54, gap=16)
    for i, (rect, label) in enumerate(zip(rects, gameover_items)):
        target = 1.0 if i == gameover_selected else 0.0
        gameover_hover[i] += (target - gameover_hover[i]) * min(1.0, dt * 14.0)
        draw_menu_button(screen, rect, label, selected=(i == gameover_selected), hover_anim=gameover_hover[i])

    hint = hint_font.render("UP / DOWN: Navigate   |   ENTER: Select   |   Mouse Supported", True, MUTED_TEXT)
    screen.blit(hint, hint.get_rect(center=(WIDTH // 2, HEIGHT - 24)))
    return rects


# ---------------------------------------------------------------------------
# Menu Action Handlers
# ---------------------------------------------------------------------------
def activate_home_item(idx):
    global menu_return_state, menu_selected, char_cursor, char_return_action
    item = home_items[idx]
    if item == "PLAY":
        begin_new_match(with_loading=True)
    elif item == "MULTIPLAYER":
        mp_game.mp_mode = "menu"
        mp_game.mp_selected = 0
        start_transition("mp_lobby")
    elif item == "CHARACTERS":
        char_cursor = selected_character_idx
        char_return_action = "home"
        start_transition("characters")
    elif item == "MENU":
        menu_return_state = "home"
        menu_selected = 0
        start_transition("menu")
    elif item == "QUIT":
        return False
    return True


def activate_pause_item(idx):
    global game_state, menu_return_state, menu_selected
    item = pause_items[idx]
    if item == "RESUME":
        game_state = "playing"
    elif item == "RESTART":
        begin_new_match(with_loading=True)
    elif item == "MENU":
        menu_return_state = "paused"
        menu_selected = 0
        game_state = "menu"
    elif item == "HOME SCREEN":
        start_transition("home")


def adjust_menu_item(idx, delta):
    global high_score_reset_flash
    if idx == 0:  # Volume
        settings["volume"] = max(0.0, min(1.0, round(settings["volume"] + delta * 0.1, 2)))
        if settings["volume"] > 0 and settings["muted"]:
            settings["muted"] = False
        apply_audio_settings()
    elif idx == 1:  # Mute
        settings["muted"] = not settings["muted"]
        apply_audio_settings()
    elif idx == 2:  # Difficulty
        settings["difficulty_idx"] = (settings["difficulty_idx"] + delta) % len(DIFFICULTIES)


def activate_menu_item(idx):
    global game_state, high_score_reset_flash
    if idx == 0:
        adjust_menu_item(0, 1)
    elif idx == 1:
        adjust_menu_item(1, 1)
    elif idx == 2:
        adjust_menu_item(2, 1)
    elif idx == 3:
        player.high_score = 0
        save_high_score(0)
        high_score_reset_flash = 2.0
    elif idx == 4:
        if menu_return_state == "paused":
            game_state = "paused"
        else:
            start_transition("home")


def activate_gameover_item(idx):
    if coop_gameover:
        return activate_coop_gameover_item(idx)
    item = gameover_items[idx]
    if item == "RESTART":
        begin_new_match(with_loading=True)
    elif item == "HOME SCREEN":
        start_transition("home")
    elif item == "QUIT":
        return False
    return True


def mp_submit_join():
    code = mp_net.sanitize_code(mp_game.mp_enter_code or mp_net.net.read_code_input())
    if len(code) < 5:
        mp_game.set_notice("Enter all 5 characters of the room code")
        return
    mp_net.net.blur_code_input()
    mp_game.mp_code_focused = False
    mp_game.mp_code = code
    mp_game.mp_mode = "connecting"
    mp_game.mp_starting_timer = 0.0
    mp_game.mp_selected = 0
    mp_net.net.join_room(code)


def mp_cancel_lobby():
    mp_net.net.blur_code_input()
    mp_game.mp_code_focused = False
    mp_net.net.leave()
    mp_game.mp_mode = "menu"
    mp_game.mp_selected = 0


def activate_mp_item(idx):
    cmd = mp_game.lobby_command(idx)
    if not cmd or not cmd.startswith("action:"):
        return
    item = cmd.split(":", 1)[1]
    mode = mp_game.mp_mode
    if mode == "menu":
        if item == "CREATE ROOM":
            code = mp_net.new_room_code()
            mp_game.mp_code = code
            mp_game.mp_mode = "waiting"
            mp_game.mp_selected = 0
            mp_net.net.create_room(code)
        elif item == "JOIN ROOM":
            mp_game.mp_mode = "enter_code"
            mp_game.mp_enter_code = ""
            mp_game.mp_selected = 0
            mp_game.mp_code_focused = not IS_TOUCH_DEVICE
            if mp_game.mp_code_focused:
                mp_net.net.focus_code_input("")
            else:
                mp_net.net.blur_code_input()
                mp_net.net.set_code("")
        elif item == "CHANGE HERO":
            global char_cursor, char_return_action
            char_cursor = selected_character_idx
            char_return_action = "mp_lobby"
            start_transition("characters")
        elif item == "BACK":
            start_transition("home")
    elif mode == "enter_code":
        if item == "JOIN ROOM":
            mp_submit_join()
        elif item == "CANCEL":
            mp_cancel_lobby()
    elif mode == "waiting":
        if item == "COPY CODE":
            mp_net.net.copy_text(mp_game.mp_code)
            mp_game.set_notice(f"ROOM CODE {mp_game.mp_code} COPIED!", 2.5)
        elif item == "COPY INVITE LINK":
            url = mp_net.net.url_with_room(mp_game.mp_code)
            mp_net.net.copy_text(url)
            mp_game.set_notice("INVITE LINK COPIED - SHARE IT!", 2.5)
        elif item == "CANCEL ROOM":
            mp_cancel_lobby()
    elif mode in ("connecting", "starting"):
        mp_cancel_lobby()


def activate_spectate_item(idx):
    mp_leave_to_home("Left the room")


def activate_coop_gameover_item(idx):
    item = mp_game.coop_gameover_items[idx]
    mp_debug_trace("activate_coop_go", f"idx={idx},item={item},st={mp_net.net.status}")
    if item == "REMATCH":
        if mp_net.net.status != "connected" or mp_disconnect_active or mp_partner_silence >= MP_SILENCE_LIMIT:
            mp_game.set_notice("Partner disconnected - cannot rematch", 3.5)
            return True
        if mp_net.net.role == "host":
            mp_start_coop_match()
        else:
            mp_net.net.send({"t": "rematch"})
            mp_game.set_notice("Waiting for host to start the rematch...", 3.0)
    elif item == "LEAVE ROOM":
        mp_leave_to_home("Left the room")
    elif item == "HOME SCREEN":
        mp_leave_to_home()
    elif item == "QUIT":
        return False
    return True


# ---------------------------------------------------------------------------
# Mobile Gesture Handlers:
#   Hold left / right half of screen  -> move
#   Swipe left / right                -> slash in that direction
#   Double tap                        -> dash
#   Swipe up                          -> jump
# ---------------------------------------------------------------------------
def _mobile_recompute_dir():
    global mobile_move_dir
    if not mobile_touches:
        mobile_move_dir = 0
        return
    latest = max(mobile_touches.values(), key=lambda t: t["start_time"])
    mobile_move_dir = 1 if latest["x"] >= WIDTH / 2 else -1


def mobile_touch_down(touch_key, x, y, now):
    global MOBILE_CONTROLS, mobile_last_tap_time, mobile_last_tap_pos, pause_selected
    global game_state, boss, pending_boss_wave, char_cursor, char_return_action
    MOBILE_CONTROLS = True
    if game_state != "playing":
        return

    # HUD pause / reset buttons (solo only; ignored in co-op so gestures pass through)
    if not mp_active:
        if hud_pause_rect.collidepoint((int(x), int(y))):
            pause_selected = 0
            game_state = "paused"
            return
        if hud_reset_rect.collidepoint((int(x), int(y))):
            player.high_score = 0
            save_high_score(0)
            player.reset()
            skeletons.clear()
            boss = None
            pending_boss_wave = False
            pickups.clear()
            start_wave(1)
            char_cursor = selected_character_idx
            char_return_action = "begin_match"
            game_state = "characters"
            return

    side = 1 if x >= WIDTH / 2 else -1
    mobile_touches[touch_key] = {
        "start_x": x, "start_y": y, "x": x, "y": y,
        "start_time": now, "swipe_x": x, "swipe_y": y,
    }
    _mobile_recompute_dir()

    # Double tap -> dash
    if (now - mobile_last_tap_time <= MOBILE_DOUBLE_TAP_WINDOW
            and math.hypot(x - mobile_last_tap_pos[0], y - mobile_last_tap_pos[1]) <= MOBILE_DOUBLE_TAP_DIST):
        local_dash(side)
        mobile_last_tap_time = -10.0
    else:
        mobile_last_tap_time = now
        mobile_last_tap_pos = (x, y)


def mobile_touch_move(touch_key, x, y, now):
    if touch_key not in mobile_touches or game_state != "playing":
        return
    t = mobile_touches[touch_key]
    t["x"], t["y"] = x, y
    _mobile_recompute_dir()

    dx = x - t["swipe_x"]
    dy = y - t["swipe_y"]
    if math.hypot(dx, dy) < MOBILE_SWIPE_DIST:
        return

    if abs(dx) >= abs(dy) * 1.05:
        local_attack(1 if dx > 0 else -1)
    elif dy < 0:
        local_jump()
    else:
        return
    t["swipe_x"], t["swipe_y"] = x, y


def mobile_touch_up(touch_key, x, y, now):
    if touch_key not in mobile_touches:
        return
    t = mobile_touches.pop(touch_key)
    if game_state == "playing":
        # Catch very fast flicks with few/no FINGERMOTION events
        dx = x - t["swipe_x"]
        dy = y - t["swipe_y"]
        if math.hypot(dx, dy) >= MOBILE_SWIPE_DIST:
            if abs(dx) >= abs(dy) * 1.05:
                local_attack(1 if dx > 0 else -1)
            elif dy < 0:
                local_jump()
    _mobile_recompute_dir()


def draw_mobile_controls_hint():
    if not MOBILE_CONTROLS or game_state != "playing":
        return
    panel = pygame.Surface((WIDTH - 40, 30), pygame.SRCALPHA)
    pygame.draw.rect(panel, (10, 12, 22, 140), (0, 0, panel.get_width(), panel.get_height()), border_radius=8)
    screen.blit(panel, (20, HEIGHT - 40))
    txt = hud_small_font.render(
        "HOLD LEFT / RIGHT: MOVE  |  SWIPE LEFT / RIGHT: SLASH  |  DOUBLE TAP: DASH  |  SWIPE UP: JUMP",
        True, (215, 220, 235),
    )
    screen.blit(txt, txt.get_rect(center=(WIDTH // 2, HEIGHT - 25)))


# ---------------------------------------------------------------------------
# Shared Match Simulation (solo host & co-op host; guest renders snapshots)
# ---------------------------------------------------------------------------
def simulate_match(dt):
    global current_wave, wave_total_enemies, wave_spawned_count
    global wave_between_timer, spawn_timer, boss, pending_boss_wave
    global wave_banner_timer, wave_banner_title, wave_banner_sub
    global wave_killed_count, last_kill_x, shake_timer, shake_intensity
    global particles, popups, skeletons, pickups, afterimages
    global mp_team_score, mp_team_high, mp_new_record, coop_gameover

    if shake_timer > 0:
        shake_timer = max(0.0, shake_timer - dt)
        if shake_timer <= 0:
            shake_intensity = 0.0

    if wave_banner_timer > 0:
        wave_banner_timer = max(0.0, wave_banner_timer - dt)

    # Wave progression & Spawner
    if wave_between_timer > 0:
        wave_between_timer -= dt
        if wave_between_timer <= 0:
            if pending_boss_wave:
                start_boss_fight(current_wave // 5)
            else:
                start_wave(current_wave + 1)
    elif boss is None:
        if wave_spawned_count < wave_total_enemies:
            spawn_timer += dt
            if spawn_timer >= get_spawn_interval():
                spawn_skeleton()
                spawn_timer = 0.0
        elif len(skeletons) == 0:
            drop_x = max(120, min(WIDTH - 120, last_kill_x))
            pickups.append(Pickup(drop_x, "heart"))
            wave_between_timer = 2.6
            wave_banner_timer = 2.4
            wave_banner_title = f"WAVE {current_wave} CLEARED!"
            if current_wave % 5 == 0:
                pending_boss_wave = True
                wave_banner_sub = "Grab the Heart! Boss Approaching!"
            else:
                wave_banner_sub = "Grab the Heart for +25 HP!"

    keys = pygame.key.get_pressed()
    fighters = [player, coop_player] if mp_active else [player]

    # Local hero: full local physics;Partner hero: driven by guest's network input
    if not player.dead and player.health > 0:
        player.update(dt, keys, particles, afterimages, touch_dir=mobile_move_dir)
    if mp_active:
        guest_input["age"] = guest_input.get("age", 0.0) + dt
        mp_apply_guest_input(dt)

    # Death fade-out for fallen heroes
    for f in fighters:
        if not f.dead and f.health <= 0:
            f.health = 0
            f.dead = True
            f.fade_alpha = 255.0
            play_sfx(hero_hit_sound, restart=True)
            mp_emit_sfx("hurt")
            mp_emit_fx("burst", f.x + 96, f.y + 70, CRIMSON, 14)
            shake_timer = 0.22
            shake_intensity = 7.0
        if f.dead and f.fade_alpha > 0:
            f.fade_alpha = max(0.0, f.fade_alpha - dt * 220.0)

    alive = [f for f in fighters if not f.dead and f.health > 0]
    targets = alive if alive else fighters

    # Boss combat & update
    if boss is not None:
        boss.update(dt, targets)
        if not boss.dying:
            if boss.attacking and not boss.hit_registered and 0.36 <= boss.attack_timer <= 0.72:
                for f in alive:
                    if boss.attack_hitbox.colliderect(f.body_hitbox):
                        damage_fighter(f, boss.damage)
                        boss.hit_registered = True
                        break

            for f in alive:
                if f.attack_active and id(boss) not in f.hit_enemies:
                    if f.attack_hitbox.colliderect(boss.body_hitbox):
                        boss.take_damage(15, f, particles, popups)
                        f.hit_enemies.add(id(boss))
                        shake_timer = 0.12
                        shake_intensity = 4.5
                        mp_emit_sfx("growl" if boss.dying else "boss_hit")
                        mp_emit_fx("burst", boss.foot_x, boss.foot_y - 100, GOLD_BRIGHT, 8)
                if f.dashing and boss.dash_hit_cooldown <= 0:
                    if f.body_hitbox.colliderect(boss.body_hitbox):
                        boss.take_damage(20, f, particles, popups)
                        boss.dash_hit_cooldown = 0.40
                        shake_timer = 0.14
                        shake_intensity = 5.5
                        mp_emit_sfx("growl" if boss.dying else "boss_hit")

        if not boss.alive:
            pickups.append(Pickup(max(120, min(WIDTH - 120, boss.foot_x)), "heart"))
            boss = None
            pending_boss_wave = False
            wave_between_timer = 2.6
            wave_banner_timer = 2.4
            wave_banner_title = "DRAGON LORD VANQUISHED!"
            wave_banner_sub = "Grab the Heart! Next Wave Soon..."

    for enemy in skeletons:
        if not enemy.alive:
            continue

        enemy.update(dt, targets)
        if enemy.dying:
            continue

        # Enemy hits any living hero
        if enemy.attacking and not enemy.hit_registered:
            for f in alive:
                if enemy.attack_hitbox.colliderect(f.body_hitbox):
                    skel_dmg = DIFFICULTIES[settings["difficulty_idx"]]["skeleton_dmg"]
                    damage_fighter(f, skel_dmg)
                    enemy.hit_registered = True
                    break

        # Either hero's sword can slay the skeleton
        for f in alive:
            if f.attack_active and id(enemy) not in f.hit_enemies and not enemy.dying:
                if f.attack_hitbox.colliderect(enemy.body_hitbox):
                    enemy.start_death(f, particles, popups)
                    f.hit_enemies.add(id(enemy))
                    shake_timer = 0.10
                    shake_intensity = 4.0
                    wave_killed_count += 1
                    last_kill_x = enemy.x + 96
                    mp_emit_fx("burst", enemy.x + 96, enemy.y + 60, GOLD_BRIGHT, 10)

            # Either hero's dash can slay the skeleton
            if f.dashing and f.dash_kills < 5 and not enemy.dying:
                if f.body_hitbox.colliderect(enemy.body_hitbox):
                    enemy.start_death(f, particles, popups)
                    f.dash_kills += 1
                    shake_timer = 0.12
                    shake_intensity = 5.0
                    wave_killed_count += 1
                    last_kill_x = enemy.x + 96
                    mp_emit_fx("burst", enemy.x + 96, enemy.y + 60, GOLD_BRIGHT, 10)

    skeletons = [e for e in skeletons if e.alive]

    # Pickups update & collection (either hero can grab)
    for item in pickups:
        item.update(dt)
        if item.alive:
            for f in alive:
                if f.body_hitbox.colliderect(item.rect):
                    item.alive = False
                    if item.kind == "heart":
                        healed = min(25, f.max_health - f.health)
                        f.health = min(f.max_health, f.health + 25)
                        popups.append(FloatingText(item.x, item.y - 20, f"+{healed if healed > 0 else 25} HP", EMERALD))
                        mp_emit_fx("txt", item.x, item.y - 20, EMERALD, f"+{healed if healed > 0 else 25} HP")
                        mp_emit_fx("burst", item.x, item.y, CRIMSON, 12)
                        for _ in range(12):
                            particles.append(
                                Particle(
                                    item.x, item.y,
                                    random.uniform(-120, 120), random.uniform(-140, -20),
                                    random.uniform(2.5, 4.5), random.choice([CRIMSON, (255, 160, 180)]),
                                    random.uniform(0.3, 0.55), gravity=260.0,
                                )
                            )
                    break
    pickups = [item for item in pickups if item.alive]

    for p in particles:
        p.update(dt)
    particles = [p for p in particles if p.life > 0]

    for pop in popups:
        pop.update(dt)
    popups = [pop for pop in popups if pop.life > 0]

    for img in afterimages:
        img.update(dt)
    afterimages = [img for img in afterimages if img.life > 0]

    if mp_active:
        mp_team_score = player.score + coop_player.score
        if mp_team_score > mp_team_high:
            mp_team_high = mp_team_score
            record_high_score(mp_team_high)
        mp_new_record = mp_team_score > mp_high_at_start
        player.high_score = coop_player.high_score = mp_team_high
        if player.dead and coop_player.dead and game_state in ("playing", "spectating"):
            coop_gameover = True
            gameover_selected = 0
            start_transition("game_over")
        elif active_player.dead and game_state == "playing":
            mp_game.spectate_selected = 0
            start_transition("spectating")
    elif player.dead and game_state == "playing":
        gameover_selected = 0
        start_transition("game_over")


# ---------------------------------------------------------------------------
# 2-Player Co-op Networking Protocol (host authoritative)
# ---------------------------------------------------------------------------
def mp_start_coop_match():
    mp_debug_trace("start_coop_match")
    global mp_active, mp_team_high, mp_high_at_start, active_player
    mp_reset_disconnect_state()
    active_player = player
    mp_active = True
    mp_team_high = max(player.high_score, coop_player.high_score)
    mp_high_at_start = mp_team_high
    player.high_score = coop_player.high_score = mp_team_high
    mp_game.mp_mode = "in_game"
    mp_game.mp_notice_timer = 0.0
    begin_new_match(with_loading=True, force_transition=True)
    mp_net.net.send({
        "t": "start",
        "host_char": player.char_idx,
        "guest_char": coop_player.char_idx,
        "difficulty": settings["difficulty_idx"],
        "high": mp_team_high,
    })


def mp_build_state():
    return {
        "t": "state",
        "wave": current_wave,
        "rem": max(0, wave_total_enemies - wave_killed_count),
        "banner": [round(wave_banner_timer, 2), wave_banner_title, wave_banner_sub],
        "players": [mp_game.pack_fighter(player), mp_game.pack_fighter(coop_player)],
        "enemies": [mp_game.pack_skeleton(e) for e in skeletons],
        "boss": mp_game.pack_boss(boss) if boss is not None else None,
        "pickups": [[round(item.x), round(item.y), item.kind] for item in pickups],
        "shake": [round(shake_timer, 2), shake_intensity],
        "fx": mp_fx[:40],
        "sfx": mp_sfx[:8],
        "scores": [player.score, coop_player.score],
        "high": mp_team_high,
        "new": 1 if mp_new_record else 0,
        "over": 1 if coop_gameover else 0,
        "dc": [1 if mp_disconnect_active else 0, round(mp_disconnect_timer, 2), mp_disconnect_reason],
    }


def mp_apply_state(s, dt):
    global current_wave, wave_killed_count, wave_banner_timer, wave_banner_title, wave_banner_sub
    global shake_timer, shake_intensity, mp_remote_skeletons, mp_remote_boss, mp_remote_pickups
    global mp_boss_view, mp_team_score, mp_team_high, mp_new_record, gameover_selected
    global coop_gameover, mp_disconnect_active, mp_disconnect_timer, mp_disconnect_reason

    current_wave = s["wave"]
    wave_killed_count = max(0, wave_total_enemies - s["rem"])
    wave_banner_timer, wave_banner_title, wave_banner_sub = s["banner"]
    shake_timer, shake_intensity = s["shake"]
    dc = s.get("dc")
    if dc is not None:
        mp_disconnect_active = bool(dc[0])
        mp_disconnect_timer = float(dc[1])
        mp_disconnect_reason = str(dc[2] or "")
    mp_team_score = s["scores"][0] + s["scores"][1]
    mp_team_high = s["high"]
    mp_new_record = bool(s["new"])
    player.score, coop_player.score = s["scores"]
    player.high_score = coop_player.high_score = mp_team_high

    smooth = min(1.0, dt * 22.0)
    for f, d in ((player, s["players"][0]), (coop_player, s["players"][1])):
        px, py = f.x, f.y
        mp_game.unpack_fighter(f, d)
        f.x = px + (d["x"] - px) * smooth
        f.y = py + (d["y"] - py) * smooth
        f.update_hitbox()
        if f.dead and f.fade_alpha > 0:
            f.fade_alpha = max(0.0, f.fade_alpha - dt * 220.0)

    mp_remote_skeletons = [mp_game.RemoteSkeleton(d) for d in s["enemies"]]
    bd = s["boss"]
    if bd is not None:
        if mp_remote_boss is None:
            mp_remote_boss = mp_game.RemoteBoss(bd)
        else:
            mp_remote_boss.apply(bd)
        if mp_boss_view is None:
            mp_boss_view = type("BossView", (), {})()
        mp_boss_view.tier = bd["tier"]
        mp_boss_view.hp = bd["hp"]
        mp_boss_view.max_hp = bd["max"]
        mp_boss_view.display_hp = bd["dh"]
        mp_boss_view.alive = bool(bd["alive"])
    else:
        mp_remote_boss = None
        mp_boss_view = None
    mp_remote_pickups = [mp_game.make_remote_pickup(x, y, kind) for x, y, kind in s["pickups"]]

    mp_game.spawn_fx(s["fx"], particles, popups)
    for snd in s["sfx"]:
        if snd == "slash":
            play_sfx(slash_sound, restart=True)
        elif snd == "hurt":
            play_sfx(hero_hit_sound, restart=True)
        elif snd == "growl":
            play_sfx(boss_growl_sound, restart=True)
        elif snd == "boss_hit":
            play_sfx(boss_hit_sound, restart=True)

    if s["over"] and game_state in ("playing", "spectating") and player.dead and coop_player.dead:
        coop_gameover = True
        gameover_selected = 0
        start_transition("game_over")
    elif active_player.dead and game_state == "playing" and not (player.dead and coop_player.dead):
        mp_game.spectate_selected = 0
        start_transition("spectating")


def mp_apply_guest_input(dt):
    global guest_input, guest_prev
    g = guest_input
    # Drop stale input if partner's connection stalls
    if g.get("age", 0.0) > 1.5:
        g = {"dir": 0, "atk": 0, "jump": 0, "dash": 0, "age": 0.0}
        guest_input = g
    f = coop_player
    if f.dead or f.health <= 0:
        return
    if g.get("atk") and not guest_prev["atk"]:
        if g.get("face"):
            f.direction = g["face"]
        # start_attack plays slash on host; guest already played it locally on input
        f.start_attack()
    if g.get("jump") and not guest_prev["jump"]:
        f.queue_jump()
    if g.get("dash") and not guest_prev["dash"]:
        if g.get("face"):
            f.direction = g["face"]
        f.start_dash()
    guest_prev = {"atk": int(bool(g.get("atk"))), "jump": int(bool(g.get("jump"))), "dash": int(bool(g.get("dash")))}
    f.update(dt, EMPTY_KEYS, particles, afterimages, touch_dir=g.get("dir", 0))


def mp_handle_msg(msg):
    try:
        _mp_handle_msg(msg)
    except Exception as e:
        import traceback
        traceback.print_exc()
        print("MP message error:", type(e).__name__, e)
        mp_game.set_notice("Sync hiccup - reconnecting...", 2.0)


def _mp_handle_msg(msg):
    global mp_active, mp_team_high, mp_high_at_start, coop_gameover, guest_input, active_player
    t = msg.get("t")
    net = mp_net.net
    if t == "hello":
        if net.role == "host":
            if not mp_active:
                set_fighter_character(coop_player, msg.get("char", 0))
                mp_start_coop_match()
            else:
                # Guest retries hello until it receives start; keep replying
                mp_net.net.send({
                    "t": "start",
                    "host_char": player.char_idx,
                    "guest_char": coop_player.char_idx,
                    "difficulty": settings["difficulty_idx"],
                    "high": mp_team_high,
                })
    elif t == "start":
        if net.role == "guest" and not mp_active:
            set_fighter_character(player, msg.get("host_char", 0))
            set_fighter_character(coop_player, msg.get("guest_char", 0))
            settings["difficulty_idx"] = msg.get("difficulty", 1)
            mp_team_high = msg.get("high", player.high_score)
            mp_high_at_start = mp_team_high
            player.high_score = coop_player.high_score = mp_team_high
            active_player = coop_player
            mp_active = True
            coop_gameover = False
            mp_game.mp_mode = "in_game"
            mp_game.mp_notice_timer = 0.0
            begin_new_match(with_loading=True, force_transition=True)
    elif t == "input":
        if net.role == "host":
            msg["age"] = 0.0
            guest_input = msg
    elif t == "state":
        if net.role == "guest":
            if not mp_active:
                # Missed the start packet but host is already simulating
                mp_handle_msg({"t": "start", "host_char": selected_character_idx,
                               "guest_char": selected_character_idx})
            mp_apply_state(msg, 1.0 / max(30.0, FPS))
    elif t == "rematch":
        if net.role == "host" and mp_active:
            mp_start_coop_match()
    elif t == "ping":
        pass
    elif t == "end_inactive_match":
        if mp_active and game_state != "game_over" and not coop_gameover:
            mp_finish_disconnect_gameover(str(msg.get("reason") or "Partner disconnected"), notify=False)
    elif t == "leave":
        if mp_active:
            if game_state == "game_over" or coop_gameover:
                mp_game.set_notice("Your partner left the room", 4.0)
                net.leave()
            else:
                mp_begin_disconnect_countdown("Partner left the game", cancelable=False)


def mp_handle_net_events(items):
    global mp_hello_timer
    net = mp_net.net
    global mp_partner_silence
    for item in items:
        t = item.get("type")
        d = item.get("data")
        if mp_active and t in ("msg", "connected"):
            mp_partner_silence = 0.0
        if t == "disconnected" and mp_active:
            if game_state == "game_over" or coop_gameover:
                mp_game.set_notice("Partner disconnected", 4.0)
                net.leave()
            else:
                mp_begin_disconnect_countdown("Partner disconnected", cancelable=False)
            continue
        elif t == "error":
            dtext = str(d or "")
            low = dtext.lower()
            if mp_active:
                if game_state == "game_over" or coop_gameover:
                    mp_game.set_notice("Connection lost", 4.0)
                    net.leave()
                else:
                    mp_begin_disconnect_countdown("Connection lost", cancelable=False)
                continue
            if mp_game.mp_mode == "menu":
                net.leave()
                continue
            if "unavailable-id" in low:
                msg = "Room code busy - tap CREATE ROOM again"
            elif "peer-unavailable" in low or "not found" in low or "unavailable" in low:
                msg = "Room not found - check code and try again"
            elif "timeout" in low or "timed out" in low:
                msg = "Connection timed out - try again"
            else:
                msg = "Connection error - try again"
            mp_cancel_lobby()
            mp_game.set_notice(msg, 4.5)
        elif t == "connected":
            if not mp_active:
                mp_game.mp_mode = "starting"
                mp_game.mp_starting_timer = 0.0
                mp_hello_timer = 0.0
            net.send({"t": "hello", "char": selected_character_idx})
        elif t == "status" and d == "waiting" and mp_game.mp_mode == "waiting":
            mp_game.set_notice("Room created - waiting for player 2", 2.0)
        elif t == "status" and d == "connecting" and mp_game.mp_mode == "connecting":
            mp_game.set_notice("Connecting...", 2.0)


# ---------------------------------------------------------------------------
# Main Loop (async for desktop & pygbag web/mobile compatibility)
# ---------------------------------------------------------------------------
async def main():
    global running, game_state, home_selected, char_cursor, char_return_action
    global pause_selected, menu_selected, gameover_selected
    global wave_banner_timer, wave_banner_title, wave_banner_sub, wave_between_timer
    global spawn_timer, wave_killed_count, boss, pending_boss_wave
    global skeletons, pickups, particles, popups, afterimages
    global last_kill_x, shake_timer, shake_intensity
    global fade_alpha, fade_dir, fade_callback
    global MOBILE_CONTROLS, mobile_touches, mobile_move_dir
    global mobile_last_tap_time, mobile_last_tap_pos, mobile_last_finger_time
    global mp_state_timer, mp_input_timer, mp_hello_timer, guest_input, mp_ping_timer, mp_partner_silence

    clock = pygame.time.Clock()
    running = True
    active_rects = []
    net = mp_net.net
    title_timer = 0.0

    def update_window_title(dt):
        nonlocal title_timer
        if not MP_DEBUG:
            return
        title_timer += dt
        if title_timer < 0.25:
            return
        title_timer = 0.0
        try:
            _platform.document.title = (
                f"LK {MP_BUILD} tk={pygame.time.get_ticks()} gs={game_state} m={mp_game.mp_mode} "
                f"{net.role or '-'} st={net.status} act={int(mp_active)} tx={net.tx} rx={net.rx} "
                f"room={net.room} code={mp_game.mp_enter_code} dc={int(mp_disconnect_active)}:{mp_disconnect_timer:.1f} st={net.status} sel={gameover_selected}"
            )
        except Exception:
            pass

    # Auto-join via invite link ?room=XXXXX
    if IS_WEB:
        auto_code = net.auto_join_room()
        if auto_code:
            mp_game.mp_enter_code = auto_code
            mp_submit_join()
            game_state = "mp_lobby"
            loading_progress = loading_duration

    while running:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)
        ensure_audio_running(dt)

        # Network poll runs every frame (pygbag yields to JS on asyncio.sleep(0))
        if net.available:
            events = net.poll()
            if events:
                mp_handle_net_events(events)
            msgs = net.take_messages()
            if mp_active and msgs:
                mp_partner_silence = 0.0
            for msg in msgs:
                if isinstance(msg, dict):
                    mp_handle_msg(msg)
            net.read_code_input()

        if mp_active:
            mp_update_disconnect_timer(dt)

        mp_debug_tick()
        update_window_title(dt)

        if game_state != "playing" and game_state != "spectating" and mobile_touches:
            mobile_touches.clear()
            mobile_move_dir = 0
            mobile_last_tap_time = -10.0

        for event in pygame.event.get():
            now = pygame.time.get_ticks() / 1000.0

            if event.type == pygame.QUIT:
                running = False
                break

            # Mobile finger events (pygbag coordinates are normalized 0..1)
            if event.type == pygame.FINGERDOWN:
                MOBILE_CONTROLS = True
                mobile_last_finger_time = now
                mobile_touch_down(event.finger_id, event.x * WIDTH, event.y * HEIGHT, now)
                continue

            if event.type == pygame.FINGERMOTION:
                if MOBILE_CONTROLS:
                    mobile_last_finger_time = now
                    mobile_touch_move(event.finger_id, event.x * WIDTH, event.y * HEIGHT, now)
                continue

            if event.type == pygame.FINGERUP:
                if MOBILE_CONTROLS:
                    mobile_last_finger_time = now
                    mobile_touch_up(event.finger_id, event.x * WIDTH, event.y * HEIGHT, now)
                continue

            # Fallback for browsers that emit only touch-generated mouse events
            if event.type == pygame.MOUSEMOTION and game_state == "playing" and MOBILE_CONTROLS and getattr(event, "touch", False):
                mobile_touch_move("mouse", event.pos[0], event.pos[1], now)
                continue

            # Mouse hover & click support for active menu screens
            if event.type == pygame.MOUSEMOTION and active_rects:
                for i, r in enumerate(active_rects):
                    if r.collidepoint(event.pos):
                        if game_state == "home":
                            home_selected = i
                        elif game_state == "characters":
                            char_cursor = i
                        elif game_state == "paused":
                            pause_selected = i
                        elif game_state == "menu":
                            menu_selected = i
                        elif game_state == "game_over":
                            gameover_selected = i
                        elif game_state == "mp_lobby":
                            mp_game.mp_selected = i
                        elif game_state == "spectating":
                            mp_game.spectate_selected = i

            if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                if game_state == "playing" and MOBILE_CONTROLS and "mouse" in mobile_touches and getattr(event, "touch", False):
                    mobile_touch_up("mouse", event.pos[0], event.pos[1], now)
                    continue

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if game_state == "playing" and MOBILE_CONTROLS and (
                    getattr(event, "touch", False) or now - mobile_last_finger_time < 0.25
                ):
                    # Synthetic mouse event created by a finger touch; gestures already handled
                    continue
                if game_state == "playing" and IS_TOUCH_DEVICE and not MOBILE_CONTROLS and getattr(event, "touch", False):
                    MOBILE_CONTROLS = True
                    mobile_touch_down("mouse", event.pos[0], event.pos[1], now)
                    continue
                if game_state == "playing" and not mp_active:
                    if hud_pause_rect.collidepoint(event.pos):
                        pause_selected = 0
                        game_state = "paused"
                    elif hud_reset_rect.collidepoint(event.pos):
                        player.high_score = 0
                        save_high_score(0)
                        player.reset()
                        skeletons.clear()
                        boss = None
                        pending_boss_wave = False
                        pickups.clear()
                        start_wave(1)
                        char_cursor = selected_character_idx
                        char_return_action = "begin_match"
                        game_state = "characters"
                elif game_state == "characters" and char_back_rect.collidepoint(event.pos):
                    if char_return_action == "begin_match":
                        char_return_action = "home"
                        game_state = "playing"
                    else:
                        start_transition("home")
                else:
                    for i, r in enumerate(active_rects):
                        if r.collidepoint(event.pos):
                            if game_state == "home":
                                running = activate_home_item(i)
                            elif game_state == "characters":
                                char_cursor = i
                                select_character(i)
                                if char_return_action == "begin_match":
                                    char_return_action = "home"
                                    begin_new_match(with_loading=False)
                                elif char_return_action == "mp_lobby":
                                    char_return_action = "home"
                                    start_transition("mp_lobby")
                                else:
                                    start_transition("home")
                            elif game_state == "paused":
                                activate_pause_item(i)
                            elif game_state == "menu":
                                if i in menu_arrow_rects:
                                    left_rect, right_rect = menu_arrow_rects[i]
                                    if left_rect.collidepoint(event.pos):
                                        adjust_menu_item(i, -1)
                                    elif right_rect.collidepoint(event.pos):
                                        adjust_menu_item(i, 1)
                                else:
                                    activate_menu_item(i)
                            elif game_state == "game_over":
                                running = activate_gameover_item(i)
                            elif game_state == "mp_lobby":
                                activate_mp_item(i)
                            elif game_state == "spectating":
                                activate_spectate_item(i)
                            break

            # Keyboard controls
            if event.type == pygame.KEYDOWN:
                if game_state == "playing":
                    if event.key in (pygame.K_ESCAPE, pygame.K_p):
                        if not mp_active:
                            pause_selected = 0
                            game_state = "paused"
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_e):
                        local_attack()
                    elif event.key in (pygame.K_UP, pygame.K_w, pygame.K_SPACE):
                        local_jump()
                    elif event.key in (pygame.K_q, pygame.K_LSHIFT, pygame.K_RSHIFT):
                        local_dash()

                elif game_state == "home":
                    if event.key in (pygame.K_UP, pygame.K_w):
                        home_selected = (home_selected - 1) % len(home_items)
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        home_selected = (home_selected + 1) % len(home_items)
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                        running = activate_home_item(home_selected)

                elif game_state == "characters":
                    if event.key == pygame.K_ESCAPE:
                        if char_return_action == "begin_match":
                            char_return_action = "home"
                            game_state = "playing"
                        else:
                            start_transition("home")
                    elif event.key in (pygame.K_LEFT, pygame.K_a):
                        char_cursor = (char_cursor - 1) % len(CHARACTER_PACKS)
                    elif event.key in (pygame.K_RIGHT, pygame.K_d):
                        char_cursor = (char_cursor + 1) % len(CHARACTER_PACKS)
                    elif event.key in (pygame.K_UP, pygame.K_w):
                        char_cursor = (char_cursor - 5) % len(CHARACTER_PACKS)
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        char_cursor = (char_cursor + 5) % len(CHARACTER_PACKS)
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                        select_character(char_cursor)
                        if char_return_action == "begin_match":
                            char_return_action = "home"
                            begin_new_match(with_loading=False)
                        else:
                            start_transition("home")

                elif game_state == "paused":
                    if event.key in (pygame.K_ESCAPE, pygame.K_p):
                        game_state = "playing"
                    elif event.key in (pygame.K_UP, pygame.K_w):
                        pause_selected = (pause_selected - 1) % len(pause_items)
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        pause_selected = (pause_selected + 1) % len(pause_items)
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                        activate_pause_item(pause_selected)

                elif game_state == "menu":
                    if event.key == pygame.K_ESCAPE:
                        activate_menu_item(4)
                    elif event.key in (pygame.K_UP, pygame.K_w):
                        menu_selected = (menu_selected - 1) % len(menu_items)
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        menu_selected = (menu_selected + 1) % len(menu_items)
                    elif event.key in (pygame.K_LEFT, pygame.K_a):
                        adjust_menu_item(menu_selected, -1)
                    elif event.key in (pygame.K_RIGHT, pygame.K_d):
                        adjust_menu_item(menu_selected, 1)
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                        activate_menu_item(menu_selected)

                elif game_state == "game_over":
                    items = mp_game.coop_gameover_items if coop_gameover else gameover_items
                    if event.key in (pygame.K_UP, pygame.K_w):
                        gameover_selected = (gameover_selected - 1) % len(items)
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        gameover_selected = (gameover_selected + 1) % len(items)
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                        running = activate_gameover_item(gameover_selected)

                elif game_state == "mp_lobby":
                    if mp_game.mp_mode == "enter_code" and mp_game.mp_code_focused:
                        # Hidden HTML input owns typing; don't let W/S/Space navigate keypad
                        if event.key == pygame.K_ESCAPE:
                            mp_cancel_lobby()
                        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                            if len(mp_game.mp_enter_code) == 5:
                                mp_submit_join()
                            else:
                                mp_game.set_notice("Enter all 5 characters of the room code")
                        continue
                    count = max(1, len(mp_game.lobby_targets))
                    if event.key in (pygame.K_UP, pygame.K_w):
                        mp_game.mp_selected = (mp_game.mp_selected - 1) % count
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        mp_game.mp_selected = (mp_game.mp_selected + 1) % count
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                        activate_mp_item(mp_game.mp_selected)
                    elif event.key == pygame.K_ESCAPE:
                        if mp_game.mp_mode == "menu":
                            start_transition("home")
                        else:
                            mp_cancel_lobby()

                elif game_state == "spectating":
                    if event.key in (pygame.K_UP, pygame.K_w):
                        mp_game.spectate_selected = (mp_game.spectate_selected - 1) % len(mp_game.spectate_items)
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        mp_game.spectate_selected = (mp_game.spectate_selected + 1) % len(mp_game.spectate_items)
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                        activate_spectate_item(mp_game.spectate_selected)

        if not running:
            break

        # -----------------------------------------------------------------------
        # Update & Render Current Screen
        # -----------------------------------------------------------------------
        active_rects = []

        if game_state == "loading":
            draw_loading_screen(dt)

        elif game_state == "home":
            active_rects = draw_home_screen(dt)

        elif game_state == "characters":
            active_rects = draw_characters_screen(dt)

        elif game_state == "paused":
            active_rects = draw_pause_screen(dt)

        elif game_state == "menu":
            active_rects = draw_menu_screen(dt)

        elif game_state == "game_over":
            if coop_gameover:
                active_rects = mp_game.draw_coop_game_over(
                    dt, mp_team_score, mp_team_high,
                    player.score, coop_player.score, mp_new_record,
                )
            else:
                active_rects = draw_game_over_screen(dt)

        elif game_state == "mp_lobby":
            if mp_game.mp_mode == "connecting":
                mp_game.mp_starting_timer += dt
                if mp_game.mp_starting_timer > 24.0:
                    mp_cancel_lobby()
                    mp_game.set_notice("Connection timed out - check code and try again", 4.5)
            if mp_game.mp_mode == "starting":
                mp_game.mp_starting_timer += dt
                mp_hello_timer += dt
                if mp_hello_timer >= 0.5:
                    mp_hello_timer = 0.0
                    net.send({"t": "hello", "char": selected_character_idx})
                if mp_game.mp_starting_timer > 20.0:
                    mp_cancel_lobby()
                    mp_game.set_notice("Match start timed out - try again", 4.0)
            # Desktop keyboard input for the 5-character room code
            if mp_game.mp_mode == "enter_code" and mp_game.mp_code_focused:
                typed = net.read_code_input()
                mp_game.mp_enter_code = mp_net.sanitize_code(typed)
                if len(mp_game.mp_enter_code) == 5:
                    mp_submit_join()
            active_rects = mp_game.draw_mp_lobby(dt, net, selected_character_idx)

        elif game_state == "spectating":
            if mp_active and net.role == "host":
                simulate_match(dt)
            else:
                wave_banner_timer = max(0.0, wave_banner_timer - dt)
                shake_timer = max(0.0, shake_timer - dt)
                for p in particles:
                    p.update(dt)
                particles = [p for p in particles if p.life > 0]
                for pop in popups:
                    pop.update(dt)
                popups = [pop for pop in popups if pop.life > 0]
            active_rects = mp_game.draw_spectating(dt, net)
            if mp_disconnect_active:
                rem = max(0.0, MP_PARTNER_TIMER_SEC - mp_disconnect_timer)
                mp_game.draw_mp_disconnect_overlay(rem, mp_disconnect_reason)

        elif game_state == "playing":
            if not mp_active or net.role == "host":
                simulate_match(dt)
            else:
                # Guest interpolates particles/popups between host snapshots
                wave_banner_timer = max(0.0, wave_banner_timer - dt)
                shake_timer = max(0.0, shake_timer - dt)
                for p in particles:
                    p.update(dt)
                particles = [p for p in particles if p.life > 0]
                for pop in popups:
                    pop.update(dt)
                popups = [pop for pop in popups if pop.life > 0]

            # Screen shake offset
            ox = oy = 0.0
            if shake_timer > 0:
                ox = random.uniform(-shake_intensity, shake_intensity)
                oy = random.uniform(-shake_intensity, shake_intensity)
            draw_arena(ox, oy)
            if mp_disconnect_active:
                rem = max(0.0, MP_PARTNER_TIMER_SEC - mp_disconnect_timer)
                mp_game.draw_mp_disconnect_overlay(rem, mp_disconnect_reason)

        # -----------------------------------------------------------------------
        # Co-op networking: send guest input / host authoritative state
        # -----------------------------------------------------------------------
        if mp_active and net.status == "connected" and not mp_debug_mute:
            if net.role == "guest":
                if game_state == "playing" and not local_fighter().dead:
                    mp_input_timer += dt
                    keys = pygame.key.get_pressed()
                    move = mobile_move_dir
                    if move == 0:
                        move = (1 if (keys[pygame.K_RIGHT] or keys[pygame.K_d]) else 0) - (1 if (keys[pygame.K_LEFT] or keys[pygame.K_a]) else 0)
                    if mp_input_timer >= 0.05 or mp_pending_input["atk"] or mp_pending_input["jump"] or mp_pending_input["dash"]:
                        net.send({
                            "t": "input",
                            "dir": move,
                            "face": local_fighter().direction,
                            "atk": 1 if mp_pending_input["atk"] else 0,
                            "jump": 1 if mp_pending_input["jump"] else 0,
                            "dash": 1 if mp_pending_input["dash"] else 0,
                        })
                        mp_pending_input["atk"] = False
                        mp_pending_input["jump"] = False
                        mp_pending_input["dash"] = False
                        mp_input_timer = 0.0
                        mp_ping_timer = 0.0
                else:
                    # Heartbeat while dead/spectating/game-over so host knows we are still connected
                    mp_ping_timer += dt
                    if mp_ping_timer >= 0.4:
                        net.send({"t": "ping"})
                        mp_ping_timer = 0.0
            elif net.role == "host":
                mp_state_timer += dt
                if mp_state_timer >= 0.05 or mp_fx or mp_sfx:
                    net.send(mp_build_state())
                    mp_fx.clear()
                    mp_sfx.clear()
                    mp_state_timer = 0.0

        # Smooth Fade Transition Overlay
        if fade_dir != 0:
            fade_alpha += fade_dir * 720.0 * dt
            if fade_dir == 1 and fade_alpha >= 255.0:
                fade_alpha = 255.0
                fade_dir = -1
                if fade_callback:
                    cb = fade_callback
                    fade_callback = None
                    cb()
            elif fade_dir == -1 and fade_alpha <= 0.0:
                fade_alpha = 0.0
                fade_dir = 0

        if fade_alpha > 0:
            fade_surf = pygame.Surface((WIDTH, HEIGHT))
            fade_surf.fill(BLACK)
            fade_surf.set_alpha(int(fade_alpha))
            screen.blit(fade_surf, (0, 0))

        pygame.display.update()
        await asyncio.sleep(0)

    pygame.quit()


if __name__ == "__main__":
    if MP_DEBUG:
        try:
            _platform.document.title = f"LK {MP_BUILD} py-enter"
        except Exception:
            pass
    asyncio.run(main())
