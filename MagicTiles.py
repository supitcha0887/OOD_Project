import pygame
import random
import math
import time
import json
import os
from collections import deque



# -------------- Utility -----------------
WIDTH, HEIGHT = 900, 600
BOARD_W = 600
UI_W = WIDTH - BOARD_W
ROWS, COLS = 6, 4
ROW_H = HEIGHT // ROWS  # 100
COL_W = BOARD_W // COLS  # 150
FPS = 60

# Colors
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
GREY = (40, 40, 60)

# Safe font loader
pygame.init()
pygame.font.init()
FONT_SM = pygame.font.SysFont("Inter, Segoe UI, Arial", 16)
FONT_MD = pygame.font.SysFont("Inter, Segoe UI, Arial", 22)
FONT_LG = pygame.font.SysFont("Inter, Segoe UI, Arial", 32)
FONT_XL = pygame.font.SysFont("Inter, Segoe UI, Arial", 56)

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Magic Tiles — Pygame Edition")
clock = pygame.time.Clock()

# Shared glow overlay surface
GLOW_SURF = pygame.Surface((BOARD_W, HEIGHT), pygame.SRCALPHA)


def draw_text(surface, text, font, color, pos, center=False):
    s = font.render(text, True, color)
    rect = s.get_rect()
    if center:
        rect.center = pos
    else:
        rect.topleft = pos
    surface.blit(s, rect)
    return rect


def draw_rounded_rect(surface, rect, color, radius=12, width=0):
    pygame.draw.rect(surface, color, rect, width=width, border_radius=radius)


# ---------------- Game Board (Array/List) -----------------
class GameBoard:
    def __init__(self, cols=COLS, rows=ROWS):
        self.cols = cols
        self.rows = rows
        self.col_width = COL_W
        self.row_height = ROW_H
        self.board = [[0 for _ in range(cols)] for _ in range(rows)]
        self.col_positions = [i * self.col_width for i in range(cols)]
        self.hit_effects = []  # particles

        # soft gradients per column (top->bottom pair)
        self.col_colors = [
            ((56, 66, 115), (34, 38, 60)),
            ((115, 56, 90), (60, 34, 52)),
            ((56, 115, 86), (34, 60, 50)),
            ((115, 108, 56), (60, 55, 34)),
        ]

    def add_hit_effect(self, col, row):
        cx = col * self.col_width + self.col_width // 2
        cy = row * self.row_height + self.row_height // 2
        for _ in range(10):
            self.hit_effects.append({
                'x': cx,
                'y': cy,
                'vx': random.uniform(-3, 3),
                'vy': random.uniform(-6, -2),
                'life': 24,
                'max_life': 24,
                'color': (random.randint(140, 255), random.randint(140, 255), random.randint(180, 255))
            })

    def update_effects(self):
        alive = []
        for p in self.hit_effects:
            p['x'] += p['vx']
            p['y'] += p['vy']
            p['vy'] += 0.4
            p['life'] -= 1
            if p['life'] > 0:
                alive.append(p)
        self.hit_effects = alive

    def draw_background(self, surface, theme_bg):
        # vertical gradient background for board
        bg_top = tuple(min(255, c + 10) for c in theme_bg)
        bg_bot = tuple(min(255, c + 30) for c in theme_bg)
        for y in range(HEIGHT):
            t = y / HEIGHT
            r = int(bg_top[0] * (1 - t) + bg_bot[0] * t)
            g = int(bg_top[1] * (1 - t) + bg_bot[1] * t)
            b = int(bg_top[2] * (1 - t) + bg_bot[2] * t)
            pygame.draw.line(surface, (r, g, b), (0, y), (BOARD_W, y))

        # column gradients
        for i in range(self.cols):
            x = i * self.col_width
            top, bot = self.col_colors[i]
            for y in range(HEIGHT):
                t = y / HEIGHT
                r = int(top[0] * (1 - t) + bot[0] * t)
                g = int(top[1] * (1 - t) + bot[1] * t)
                b = int(top[2] * (1 - t) + bot[2] * t)
                pygame.draw.line(surface, (r, g, b), (x, y), (x + self.col_width, y))

        # thin grid + hit zone
        for i in range(self.cols + 1):
            x = i * self.col_width
            pygame.draw.line(surface, (90, 90, 120), (x, 0), (x, HEIGHT), 1)
        for r in range(self.rows + 1):
            y = r * self.row_height
            color = (255, 255, 160) if r == 5 else (100, 100, 120)
            pygame.draw.line(surface, color, (0, y), (BOARD_W, y), 2 if r == 5 else 1)

    def draw_effects(self, surface):
        for p in self.hit_effects:
            alpha = max(0.0, p['life'] / p['max_life'])
            col = (int(p['color'][0] * alpha), int(p['color'][1] * alpha), int(p['color'][2] * alpha))
            pygame.draw.circle(surface, col, (int(p['x']), int(p['y'])), max(2, int(4 * alpha)))

    def get_col_from_x(self, x):
        if 0 <= x < BOARD_W:
            return x // self.col_width
        return -1


