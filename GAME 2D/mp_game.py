"""2-player co-op UI & snapshot helpers for THE LAST KNIGHT."""
import math
import random
import pygame

# Colors / fonts are imported from main at runtime via init(main_mod)
M = None
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def init(main_module):
    global M
    M = main_module


# ---------------------------------------------------------------------------
# Multiplayer Lobby / Spectator / Co-op Game Over UI
# ---------------------------------------------------------------------------
mp_items = ["CREATE ROOM", "JOIN ROOM", "CHANGE HERO", "BACK"]
mp_selected = 0
mp_hover = [1.0, 0.0, 0.0, 0.0]
mp_mode = "menu"  # menu / enter_code / waiting / connecting / starting / in_game
mp_code = ""
mp_notice = ""
mp_notice_timer = 0.0
mp_enter_code = ""
mp_code_focused = False
mp_starting_timer = 0.0
lobby_targets = []

spectate_items = ["LEAVE ROOM", "HOME SCREEN"]
spectate_selected = 0
spectate_hover = [1.0, 0.0]

# Co-op game over uses its own item list; solo retains original three items
coop_gameover_items = ["REMATCH", "LEAVE ROOM", "HOME SCREEN", "QUIT"]


def set_notice(text, duration=3.5):
    global mp_notice, mp_notice_timer
    mp_notice = text
    mp_notice_timer = duration


def _button(screen, rect, label, idx, anim=0.14, accent=None):
    global mp_hover
    while len(mp_hover) <= idx:
        mp_hover.append(0.0)
    target = 1.0 if idx == mp_selected else 0.0
    mp_hover[idx] += (target - mp_hover[idx]) * min(1.0, anim)
    M.draw_menu_button(
        screen, rect, label,
        selected=(idx == mp_selected), hover_anim=mp_hover[idx],
        accent=accent or M.GOLD,
    )