# ---------------- Queue (Tiles) -----------------
class TileQueue:
    def __init__(self):
        self.active = deque()
        self.completed = deque(maxlen=24)
        self.next_id = 0

    def add_tile(self, col, row, speed=2.0):
        self.active.append({
            'id': self.next_id,
            'col': col,
            'row': row,
            'y_off': 0.0,
            'speed': speed,
            'active': True,
            'hit': False,
            'glow': 0.0,
            'pulse': random.uniform(0, 6.283),
        })
        self.next_id += 1

    def update(self):
        removed_miss = False
        for t in list(self.active):
            if not t['active']:
                continue
            t['y_off'] += t['speed']
            t['pulse'] += 0.12
            tile_y = t['row'] * ROW_H + t['y_off']
            hit_zone_y = 5 * ROW_H
            dist = abs(tile_y - hit_zone_y)
            t['glow'] = max(0.0, 60 - dist * 0.6)
            if t['y_off'] >= ROW_H:
                t['row'] += 1
                t['y_off'] = 0
            if t['row'] >= ROWS:
                self.active.remove(t)
                if not t['hit']:
                    removed_miss = True
        return 'miss' if removed_miss else 'ok'

    def hit_tile(self, col, row):
        for t in self.active:
            if t['col'] == col and t['row'] == row and t['active'] and not t['hit']:
                t['hit'] = True
                t['active'] = False
                self.completed.append(t)
                return t['id']
        return None


# ---------------- Linked List (Combos) -----------------
class ComboNode:
    def __init__(self, combo_count, bonus, ts, username):
        self.combo_count = combo_count
        self.score_bonus = bonus
        self.timestamp = ts
        self.username = username
        self.next = None


class ComboSystem:
    def __init__(self, username="Player"):
        self.head = None
        self.current_combo = 0
        self.max_combo = 0
        self.total_score = 0
        self.username = username
        self.achievements = []

    def add_hit(self):
        self.current_combo += 1
        self.max_combo = max(self.max_combo, self.current_combo)
        if self.current_combo <= 10:
            bonus = self.current_combo * 10
        elif self.current_combo <= 50:
            bonus = self.current_combo * 15
        else:
            bonus = self.current_combo * 20
        base = 100
        self.total_score += base + bonus
        node = ComboNode(self.current_combo, bonus, time.time(), self.username)
        node.next = self.head
        self.head = node
        self.check_achievements()

    def check_achievements(self):
        if self.current_combo == 10 and "First 10 Combo!" not in self.achievements:
            self.achievements.append("First 10 Combo!")
        elif self.current_combo == 50 and "Amazing 50 Combo!" not in self.achievements:
            self.achievements.append("Amazing 50 Combo!")
        elif self.current_combo == 100 and "LEGENDARY 100 COMBO!" not in self.achievements:
            self.achievements.append("LEGENDARY 100 COMBO!")
        if self.total_score >= 10000 and "Score Master!" not in self.achievements:
            self.achievements.append("Score Master!")

    def reset_combo(self):
        self.current_combo = 0

    def recent(self, k=5):
        out, cur = [], self.head
        while cur and len(out) < k:
            out.append(cur.combo_count)
            cur = cur.next
        return out


# ---------------- Binary Tree (Difficulty + Themes) -----------------
class DifficultyNode:
    def __init__(self, level, speed, spawn_ms, name, theme):
        self.level = level
        self.speed = speed
        self.spawn = spawn_ms
        self.name = name
        self.theme = theme
        self.left = None
        self.right = None


class DifficultyTree:
    def __init__(self):
        self.root = None
        self.current_level = 1
        self.build()

    def build(self):
        self.root = DifficultyNode(5, 3.0, 1000, "Normal", {'bg': (36, 38, 60), 'tile': (0, 0, 0), 'accent': (120, 160, 255)})
        self.root.left = DifficultyNode(3, 2.0, 1500, "Easy", {'bg': (34, 54, 38), 'tile': (20, 20, 20), 'accent': (100, 255, 140)})
        self.root.left.left = DifficultyNode(1, 1.4, 2000, "Beginner", {'bg': (54, 54, 38), 'tile': (40, 40, 0), 'accent': (255, 255, 120)})
        self.root.left.right = DifficultyNode(4, 2.5, 1200, "Easy+", {'bg': (34, 46, 52), 'tile': (10, 30, 30), 'accent': (120, 220, 220)})
        self.root.right = DifficultyNode(7, 4.0, 800, "Hard", {'bg': (54, 38, 38), 'tile': (0, 0, 0), 'accent': (255, 120, 120)})
        self.root.right.left = DifficultyNode(6, 3.4, 900, "Normal+", {'bg': (46, 38, 58), 'tile': (0, 0, 0), 'accent': (200, 120, 255)})
        self.root.right.right = DifficultyNode(9, 5.0, 600, "Expert", {'bg': (20, 20, 20), 'tile': (0, 0, 0), 'accent': (255, 60, 60)})
        self.root.right.right.right = DifficultyNode(10, 6.0, 400, "Master", {'bg': (10, 10, 30), 'tile': (0, 0, 0), 'accent': (255, 215, 0)})

    def _search(self, node, level):
        if not node or node.level == level:
            return node
        return self._search(node.left, level) if level < node.level else self._search(node.right, level)

    def get_current(self):
        return self._search(self.root, self.current_level)

    def maybe_increase(self, score):
        old = self.current_level
        if score > 500 and self.current_level < 3:
            self.current_level = 3
        elif score > 1500 and self.current_level < 5:
            self.current_level = 5
        elif score > 3000 and self.current_level < 7:
            self.current_level = 7
        elif score > 6000 and self.current_level < 9:
            self.current_level = 9
        elif score > 12000 and self.current_level < 10:
            self.current_level = 10
        return self.current_level != old


# ---------------- Leaderboard (BST) -----------------
class LeaderboardNode:
    def __init__(self, username, score, max_combo, accuracy, play_time):
        self.username = username
        self.score = score
        self.max_combo = max_combo
        self.accuracy = accuracy
        self.play_time = play_time
        self.ts = time.time()
        self.left = None
        self.right = None