def draw_mp_lobby(dt, net, selected_character_idx):
    global mp_notice_timer, lobby_targets
    W, H = M.WIDTH, M.HEIGHT
    if mp_notice_timer > 0:
        mp_notice_timer = max(0.0, mp_notice_timer - dt)
    anim = min(1.0, dt * 14.0)

    M.screen.blit(M.start_menu_bg, (0, 0))
    dim = pygame.Surface((W, H), pygame.SRCALPHA)
    dim.fill((8, 10, 18, 210))
    M.screen.blit(dim, (0, 0))
    M.embers.update(dt)
    M.embers.draw(M.screen)

    panel = pygame.Rect(W // 2 - 280, 48, 560, 510)
    M.draw_rounded_panel(M.screen, panel, (16, 18, 30, 244), M.GOLD, radius=16, border_w=2)

    title = M.menu_title_font.render("2-PLAYER CO-OP", True, M.GOLD_BRIGHT)
    M.screen.blit(title, title.get_rect(center=(W // 2, 92)))

    hero_name = M.CHARACTER_PACKS[selected_character_idx]["name"]
    hero_txt = M.hud_small_font.render(f"YOUR HERO: {hero_name}", True, M.SKY_BLUE)
    M.screen.blit(hero_txt, hero_txt.get_rect(center=(W // 2, 134)))

    rects = []
    lobby_targets = []

    def add(rect, label, target):
        i = len(rects)
        rects.append(rect)
        lobby_targets.append(target)
        _button(M.screen, rect, label, i, anim=anim)

    if mp_mode == "menu":
        sub = M.hint_font.render(
            "Create a room and share the code, or join your friend's room.",
            True, M.MUTED_TEXT,
        )
        M.screen.blit(sub, sub.get_rect(center=(W // 2, 174)))
        for rect, label in zip(
            M.get_button_rects(len(mp_items), 215, width=320, height=48, gap=14), mp_items
        ):
            add(rect, label, "action:" + label)

    elif mp_mode == "enter_code":
        sub = M.subtitle_font.render("ENTER ROOM CODE", True, M.GOLD_BRIGHT)
        M.screen.blit(sub, sub.get_rect(center=(W // 2, 170)))
        box = pygame.Rect(W // 2 - 145, 192, 290, 62)
        M.draw_rounded_panel(M.screen, box, (24, 26, 42, 235), M.GOLD, radius=12, border_w=2)
        shown = " ".join(list(mp_enter_code.ljust(5, "_")))
        code_txt = M.gameover_score_font.render(shown, True, M.GOLD_BRIGHT)
        M.screen.blit(code_txt, code_txt.get_rect(center=box.center))

        # On-screen keypad so mobile players never depend on the soft keyboard
        key_font = M.hud_small_font
        kw, kh, kgap = 52, 32, 6
        kx0 = W // 2 - (8 * kw + 7 * kgap) // 2
        for i, ch in enumerate(CODE_ALPHABET):
            col, row = i % 8, i // 8
            r = pygame.Rect(kx0 + col * (kw + kgap), 266 + row * (kh + kgap), kw, kh)
            add(r, ch, ("char", ch))

        util_rects = [
            pygame.Rect(W // 2 - 136, 420, 130, 32),
            pygame.Rect(W // 2 + 6, 420, 130, 32),
        ]
        for r, label in zip(util_rects, ("DELETE", "CLEAR")):
            add(r, label, ("util", label))

        action_rects = [
            pygame.Rect(W // 2 - 226, 464, 220, 42),
            pygame.Rect(W // 2 + 6, 464, 220, 42),
        ]
        for r, label in zip(action_rects, ("JOIN ROOM", "CANCEL")):
            add(r, label, "action:" + label)

    elif mp_mode == "waiting":
        sub = M.subtitle_font.render("ROOM CODE", True, M.GOLD_BRIGHT)
        M.screen.blit(sub, sub.get_rect(center=(W // 2, 185)))
        box = pygame.Rect(W // 2 - 145, 222, 290, 78)
        M.draw_rounded_panel(M.screen, box, (24, 26, 42, 235), M.EMERALD, radius=12, border_w=2)
        code_txt = M.gameover_score_font.render(mp_code, True, M.GOLD_BRIGHT)
        M.screen.blit(code_txt, code_txt.get_rect(center=box.center))

        wait_txt = M.subtitle_font.render("SHARE THIS CODE WITH YOUR FRIEND", True, M.WHITE)
        M.screen.blit(wait_txt, wait_txt.get_rect(center=(W // 2, 332)))
        blink = (pygame.time.get_ticks() // 650) % 2 == 0
        if blink:
            w2 = M.hint_font.render("WAITING FOR PLAYER 2 TO JOIN...", True, M.SKY_BLUE)
            M.screen.blit(w2, w2.get_rect(center=(W // 2, 368)))

        for rect, label in zip(
            M.get_button_rects(3, 398, width=270, height=36, gap=7),
            ("COPY CODE", "COPY INVITE LINK", "CANCEL ROOM"),
        ):
            add(rect, label, "action:" + label)

    elif mp_mode == "connecting":
        sub = M.subtitle_font.render(f"CONNECTING TO {mp_code}...", True, M.GOLD_BRIGHT)
        M.screen.blit(sub, sub.get_rect(center=(W // 2, 260)))
        hint = M.hint_font.render("Make sure your friend keeps the room open.", True, M.MUTED_TEXT)
        M.screen.blit(hint, hint.get_rect(center=(W // 2, 310)))
        if getattr(M, "MP_DEBUG", False):
            d = M.hint_font.render(
                f"{net.role or '?'} | {net.status} | tx {net.tx} rx {net.rx}  (build {M.MP_BUILD})",
                True, M.SKY_BLUE,
            )
            M.screen.blit(d, d.get_rect(center=(W // 2, 342)))
        rect = M.get_button_rects(1, 375, width=280, height=46, gap=14)[0]
        add(rect, "CANCEL", "action:CANCEL")

    elif mp_mode == "starting":
        sub = M.subtitle_font.render("PLAYER 2 CONNECTED!", True, M.EMERALD)
        M.screen.blit(sub, sub.get_rect(center=(W // 2, 220)))
        hint = M.hint_font.render("Starting co-op match...", True, M.GOLD_BRIGHT)
        M.screen.blit(hint, hint.get_rect(center=(W // 2, 275)))
        if getattr(M, "MP_DEBUG", False):
            d = M.hint_font.render(
                f"{net.role or '?'} | {net.status} | tx {net.tx} rx {net.rx} | t={mp_starting_timer:.0f}s",
                True, M.SKY_BLUE,
            )
            M.screen.blit(d, d.get_rect(center=(W // 2, 312)))
        rect = M.get_button_rects(1, 375, width=280, height=46, gap=14)[0]
        add(rect, "CANCEL", "action:CANCEL")

    if mp_notice_timer > 0 and mp_notice:
        n_rect = pygame.Rect(W // 2 - 230, 522, 460, 32)
        M.draw_rounded_panel(M.screen, n_rect, (60, 22, 28, 230), M.CRIMSON, radius=8, border_w=1)
        n_txt = M.hud_small_font.render(mp_notice, True, M.WHITE)
        M.screen.blit(n_txt, n_txt.get_rect(center=n_rect.center))

    if getattr(M, "IS_TOUCH_DEVICE", False):
        hint_txt = "Tap letters to enter code" if mp_mode == "enter_code" else "Tap a button to select"
    elif mp_mode == "enter_code":
        hint_txt = "Type code or click letters   |   ENTER: Join   |   ESC: Back"
    else:
        hint_txt = "UP / DOWN: Navigate   |   ENTER: Select   |   ESC: Back"
    hint = M.hint_font.render(hint_txt, True, M.MUTED_TEXT)
    M.screen.blit(hint, hint.get_rect(center=(W // 2, H - 20)))
    if getattr(M, "MP_DEBUG", False):
        ver = M.hint_font.render(M.MP_BUILD, True, (90, 96, 120))
        M.screen.blit(ver, (W // 2 - 270, H - 66))
    return rects


def lobby_command(idx):
    """Turn a clicked/navigated lobby button index into an action command."""
    global mp_enter_code
    if idx < 0 or idx >= len(lobby_targets):
        return None
    target = lobby_targets[idx]
    if isinstance(target, tuple):
        kind, val = target
        if kind == "char":
            if len(mp_enter_code) < 5:
                mp_enter_code += val
                M.mp_net.net.set_code(mp_enter_code)
            return None
        if kind == "util":
            mp_enter_code = mp_enter_code[:-1] if val == "DELETE" else ""
            M.mp_net.net.set_code(mp_enter_code)
            return None
        return val if str(val).startswith("action:") else "action:" + str(val)
    return target if str(target).startswith("action:") else "action:" + str(target)


def draw_spectating(dt, net):
    W, H = M.WIDTH, M.HEIGHT
    M.draw_arena()
    dim = pygame.Surface((W, H), pygame.SRCALPHA)
    dim.fill((10, 6, 16, 105))
    M.screen.blit(dim, (0, 0))

    banner = pygame.Rect(W // 2 - 260, 132, 520, 132)
    M.draw_rounded_panel(M.screen, banner, (18, 12, 22, 232), M.CRIMSON, radius=14, border_w=2)
    t1 = M.menu_title_font.render("YOU HAVE FALLEN", True, M.CRIMSON)
    M.screen.blit(t1, t1.get_rect(center=(W // 2, 168)))
    t2 = M.subtitle_font.render("SPECTATING - YOUR PARTNER FIGHTS ON!", True, M.GOLD_BRIGHT)
    M.screen.blit(t2, t2.get_rect(center=(W // 2, 208)))
    t3 = M.hint_font.render("Watch mode ends when both heroes fall.", True, M.WHITE)
    M.screen.blit(t3, t3.get_rect(center=(W // 2, 240)))

    rects = M.get_button_rects(2, 452, width=200, height=36, gap=10)
    for i, (rect, label) in enumerate(zip(rects, spectate_items)):
        h = 1.0 if i == spectate_selected else 0.0
        spectate_hover[i] += (h - spectate_hover[i]) * min(1.0, dt * 14.0)
        M.draw_menu_button(M.screen, rect, label, selected=(i == spectate_selected), hover_anim=spectate_hover[i])
    return rects


def draw_coop_game_over(dt, team_score, team_high, my_score, partner_score, new_record):
    W, H = M.WIDTH, M.HEIGHT
    M.screen.blit(M.background, (0, 0))
    dim = pygame.Surface((W, H), pygame.SRCALPHA)
    dim.fill((12, 8, 16, 205))
    M.screen.blit(dim, (0, 0))
    M.embers.update(dt)
    M.embers.draw(M.screen)

    panel = pygame.Rect(W // 2 - 230, 40, 460, 520)
    M.draw_rounded_panel(M.screen, panel, (16, 16, 26, 244), M.GOLD, radius=16, border_w=2)

    title = M.menu_title_font.render("TEAM FALLEN", True, M.CRIMSON)
    M.screen.blit(title, title.get_rect(center=(W // 2, 88)))

    s_txt = M.gameover_score_font.render(f"TEAM SCORE: {team_score}", True, M.WHITE)
    h_txt = M.gameover_high_font.render(f"HIGH SCORE: {team_high}", True, M.GOLD)
    M.screen.blit(s_txt, s_txt.get_rect(center=(W // 2, 152)))
    M.screen.blit(h_txt, h_txt.get_rect(center=(W // 2, 198)))

    p_txt = M.hud_small_font.render(f"PLAYER 1: {my_score}    |    PLAYER 2: {partner_score}", True, M.SKY_BLUE)
    M.screen.blit(p_txt, p_txt.get_rect(center=(W // 2, 240)))

    if new_record:
        nr = M.subtitle_font.render("NEW HIGH SCORE!", True, M.GOLD_BRIGHT)
        M.screen.blit(nr, nr.get_rect(center=(W // 2, 272)))

    rects = M.get_button_rects(len(coop_gameover_items), 302, width=280, height=46, gap=12)
    for i, (rect, label) in enumerate(zip(rects, coop_gameover_items)):
        target = 1.0 if i == M.gameover_selected else 0.0
        M.gameover_hover[i] += (target - M.gameover_hover[i]) * min(1.0, dt * 14.0)
        M.draw_menu_button(
            M.screen, rect, label,
            selected=(i == M.gameover_selected), hover_anim=M.gameover_hover[i],
            accent=M.EMERALD if label == "REMATCH" else M.GOLD,
        )

    global mp_notice_timer
    if mp_notice_timer > 0:
        mp_notice_timer = max(0.0, mp_notice_timer - dt)
        if mp_notice:
            n_txt = M.hud_small_font.render(mp_notice, True, M.WHITE)
            n_rect = n_txt.get_rect(center=(W // 2, 18)).inflate(28, 12)
            M.draw_rounded_panel(M.screen, n_rect, (28, 14, 22, 240), M.CRIMSON, radius=8, border_w=1)
            M.screen.blit(n_txt, n_txt.get_rect(center=(W // 2, 18)))

    hint = M.hint_font.render("UP / DOWN: Navigate   |   ENTER: Select", True, M.MUTED_TEXT)
    M.screen.blit(hint, hint.get_rect(center=(W // 2, H - 22)))
    return rects


def draw_mp_disconnect_overlay(remaining, reason):
    W = M.WIDTH
    banner = pygame.Rect(W // 2 - 265, 112, 530, 86)
    M.draw_rounded_panel(M.screen, banner, (20, 10, 18, 242), M.CRIMSON, radius=14, border_w=2)
    title_txt = M.subtitle_font.render(reason.upper()[:40], True, M.GOLD_BRIGHT)
    M.screen.blit(title_txt, title_txt.get_rect(center=(W // 2, 134)))
    secs = max(1, int(math.ceil(remaining)))
    cd_txt = M.health_font.render(f"GAME ENDS IN {secs}", True, M.CRIMSON)
    M.screen.blit(cd_txt, cd_txt.get_rect(center=(W // 2, 173)))


# ---------------------------------------------------------------------------
# Remote entity draw proxies (guest side)
# ---------------------------------------------------------------------------
class RemoteSkeleton:
    def __init__(self, data):
        self.apply(data)

    def apply(self, d):
        self.x = d["x"]
        self.y = d["y"]
        self.direction = d["dir"]
        self.anim = d["anim"]
        self.frame_index = d["fi"]

    def draw(self, surf, ox=0, oy=0):
        anims = {
            "idle": M.idle_skeleton,
            "walk": M.walk_skeleton,
            "attack": M.attack_skeleton,
            "die": M.die_skeleton,
        }
        frames = anims.get(self.anim, M.idle_skeleton)
        idx = max(0, min(len(frames) - 1, self.frame_index))
        img = frames[idx]
        if self.direction == -1:
            img = pygame.transform.flip(img, True, False)
        surf.blit(img, (int(self.x + ox), int(self.y + oy)))


class RemoteBoss:
    def __init__(self, data):
        self.foot_x = data["x"]
        self.foot_y = data["y"]
        self.direction = data["dir"]
        self.anim = data["anim"]
        self.frame_index = data["fi"]
        self.flash = data.get("flash", 0.0)

    def apply(self, d):
        self.foot_x = d["x"]
        self.foot_y = d["y"]
        self.direction = d["dir"]
        self.anim = d["anim"]
        self.frame_index = d["fi"]
        self.flash = d.get("flash", 0.0)

    def draw(self, surf, ox=0, oy=0):
        anims = {
            "idle": M.dragon_idle_frames,
            "walk": M.dragon_walk_frames,
            "attack": M.dragon_attack_frames,
            "hurt": M.dragon_hurt_frames,
            "death": M.dragon_death_frames,
        }
        frames = anims.get(self.anim, M.dragon_idle_frames)
        idx = max(0, min(len(frames) - 1, self.frame_index))
        img = frames[idx]
        if self.direction == -1:
            img = pygame.transform.flip(img, True, False)
        if self.flash > 0 and int(self.flash * 24) % 2 == 0:
            tinted = img.copy()
            tinted.fill((255, 110, 110, 255), special_flags=pygame.BLEND_RGBA_MULT)
            img = tinted
        rect = img.get_rect(midbottom=(int(self.foot_x + ox), int(self.foot_y + oy)))
        surf.blit(img, rect.topleft)


def make_remote_pickup(x, y, kind):
    p = M.Pickup(x, kind)
    p.y = float(y)
    p.rect.center = (int(x), int(y))
    return p


def anim_tag(fighter):
    if fighter.animation_list is M.attack_frames:
        return "attack"
    if fighter.animation_list is M.walk_frames:
        return "walk"
    if fighter.animation_list is M.dash_frames:
        return "dash"
    return "idle"


def pack_fighter(f):
    return {
        "x": round(f.x, 1), "y": round(f.y, 1), "dir": f.direction,
        "h": int(f.health), "dh": round(f.display_health, 1),
        "atk": 1 if f.attacking else 0, "at": round(f.attack_timer, 2),
        "dash": 1 if f.dashing else 0, "flash": round(f.hurt_flash_timer, 2),
        "anim": f.anim_tag, "fi": f.frame_index,
        "dead": 1 if f.dead else 0, "fade": int(f.fade_alpha),
        "cd": round(f.dash_cooldown_timer, 2), "sc": int(f.score),
    }


def unpack_fighter(f, d):
    f.x = d["x"]
    f.y = d["y"]
    f.direction = d["dir"]
    f.health = d["h"]
    f.display_health = d["dh"]
    f.attacking = bool(d["atk"])
    f.attack_timer = d["at"]
    f.attack_active = bool(d["atk"]) and 0.12 <= d["at"] <= f.attack_duration
    f.dashing = bool(d["dash"])
    f.hurt_flash_timer = d["flash"]
    f.dash_cooldown_timer = d["cd"]
    f.score = d["sc"]
    f.dead = bool(d["dead"])
    f.fade_alpha = float(d["fade"])
    tag = d["anim"]
    frames = f.hero_frames.get(tag, f.hero_frames["idle"])
    if f.animation_list is not frames:
        f.animation_list = frames
        f.frame_index = 0
    f.frame_index = max(0, min(len(f.animation_list) - 1, d["fi"]))
    f.update_hitbox()


def pack_skeleton(e):
    tag = "idle"
    if e.animation_list is M.die_skeleton:
        tag = "die"
    elif e.animation_list is M.attack_skeleton:
        tag = "attack"
    elif e.animation_list is M.walk_skeleton:
        tag = "walk"
    return {
        "x": round(e.x, 1), "y": round(e.y, 1), "dir": e.direction,
        "anim": tag, "fi": e.frame_index,
    }


def pack_boss(b):
    tag = "idle"
    if b.animation_list is M.dragon_death_frames:
        tag = "death"
    elif b.animation_list is M.dragon_attack_frames:
        tag = "attack"
    elif b.animation_list is M.dragon_walk_frames:
        tag = "walk"
    elif b.animation_list is M.dragon_hurt_frames:
        tag = "hurt"
    return {
        "x": round(b.foot_x, 1), "y": round(b.foot_y, 1), "dir": b.direction,
        "anim": tag, "fi": b.frame_index, "flash": round(b.hurt_flash_timer, 2),
        "hp": int(b.hp), "max": int(b.max_hp), "dh": round(b.display_hp, 1),
        "tier": b.tier, "alive": 1 if b.alive else 0,
    }


def spawn_fx(fx_list, particles, popups):
    """Turn compact host FX events into local particles / floating text."""
    for ev in fx_list:
        kind = ev[0]
        if kind == "txt":
            _, x, y, color, text = ev
            popups.append(M.FloatingText(x, y, text, tuple(color)))
        elif kind == "burst":
            _, x, y, color, count = ev
            for _ in range(count):
                particles.append(M.Particle(
                    x + random.uniform(-18, 18), y + random.uniform(-18, 18),
                    random.uniform(-140, 140), random.uniform(-160, -20),
                    random.uniform(2.5, 4.6), tuple(color),
                    random.uniform(0.25, 0.55), gravity=360.0,
                ))