class LeaderboardBST:
    def __init__(self):
        self.root = None
        self._load()
        if not self.root:
            for (u, s, c, a, t) in [
                ("ProGamer", 25000, 180, 96.5, 300),
                ("TilesMaster", 18000, 150, 94.2, 250),
                ("SpeedDemon", 15000, 120, 91.8, 200),
                ("Perfectionist", 22000, 200, 98.9, 350),
                ("Newbie", 3000, 30, 75.0, 60),
            ]:
                self.insert(u, s, c, a, t)

    def _insert(self, node, u, s, c, a, t):
        if not node:
            return LeaderboardNode(u, s, c, a, t)
        if s <= node.score:
            node.left = self._insert(node.left, u, s, c, a, t)
        else:
            node.right = self._insert(node.right, u, s, c, a, t)
        return node

    def insert(self, u, s, c, a, t):
        self.root = self._insert(self.root, u, s, c, a, t)
        self._save()

    def _inorder_desc(self, node, out):
        if node:
            self._inorder_desc(node.right, out)
            out.append({
                'username': node.username,
                'score': node.score,
                'combo': node.max_combo,
                'accuracy': node.accuracy,
                'play_time': node.play_time,
                'timestamp': node.ts
            })
            self._inorder_desc(node.left, out)

    def top(self, k=10):
        arr = []
        self._inorder_desc(self.root, arr)
        return arr[:k]

    def find_rank(self, username, score):
        arr = []
        self._inorder_desc(self.root, arr)
        for i, r in enumerate(arr):
            if r['username'] == username and r['score'] == score:
                return i + 1
        return -1

    def _save(self):
        try:
            data = self.top(50)
            with open('magic_tiles_leaderboard.json', 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _load(self):
        try:
            if os.path.exists('magic_tiles_leaderboard.json'):
                with open('magic_tiles_leaderboard.json', 'r', encoding='utf-8') as f:
                    for r in json.load(f):
                        self.root = self._insert(self.root, r['username'], r['score'], r['combo'], r['accuracy'], r['play_time'])
        except Exception:
            pass


# ---------------- Username Manager -----------------
class UsernameManager:
    def __init__(self):
        self.current = ""
        self.history = []
        self._load()

    def add(self, username):
        if username and username not in self.history:
            self.history.append(username)
            self._save()

    def _save(self):
        try:
            with open('username_history.json', 'w', encoding='utf-8') as f:
                json.dump(self.history[-10:], f, ensure_ascii=False)
        except Exception:
            pass

    def _load(self):
        try:
            if os.path.exists('username_history.json'):
                with open('username_history.json', 'r', encoding='utf-8') as f:
                    self.history = json.load(f)
        except Exception:
            pass


# ---------------- Main Game -----------------
class MagicTilesGame:
    def __init__(self):
        self.user = UsernameManager()
        self.state = 'username'  # username, song_select, playing, game_over, leaderboard
        self.username_input = ""
        self.input_blink = True
        self.last_blink = time.time()

        self.selected_song = None
        self.song_list = [
            {"name": "Moonlight", "file": "m1.mp3"},
            {"name": "Fury", "file": "m2.mp3"},
            {"name": "Dream", "file": "m3.mp3"},
            {"name": "Popcorn", "file": "m4.mp3"},
            {"name": "Jazz", "file": "m5.mp3"},
        ]

        # Components
        self.board = GameBoard()
        self.tiles = TileQueue()
        self.combo = ComboSystem("Player")
        self.diff = DifficultyTree()
        self.leader = LeaderboardBST()

        # Runtime
        self.running = True
        self.last_spawn = time.time()
        self.total_tiles = 0
        self.hit_tiles = 0
        self.start_time = time.time()
        self.play_time = 0
        self.shake = 0.0
        self.level_flash = 0

        # Audio
        try:
            pygame.mixer.init()
        except Exception:
            pass

    # ---------- Spawning & Updates ----------
    def spawn_tile(self):
        if self.state != 'playing':
            return
        cur = self.diff.get_current()
        if cur and (time.time() - self.last_spawn) * 1000.0 > cur.spawn:
            col = random.randint(0, COLS - 1)
            self.tiles.add_tile(col, 0, cur.speed)
            self.total_tiles += 1
            self.last_spawn = time.time()

    def handle_click(self, x, y):
        if self.state != 'playing':
            return
        col = self.board.get_col_from_x(x)
        if col == -1:
            return
        row = min(ROWS - 1, max(0, y // ROW_H))
        tid = self.tiles.hit_tile(col, row)
        if tid is not None:
            self.combo.add_hit()
            self.hit_tiles += 1
            self.board.add_hit_effect(col, row)
            self.shake = 3.0
        else:
            self.combo.reset_combo()
            self.shake = 7.0

    def update(self):
        if self.state != 'playing':
            return
        self.spawn_tile()
        if self.tiles.update() == 'miss':
            self.end_game()
        self.board.update_effects()
        if self.shake > 0:
            self.shake -= 0.6
        if self.level_flash > 0:
            self.level_flash -= 1
        if self.diff.maybe_increase(self.combo.total_score):
            self.level_flash = FPS  # ~1 second
        self.play_time = time.time() - self.start_time

    def end_game(self):
        self.state = 'game_over'
        acc = (self.hit_tiles / self.total_tiles) * 100 if self.total_tiles else 0
        self.leader.insert(self.combo.username, self.combo.total_score, self.combo.max_combo, acc, int(self.play_time))
        try:
            pygame.mixer.music.stop()
        except Exception:
            pass

    # ---------- Screens ----------
    def draw_username(self, surf):
        # gradient bg
        for y in range(HEIGHT):
            t = y / HEIGHT
            col = (int(20 + 40 * t), int(30 + 50 * t), int(60 + 80 * t))
            pygame.draw.line(surf, col, (0, y), (WIDTH, y))
        title = "MAGIC TILES"
        draw_text(surf, title, FONT_XL, WHITE, (BOARD_W // 2, 120), center=True)
        draw_text(surf, "Test All 5 Data Structures", FONT_MD, (200, 220, 255), (BOARD_W // 2, 170), center=True)

        # input box
        box = pygame.Rect(BOARD_W // 2 - 160, 250, 320, 56)
        draw_rounded_rect(surf, box, (40, 40, 60), radius=12)
        draw_text(surf, "Enter Username:", FONT_MD, WHITE, (box.x, box.y - 28))
        txt = self.username_input + ("|" if self.input_blink else "")
        draw_text(surf, txt, FONT_MD, WHITE, (box.x + 12, box.y + 14))

        draw_text(surf, "Press ENTER to continue", FONT_SM, (200, 255, 200), (BOARD_W // 2, 330), center=True)

        if self.user.history:
            draw_text(surf, "Recent players:", FONT_SM, (160, 160, 180), (40, 450))
            for i, u in enumerate(self.user.history[-5:]):
                draw_text(surf, f"• {u}", FONT_SM, (130, 130, 150), (40, 472 + i * 18))

        # sidebar feature list
        draw_text(surf, "Featured Data Structures:", FONT_SM, (255, 220, 140), (BOARD_W - 260, 400))
        for i, t in enumerate([
            "✓ Array/List - Game Board",
            "✓ Queue - Tile Management",
            "✓ Linked List - Combo System",
            "✓ Binary Tree - Difficulty",
            "✓ BST - Leaderboard",
        ]):
            draw_text(surf, t, FONT_SM, (200, 200, 255), (BOARD_W - 260, 422 + i * 20))

    def draw_song_select(self, surf):
        surf.fill((30, 30, 50))
        draw_text(surf, "Select Your Song", FONT_LG, WHITE, (BOARD_W // 2, 80), center=True)
        for i, song in enumerate(self.song_list):
            y = 150 + i * 70
            r = pygame.Rect(BOARD_W // 2 - 200, y, 400, 54)
            draw_rounded_rect(surf, r, (60, 60, 100), radius=14)
            draw_text(surf, f"{i + 1}. {song['name']}", FONT_MD, WHITE, (r.x + 16, r.y + 12))
        draw_text(surf, "Press 1-5 to select a song", FONT_SM, (200, 255, 200), (BOARD_W // 2, 520), center=True)

    def draw_board(self, surf):
        cur = self.diff.get_current()
        theme = cur.theme if cur else {'bg': GREY, 'accent': (120, 160, 255)}
        self.board.draw_background(surf, theme['bg'])

    def draw_tiles(self, surf):
        for t in self.tiles.active:
            if not t['active']:
                continue
            x = t['col'] * COL_W
            y = int(t['row'] * ROW_H + t['y_off'])
            # glow
            if t['glow'] > 0:
                g = int(t['glow'])
                glow_rect = pygame.Rect(x + 2 - g, y + 2 - g, COL_W - 4 + 2 * g, ROW_H - 4 + 2 * g)
                pygame.draw.rect(GLOW_SURF, (80, 140, 255, 40), glow_rect, border_radius=16)
            # shadow
            draw_rounded_rect(surf, pygame.Rect(x + 7, y + 7, COL_W - 6, ROW_H - 6), (20, 20, 20), radius=16)
            # main tile
            draw_rounded_rect(surf, pygame.Rect(x + 4, y + 4, COL_W - 8, ROW_H - 8), BLACK, radius=16)
            # pulse outline
            pulse = (1 + (math.sin(t['pulse'])) * 0.5) * 2
            pygame.draw.rect(surf, (60, 110, 220), pygame.Rect(x + 6, y + 6, COL_W - 12, ROW_H - 12), width=1, border_radius=14)

        # blit glow overlay then clear
        surf.blit(GLOW_SURF, (0, 0))
        GLOW_SURF.fill((0, 0, 0, 0))

    def draw_effects(self, surf):
        self.board.draw_effects(surf)
        if self.level_flash > 0:
            alpha = int(60 + 140 * (self.level_flash / FPS))
            overlay = pygame.Surface((BOARD_W, HEIGHT), pygame.SRCALPHA)
            overlay.fill((255, 255, 0, alpha // 3))
            surf.blit(overlay, (0, 0))
            draw_text(surf, "LEVEL UP!", FONT_LG, (255, 255, 0), (BOARD_W // 2, HEIGHT // 2), center=True)

    def draw_ui(self, surf):
        # sidebar bg
        ui_rect = pygame.Rect(BOARD_W, 0, UI_W, HEIGHT)
        draw_rounded_rect(surf, ui_rect, (28, 28, 42), radius=0)
        # border glow
        for i in range(4):
            pygame.draw.line(surf, (100, 150, 255, 120), (BOARD_W + i, 0), (BOARD_W + i, HEIGHT), 1)

        draw_text(surf, f"Player: {self.combo.username}", FONT_MD, WHITE, (BOARD_W + 14, 18))

        # score
        draw_text(surf, f"Score: {self.combo.total_score:,}", FONT_MD, WHITE, (BOARD_W + 14, 54))
        # combo
        combo_color = (255, 215, 0) if self.combo.current_combo > 0 else (180, 180, 180)
        if self.combo.current_combo >= 50:
            combo_color = (255, 0, 255)
        elif self.combo.current_combo >= 20:
            combo_color = (255, 120, 0)
        draw_text(surf, f"Combo: {self.combo.current_combo}", FONT_MD, combo_color, (BOARD_W + 14, 86))
        draw_text(surf, f"Best: {self.combo.max_combo}", FONT_SM, combo_color, (BOARD_W + 14, 112))

        # combo bar
        if self.combo.current_combo > 0:
            bw = min(UI_W - 34, self.combo.current_combo * 3)
            pygame.draw.rect(surf, combo_color, (BOARD_W + 14, 130, bw, 6), border_radius=3)
            pygame.draw.rect(surf, (90, 90, 110), (BOARD_W + 14, 130, UI_W - 34, 6), 1, border_radius=3)

        # difficulty
        cur = self.diff.get_current()
        if cur:
            draw_text(surf, f"Level: {cur.name}", FONT_MD, cur.theme['accent'], (BOARD_W + 14, 160))
            draw_text(surf, f"Speed: {cur.speed:.1f}", FONT_SM, cur.theme['accent'], (BOARD_W + 14, 184))

        # accuracy
        if self.total_tiles > 0:
            acc = (self.hit_tiles / self.total_tiles) * 100
            acc_color = (0, 255, 0) if acc >= 90 else (255, 255, 0) if acc >= 75 else (255, 120, 120)
            draw_text(surf, f"Accuracy: {acc:.1f}%", FONT_MD, acc_color, (BOARD_W + 14, 212))
            w = int((UI_W - 34) * acc / 100)
            pygame.draw.rect(surf, acc_color, (BOARD_W + 14, 232, w, 6), border_radius=3)
            pygame.draw.rect(surf, (90, 90, 110), (BOARD_W + 14, 232, UI_W - 34, 6), 1, border_radius=3)

        # time
        m = int(self.play_time // 60)
        s = int(self.play_time % 60)
        draw_text(surf, f"Time: {m:02d}:{s:02d}", FONT_MD, (200, 200, 220), (BOARD_W + 14, 260))

        # song name
        if self.selected_song:
            draw_text(surf, f"Song: {self.selected_song}", FONT_SM, (150, 200, 255), (BOARD_W + 14, 288))

        # achievements
        if self.combo.achievements:
            draw_text(surf, "Achievements:", FONT_SM, (255, 255, 120), (BOARD_W + 14, 318))
            for i, a in enumerate(self.combo.achievements[-3:]):
                draw_text(surf, f"★ {a}", FONT_SM, (255, 255, 120), (BOARD_W + 14, 338 + i * 18))

        # leaderboard (top 5)
        draw_text(surf, "Top Players:", FONT_MD, (120, 255, 140), (BOARD_W + 14, 382))
        for i, r in enumerate(self.leader.top(5)):
            y = 410 + i * 36
            rank_color = (255, 215, 0) if i == 0 else (192, 192, 192) if i == 1 else (205, 127, 50) if i == 2 else (180, 180, 180)
            draw_text(surf, f"{i + 1}.", FONT_SM, rank_color, (BOARD_W + 14, y))
            name = r['username'][:10] + ("..." if len(r['username']) > 10 else "")
            name_col = (0, 255, 255) if r['username'] == self.combo.username else WHITE
            draw_text(surf, name, FONT_SM, name_col, (BOARD_W + 36, y))
            draw_text(surf, f"{r['score']:,}", FONT_SM, (210, 210, 210), (BOARD_W + 14, y + 16))
            draw_text(surf, f"C:{r['combo']} A:{r['accuracy']:.0f}%", FONT_SM, (150, 150, 160), (BOARD_W + 160, y + 16))

        # controls
        draw_text(surf, "Controls:", FONT_SM, (200, 200, 255), (BOARD_W + 14, 552))
        draw_text(surf, "Click tiles or press 1,2,3,4", FONT_SM, (150, 150, 200), (BOARD_W + 14, 570))
        draw_text(surf, "P=Pause  ESC=Quit", FONT_SM, (150, 150, 200), (BOARD_W + 220, 570))

    def draw_game_over(self, surf):
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        surf.blit(overlay, (0, 0))
        draw_text(surf, "GAME OVER", FONT_XL, WHITE, (BOARD_W // 2, 140), center=True)

        # stats card
        card = pygame.Rect(BOARD_W // 2 - 220, 200, 440, 250)
        draw_rounded_rect(surf, card, (44, 44, 66), radius=16)

        draw_text(surf, f"Player: {self.combo.username}", FONT_MD, WHITE, (card.x + 20, card.y + 24))
        draw_text(surf, f"Final Score: {self.combo.total_score:,}", FONT_MD, (255, 215, 0), (card.x + 20, card.y + 64))
        draw_text(surf, f"Max Combo: {self.combo.max_combo}", FONT_SM, (255, 150, 0), (card.x + 20, card.y + 96))
        if self.total_tiles:
            acc = (self.hit_tiles / self.total_tiles) * 100
            draw_text(surf, f"Accuracy: {acc:.1f}%", FONT_SM, (120, 240, 140), (card.x + 20, card.y + 126))
        m = int(self.play_time // 60)
        s = int(self.play_time % 60)
        draw_text(surf, f"Time Played: {m:02d}:{s:02d}", FONT_SM, (180, 180, 220), (card.x + 20, card.y + 156))

        rank = self.leader.find_rank(self.combo.username, self.combo.total_score)
        if rank > 0:
            col = (255, 215, 0) if rank <= 3 else (150, 255, 150)
            draw_text(surf, f"Your Rank: #{rank}", FONT_MD, col, (card.x + 20, card.y + 188))

        draw_text(surf, "R = Restart  N = New player  L = Leaderboard  ESC = Quit", FONT_SM, (200, 255, 200), (BOARD_W // 2, 480), center=True)

    def draw_leaderboard(self, surf):
        for y in range(HEIGHT):
            t = y / HEIGHT
            col = (int(20 + 30 * t), int(30 + 40 * t), int(60 + 60 * t))
            pygame.draw.line(surf, col, (0, y), (WIDTH, y))
        draw_text(surf, "LEADERBOARD", FONT_LG, (255, 215, 0), (BOARD_W // 2, 50), center=True)
        headers = ["Rank", "Player", "Score", "Combo", "Accuracy", "Time"]
        xs = [60, 130, 300, 460, 560, 680]
        for h, x in zip(headers, xs):
            draw_text(surf, h, FONT_MD, WHITE, (x, 90))
        pygame.draw.line(surf, (100, 100, 120), (50, 110), (BOARD_W - 50, 110), 2)

        top = self.leader.top(15)
        for i, r in enumerate(top):
            y = 130 + i * 30
            rank_color = (255, 215, 0) if i == 0 else (192, 192, 192) if i == 1 else (205, 127, 50) if i == 2 else (180, 180, 180)
            draw_text(surf, str(i + 1), FONT_SM, rank_color, (60, y))
            name = r['username'][:12] + ("..." if len(r['username']) > 12 else "")
            name_col = (0, 255, 255) if r['username'] == self.combo.username else WHITE
            draw_text(surf, name, FONT_SM, name_col, (130, y))
            draw_text(surf, f"{r['score']:,}", FONT_SM, WHITE, (300, y))
            draw_text(surf, str(r['combo']), FONT_SM, (255, 150, 0), (470, y))
            acc_col = (0, 255, 0) if r['accuracy'] >= 90 else (255, 255, 0) if r['accuracy'] >= 75 else (255, 120, 120)
            draw_text(surf, f"{r['accuracy']:.1f}%", FONT_SM, acc_col, (560, y))
            m = r['play_time'] // 60
            s = r['play_time'] % 60
            draw_text(surf, f"{m:02d}:{s:02d}", FONT_SM, (200, 200, 200), (680, y))
        draw_text(surf, "B = Back,  ESC = Quit", FONT_MD, (200, 255, 200), (BOARD_W // 2, 560), center=True)

    # ---------- Flow ----------
    def init_after_username(self, username):
        self.board = GameBoard()
        self.tiles = TileQueue()
        self.combo = ComboSystem(username)
        self.diff = DifficultyTree()
        self.user.current = username
        self.user.add(username)
        self.start_time = time.time()
        self.state = 'song_select'

    def restart(self, new_player=False):
        if new_player:
            self.state = 'username'
            self.username_input = ""
        else:
            self.init_after_username(self.combo.username)
        self.total_tiles = 0
        self.hit_tiles = 0
        self.shake = 0
        self.level_flash = 0
        # resume previous song
        if self.selected_song:
            for s in self.song_list:
                if s['name'] == self.selected_song:
                    try:
                        pygame.mixer.music.load(s['file'])
                        pygame.mixer.music.play(-1)
                    except Exception:
                        pass
                    break

    # ---------- Main Loop ----------
    def run(self):
        while self.running:
            dt = clock.tick(FPS)
            # input blink
            if time.time() - self.last_blink > 0.5:
                self.input_blink = not self.input_blink
                self.last_blink = time.time()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.KEYDOWN:
                    if self.state == 'username':
                        if event.key == pygame.K_RETURN and self.username_input.strip():
                            self.init_after_username(self.username_input.strip())
                        elif event.key == pygame.K_BACKSPACE:
                            self.username_input = self.username_input[:-1]
                        else:
                            if event.unicode and 32 <= ord(event.unicode) <= 126 and len(self.username_input) < 15:
                                self.username_input += event.unicode
                    elif self.state == 'song_select':
                        if pygame.K_1 <= event.key <= pygame.K_5:
                            idx = event.key - pygame.K_1
                            if 0 <= idx < len(self.song_list):
                                sel = self.song_list[idx]
                                self.selected_song = sel['name']
                                try:
                                    pygame.mixer.music.load(sel['file'])
                                    pygame.mixer.music.play(-1)
                                except Exception:
                                    pass
                                # start game
                                self.state = 'playing'
                                self.start_time = time.time()
                    elif self.state == 'playing':
                        if event.key == pygame.K_ESCAPE:
                            self.running = False
                        elif event.key == pygame.K_p:
                            pass  # reserved for pause
                        elif event.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4):
                            col_map = {pygame.K_1: 0, pygame.K_2: 1, pygame.K_3: 2, pygame.K_4: 3}
                            col = col_map[event.key]
                            self.handle_click(col * COL_W + COL_W // 2, 5 * ROW_H + ROW_H // 2)
                    elif self.state == 'game_over':
                        if event.key == pygame.K_ESCAPE:
                            self.running = False
                        elif event.key == pygame.K_r:
                            self.restart(False)
                        elif event.key == pygame.K_n:
                            self.restart(True)
                        elif event.key == pygame.K_l:
                            self.state = 'leaderboard'
                    elif self.state == 'leaderboard':
                        if event.key == pygame.K_ESCAPE:
                            self.running = False
                        elif event.key == pygame.K_b:
                            self.state = 'game_over'

                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    mx, my = pygame.mouse.get_pos()
                    if self.state == 'playing' and mx < BOARD_W:
                        self.handle_click(mx, my)

            # update
            if self.state == 'playing':
                self.update()

            # draw
            screen.fill((18, 20, 30))
            shake_x = random.randint(-int(self.shake), int(self.shake)) if self.shake > 0 else 0
            shake_y = random.randint(-int(self.shake), int(self.shake)) if self.shake > 0 else 0

            board_surface = pygame.Surface((BOARD_W, HEIGHT)).convert()
            if self.state == 'username':
                self.draw_username(screen)
            elif self.state == 'song_select':
                self.draw_song_select(screen)
            elif self.state in ('playing', 'game_over'):
                self.draw_board(board_surface)
                self.draw_tiles(board_surface)
                self.draw_effects(board_surface)
                screen.blit(board_surface, (shake_x, shake_y))
                self.draw_ui(screen)
                if self.state == 'game_over':
                    self.draw_game_over(screen)
            elif self.state == 'leaderboard':
                self.draw_leaderboard(screen)

            pygame.display.flip()

        pygame.quit()


if __name__ == "__main__":
    print("Magic Tiles — Pygame Edition")
    print("- Run this file in PyCharm (or any IDE).")
    game = MagicTilesGame()
    game.run()
