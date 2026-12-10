"""
MULTI-STAGE PLATFORMER (HARDENED & VARIED EDITION)
----------------------------------------------------
Requirements:
    pip install pygame

Run:
    python main.py
"""

import math
import random
import os
import json
import base64
import io
from dataclasses import dataclass
import pygame
import tkinter as tk


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------


pygame.init()
pygame.display.set_caption("Block Escape - Blockbound")

SCREEN_W, SCREEN_H = 1120, 720
FPS = 60
TILE = 16
WORLD_COLS = 150
WORLD_ROWS = 42
GROUND_ROW = 32
PIECES = 7
CURSOR_FIRST_DELAY = 0.14
CURSOR_REPEAT = 0.025
CRUMBLE_SPEED = 11.2       # 무너지는 바닥 진행 속도 강화 (기존 8.5)

# AI(chat GPT, 클로드) 생성 시작

# ---------------------------------------------------------------------------
# 설치 블록 슬롯 설정
# ---------------------------------------------------------------------------
# 맵 번호(1~6) 안에 슬롯 번호(1~10)별로 (모양, 종류)를 적는다.
#   쓰는 법    :  슬롯번호: ("T", "bounce"),      블록을 주지 않으려면  슬롯번호: "N",
#   모양       :  I, O, Z, S, J, L, T   (N = 이 슬롯은 블록 없음)
#   종류       :  "normal"(일반)  "bounce"(튕김)  "glass"(투명)  "climb"(벽타기)  "jump"(점프)
#   제공 순서  :  슬롯 1번 → 10번 순서대로 제공되고, N 슬롯은 건너뛴다.
#   예시       :  2번 맵(마법의 숲) 1번 슬롯을  1: ("T", "bounce"),  로 적으면
#                 그 맵의 첫 번째 블록은 T미노 모양의 튕김 블록이 된다.
BUILD_SLOTS = {
    # 맵마다 실제 제공할 블록만 순서대로 적는다. 생략된 슬롯은 모두 N이다.
    1: (("I", "glass"), ("O", "normal"), ("T", "jump"), ("T", "jump"), ("Z", "glass")),
    2: (("I", "climb"), ("J", "climb"), ("L", "climb"), ("O", "climb")),
    3: (("Z", "jump"), ("S", "bounce"), ("Z", "jump"), ("S", "bounce"), ("L", "glass")),
    4: (("J", "glass"), ("S", "glass"), ("O", "glass"), ("I", "bounce")),
    5: (("S", "climb"), ("Z", "bounce"), ("Z", "bounce"), ("S", "climb")),
    6: (("O", "glass"), ("L", "glass")),
}

clock = pygame.time.Clock()

FONT = pygame.font.SysFont("malgungothic", 22)
SMALL = pygame.font.SysFont("malgungothic", 16)
BIG = pygame.font.SysFont("malgungothic", 48, bold=True)


def make_theme_fonts(family, title_size, small_size, end_size, bold_title=False):
    return (
        pygame.font.SysFont(family, title_size, bold=bold_title),
        pygame.font.SysFont(family, 17),
        pygame.font.SysFont(family, small_size),
        pygame.font.SysFont(family, end_size, bold=True),
    )


THEME_FONTS = {
    "fire": make_theme_fonts("hcrbatang", 21, 16, 50),
    "forest": make_theme_fonts("hcrbatang", 21, 16, 50),
    "ocean": make_theme_fonts("malgungothic", 22, 15, 48, True),
    "sky": make_theme_fonts("malgungothic", 22, 15, 48, True),
    "toy": make_theme_fonts("malgungothic", 22, 15, 48, True),
    "space": make_theme_fonts("malgungothic", 22, 15, 48, True),
}
TIME_DISPLAY_FONT = pygame.font.SysFont("malgungothic", 30, bold=True)

WHITE = (240, 244, 255)
MUTED = (170, 184, 207)
YELLOW = (245, 196, 75)
FIRE_IVORY = (255, 224, 184)
FIRE_MUTED = (215, 173, 158)
FIRE_GOLD = (255, 177, 75)
SPACE_CYAN = (109, 231, 255)
SPACE_ROSE = (255, 104, 181)
SPACE_MUTED = (157, 181, 218)


# ---------------------------------------------------------------------------
# Stage data
# ---------------------------------------------------------------------------

class StageBuilder:
    def __init__(self, min_flat=5):
        self.x = 0
        self.min_flat = min_flat
        self.pits, self.platforms, self.walls, self.hazards = [], [], [], []
        self.collapse, self.switches, self.gates = [], [], []
        self.pads, self.lasers = [], []

    def run(self, script):
        since = 99
        for cmd in script:
            op = cmd[0]
            if op in ("s", "w", "l", "g", "G") and since < self.min_flat:
                self.x += self.min_flat - since
                since = self.min_flat
            if op in ("f", "c"):
                since += cmd[1]
            elif op in ("s", "w", "l", "g", "G"):
                since = 0

            if op == "f":
                self.x += cmd[1]
            elif op == "s":
                self.hazards.append((self.x, GROUND_ROW - 1, cmd[1], 1))
                self.x += cmd[1]
            elif op == "w":
                h = cmd[1] if len(cmd) > 1 else 4
                self.walls.append((self.x, GROUND_ROW - h, 2, h))
                self.x += 2
            elif op in ("g", "G"):
                assert cmd[1] <= 10 if op == "g" else cmd[1] >= 13, cmd
                self.pits.append((self.x, self.x + cmd[1]))
                self.x += cmd[1]
            elif op == "c":
                self.collapse.append((self.x, self.x + cmd[1], self.x - 3))
                self.x += cmd[1]
            elif op == "h":
                _, span, y, w = cmd
                self.platforms.append((self.x + (span - w) // 2, y, w, 1))
                self.x += span
            elif op == "l":
                # (x, y, w, h, period, active_time)
                period = cmd[1]
                on_time = cmd[2]
                height = cmd[3] if len(cmd) > 3 else 10
                self.lasers.append((self.x, GROUND_ROW - height, 2, height, period, on_time))
                self.x += 2
            elif op == "p":
                self.pads.append((self.x, GROUND_ROW, cmd[1], 1))
                self.x += cmd[1]
            elif op == "sw":
                self.switches.append((self.x, GROUND_ROW - 2))
                self.x += 2
            elif op == "gate":
                self.gates.append((self.x, 8, 2, 24))
                self.x += 2
        return self

    def result(self, tail=14):
        length = self.x + tail
        return {
            "length": length,
            "pits": self.pits,
            "platforms": self.platforms,
            "walls": self.walls,
            "hazards": self.hazards,
            "collapse_sections": self.collapse,
            "switches": self.switches,
            "gates": self.gates,
            "bounce_pads": self.pads,
            "timed_hazards": self.lasers,
            "goal": length - 6,
        }


def path_stage(steps, start_y=28, walls=(), pads=(), spikes_on=()):
    """공중 발판 위주 스테이지: 고저차 변화, 좁은 발판, 복합 장애물 배치"""
    plats = [(0, start_y, 9, 2)]
    wall_list, pad_list, hazard_list = [], [], []
    x, y = 9, start_y

    for i, (gap, rise, w) in enumerate(steps):
        x += gap
        next_y = y - rise
        if next_y < 7:
            next_y = min(29, y + abs(rise))
        elif next_y > 29:
            next_y = max(7, y - abs(rise))
        y = next_y
        plats.append((x, y, w, 1))

        if (walls == "auto" and w >= 9 and i % 2 == 1 and i < len(steps) - 1) or (
            walls != "auto" and i in walls
        ):
            wall_list.append((x + w // 2 - 1, y - 4, 2, 4))
        if i in pads:
            pad_list.append((x + max(1, w - 4), y, 3, 1))
        if i in spikes_on and w >= 5:
            spike_w = min(2, w - 3)
            hazard_list.append((x + 2, y - 1, spike_w, 1))
        x += w

    length = x + 8
    return {
        "length": length,
        "pits": [(0, length)],
        "platforms": plats,
        "walls": wall_list,
        "hazards": hazard_list,
        "bounce_pads": pad_list,
        "collapse_sections": [],
        "switches": [],
        "gates": [],
        "timed_hazards": [],
        "start_y": start_y - 2,
        "goal_y": y - 4,
        "goal": plats[-1][0] + 2,
    }


STAGES = [
    {
        "name": "화염의 성채",
        "subtitle": "가속 붕괴 바닥과 연쇄 함정",
        "theme": "fire",
        "description": "좁아진 간격과 빠른 붕괴 바닥, 가속되는 낙하 블록을 돌파하세요.",
    },
    {
        "name": "마법의 숲",
        "subtitle": "급상승·급강하 수직 발판 미로",
        "theme": "forest",
        "description": "높낮이 변화가 큰 공중 발판과 가시 발판을 넘으며 전진하세요.",
    },
    {
        "name": "심해의 유적",
        "subtitle": "다중 봉인과 좁은 리듬 구간",
        "theme": "ocean",
        "description": "스위치 세 개와 수문, 촘촘한 구덩이·가시·벽 조합을 넘으세요.",
    },
    {
        "name": "하늘섬의 폐허",
        "subtitle": "단절된 섬과 스프링 점프 체인",
        "theme": "sky",
        "description": "짧은 디딤돌과 연속 스프링 점프, 블록 다리를 조합해 건너세요.",
    },
    {
        "name": "거인의 장난감 방",
        "subtitle": "고공 스프링과 낙하 블록 폭풍",
        "theme": "toy",
        "description": "스프링 도약과 넓은 구덩이, 빠르게 떨어지는 블록들을 피하며 나아가세요.",
    },
    {
        "name": "우주 정거장",
        "subtitle": "짧아진 레이저 주기와 압박 구간",
        "theme": "space",
        "description": "까다로운 레이저 타이밍과 장애물 연계를 뚫고 목표 지점에 도달하세요.",
    },
]

# 1. 화염의 성채: 간격을 줄이고 붕괴 바닥과 가시·벽·넓은 틈을 촘촘하게 배치
STAGES[0].update(
    StageBuilder(min_flat=5)
    .run([
        ("f", 9), ("s", 3), ("f", 5), ("w", 4), ("f", 5), ("g", 7), ("f", 5), ("s", 4), ("c", 14),
        ("f", 5), ("w", 5), ("s", 3), ("f", 5), ("G", 15), ("f", 5), ("c", 16), ("f", 4), ("s", 4),
        ("f", 5), ("g", 8), ("w", 4), ("f", 5), ("G", 16), ("f", 5), ("c", 18), ("f", 4), ("s", 5),
        ("f", 5), ("G", 15), ("w", 5), ("f", 4), ("g", 8), ("c", 16), ("f", 5), ("s", 4), ("f", 5),
        ("G", 17), ("f", 5), ("w", 5), ("s", 4), ("f", 5), ("c", 18), ("f", 5), ("g", 9), ("f", 5),
    ])
    .result()
)

# 2. 마법의 숲: 지그재그 고저차 + 좁은 발판(폭 4~6) + 발판 위 가시
_forest = [
    (5, 4, 6), (5, 4, 5), (6, -5, 6), (5, 5, 5), (6, 4, 10), (5, -4, 5), (6, 4, 6), (13, 0, 6),
    (5, 5, 5), (5, -4, 6), (6, 4, 10), (5, -5, 5), (5, 4, 6), (6, 5, 5), (6, -4, 10), (13, 1, 6),
    (5, 4, 5), (6, -4, 6), (5, 5, 10), (5, -5, 5), (6, 4, 5), (6, -3, 6), (6, 5, 10), (14, 0, 6),
    (5, 4, 5), (5, -4, 6), (6, 5, 5), (6, -4, 10), (5, 4, 5), (5, 3, 6),
]
STAGES[1].update(path_stage(_forest, start_y=27, walls="auto", spikes_on=(2, 6, 11, 16, 21, 26)))

# 3. 심해의 유적: 스위치/게이트 3세트 + 촘촘한 장애물
STAGES[2].update(
    StageBuilder(min_flat=5)
    .run([
        ("f", 9), ("g", 7), ("f", 5), ("s", 4), ("w", 4), ("f", 5), ("G", 15), ("f", 5), ("sw",),
        ("f", 6), ("s", 4), ("f", 5), ("g", 8), ("w", 5), ("f", 5), ("gate",), ("f", 6), ("G", 16),
        ("f", 5), ("s", 4), ("g", 7), ("f", 5), ("sw",), ("f", 6), ("w", 5), ("s", 4), ("f", 5),
        ("G", 15), ("f", 5), ("gate",), ("f", 6), ("g", 8), ("s", 4), ("f", 5), ("w", 5), ("f", 5),
        ("sw",), ("f", 6), ("G", 17), ("f", 5), ("s", 4), ("f", 5), ("gate",), ("f", 6), ("g", 8),
    ])
    .result()
)

# 4. 하늘섬의 폐허: 짧은 디딤돌, 급격한 단차(rise 8~10), 스프링 점프 연속 구간
_sky = [
    (5, 3, 6), (6, 3, 5), (5, -4, 5), (4, 0, 3), (4, 1, 5), (6, 4, 5), (5, -3, 6), (4, 0, 3),
    (4, 0, 6), (5, 3, 7), (3, 9, 6),
    (5, -4, 5), (5, -4, 5), (6, -3, 5), (4, 0, 3), (4, 1, 6), (5, 4, 5), (5, 4, 7), (3, 9, 6),
    (5, -4, 5), (4, 0, 3), (4, 0, 6), (6, 4, 5), (5, -3, 6), (5, 3, 5), (4, 0, 3), (5, 3, 7),
]
STAGES[3].update(path_stage(_sky, start_y=28, pads=(9, 17), spikes_on=(1, 6, 13, 19, 24)))
STAGES[3]["pits"] = [(0, STAGES[3]["length"])]

# 5. 거인의 장난감 방: 스프링 도약 후 좁은 착지·가시·넓은 구덩이 연계
STAGES[4].update(
    StageBuilder(min_flat=5)
    .run([
        ("f", 9), ("w", 4), ("f", 5), ("p", 3), ("f", 2), ("g", 9), ("f", 9), ("s", 4), ("f", 5),
        ("G", 15), ("f", 5), ("w", 5), ("p", 3), ("f", 2), ("g", 9), ("f", 9), ("s", 4), ("f", 5),
        ("G", 16), ("f", 5), ("w", 4), ("s", 3), ("p", 3), ("f", 2), ("g", 9), ("f", 9), ("G", 15),
        ("f", 5), ("w", 5), ("p", 3), ("f", 2), ("g", 10), ("f", 9), ("s", 5), ("f", 5), ("G", 17),
        ("f", 5), ("w", 5), ("p", 3), ("f", 2), ("g", 9), ("f", 8),
    ])
    .result()
)

# 6. 우주 정거장: 짧은 레이저 오프 윈도우 + 연속 레이저 + 구덩이/벽/가시 조합
STAGES[5].update(
    StageBuilder(min_flat=5)
    .run([
        ("f", 9), ("l", 2.3, 1.35, 11), ("f", 5), ("w", 4), ("f", 5), ("l", 2.5, 1.5, 12), ("f", 5),
        ("s", 4), ("G", 15), ("f", 5), ("l", 2.1, 1.25, 11), ("f", 4), ("l", 2.4, 1.4, 11), ("f", 5),
        ("g", 8), ("w", 5), ("f", 5), ("l", 2.2, 1.3, 12), ("G", 16), ("f", 5), ("s", 4),
        ("l", 2.3, 1.35, 11), ("f", 4), ("l", 2.1, 1.25, 12), ("f", 5), ("w", 5), ("g", 8),
        ("f", 5), ("l", 2.0, 1.2, 12), ("G", 17), ("f", 5), ("s", 4), ("l", 2.2, 1.3, 11), ("f", 6),
    ])
    .result()
)


THEMES = {
    "fire": {
        "sky": (48, 24, 35), "far": (91, 43, 39), "ground": (75, 55, 58),
        "top": (184, 75, 45), "accent": (255, 130, 45), "hazard": (255, 90, 20)
    },
    "forest": {
        "sky": (21, 48, 47), "far": (36, 91, 68), "ground": (57, 83, 57),
        "top": (102, 161, 85), "accent": (178, 220, 108), "hazard": (195, 76, 90)
    },
    "ocean": {
        "sky": (6, 43, 58), "far": (16, 75, 89), "ground": (20, 49, 60),
        "top": (48, 128, 141), "accent": (116, 231, 220), "hazard": (255, 112, 163)
    },
    "sky": {
        "sky": (128, 196, 228), "far": (184, 218, 234), "ground": (54, 72, 98),
        "top": (113, 160, 126), "accent": (247, 252, 255), "hazard": (110, 108, 157)
    },
    "toy": {
        "sky": (78, 67, 91), "far": (118, 99, 119), "ground": (91, 70, 77),
        "top": (184, 127, 137), "accent": (255, 205, 128), "hazard": (245, 91, 135)
    },
    "space": {
        "sky": (9, 13, 35), "far": (31, 42, 78), "ground": (54, 63, 89),
        "top": (104, 130, 177), "accent": (80, 225, 255), "hazard": (255, 60, 112)
    },
}

THEME_UI = {
    "fire": {
        "fonts": THEME_FONTS["fire"],
        "title": FIRE_IVORY, "muted": FIRE_MUTED, "accent": FIRE_GOLD,
        "panel": (24, 14, 22), "edge": (111, 43, 39), "shadow": (104, 39, 34),
        "bar": (57, 28, 36), "outline": (142, 70, 47), "border": (142, 70, 47),
        "failure": (255, 120, 86), "goal": FIRE_IVORY, "minimap_goal": (255, 118, 42),
        "collapse": ((255, 111, 34), (139, 55, 43)),
    },
    "forest": {
        "fonts": THEME_FONTS["forest"],
        "title": (198, 255, 215), "muted": (146, 205, 176), "accent": (104, 255, 173),
        "panel": (7, 26, 29), "edge": (39, 106, 82), "shadow": (9, 42, 37),
        "bar": (17, 56, 48), "outline": (60, 143, 100), "border": (60, 143, 100),
        "failure": (255, 139, 158), "goal": (175, 255, 207), "minimap_goal": (85, 237, 161),
        "collapse": ((194, 125, 196), (68, 127, 75)),
    },
    "ocean": {
        "fonts": THEME_FONTS["ocean"],
        "title": (177, 255, 235), "muted": (112, 184, 192), "accent": (116, 231, 220),
        "panel": (5, 28, 40), "edge": (37, 112, 129), "shadow": (4, 34, 47),
        "bar": (13, 57, 70), "outline": (57, 137, 151), "border": (49, 133, 149),
        "failure": (255, 126, 171), "goal": (177, 255, 235), "minimap_goal": (116, 231, 220),
        "collapse": ((255, 112, 163), (59, 145, 151)),
    },
    "sky": {
        "fonts": THEME_FONTS["sky"],
        "title": (239, 249, 255), "muted": (178, 205, 219), "accent": (167, 224, 218),
        "panel": (24, 42, 62), "edge": (112, 157, 176), "shadow": (28, 47, 69),
        "bar": (35, 54, 76), "outline": (126, 169, 188), "border": (112, 157, 176),
        "failure": (244, 249, 235), "goal": (231, 255, 246), "minimap_goal": (124, 219, 205),
        "collapse": ((255, 205, 104), (125, 167, 133)),
    },
    "toy": {
        "fonts": THEME_FONTS["toy"],
        "title": (255, 239, 221), "muted": (216, 173, 166), "accent": (255, 205, 128),
        "panel": (54, 39, 61), "edge": (171, 119, 131), "shadow": (58, 42, 65),
        "bar": (93, 60, 79), "outline": (186, 132, 144), "border": (171, 119, 131),
        "failure": (255, 161, 154), "goal": (255, 239, 203), "minimap_goal": (75, 239, 176),
        "collapse": ((245, 91, 135), (216, 159, 139)),
    },
    "space": {
        "fonts": THEME_FONTS["space"],
        "title": (207, 240, 255), "muted": SPACE_MUTED, "accent": SPACE_CYAN,
        "panel": (8, 14, 33), "edge": (72, 131, 175), "shadow": (16, 24, 52),
        "bar": (23, 38, 67), "outline": (72, 131, 175), "border": (72, 131, 175),
        "failure": (255, 122, 175), "goal": (139, 255, 238), "minimap_goal": SPACE_CYAN,
        "collapse": (SPACE_ROSE, (82, 178, 205)),
    },
}
DEFAULT_THEME_UI = {
    "fonts": (FONT, SMALL, SMALL, BIG), "title": WHITE, "muted": MUTED,
    "accent": YELLOW, "panel": (10, 15, 28), "edge": None, "shadow": None,
    "bar": (38, 51, 78), "outline": None, "border": (60, 132, 110),
    "failure": (255, 110, 100), "goal": WHITE, "minimap_goal": (255, 220, 80), "body": FONT,
}


# ---------------------------------------------------------------------------
# Helpers and data classes
# ---------------------------------------------------------------------------

def draw_text(surface, text, font, color, x, y, center=False):
    image = font.render(str(text), True, color)
    rect = image.get_rect()
    if center:
        rect.center = (x, y)
    else:
        rect.topleft = (x, y)
    surface.blit(image, rect)


def draw_framed_rect(surface, rect, fill, border, radius=0):
    pygame.draw.rect(surface, fill, rect, border_radius=radius)
    pygame.draw.rect(surface, border, rect, 1, border_radius=radius)
    return rect


def clamp(value, low, high):
    return max(low, min(high, value))


def load_best_times(path):
    try:
        with open(path, "r", encoding="utf-8") as save_file:
            data = json.load(save_file)
    except FileNotFoundError:
        return {}

    if not isinstance(data, dict):
        raise ValueError(f"Best-time save must contain an object: {path}")
    best_times = {}
    for stage_key, seconds in data.items():
        if (not isinstance(stage_key, str) or isinstance(seconds, bool)
                or not isinstance(seconds, (int, float))
                or not math.isfinite(seconds) or seconds < 0):
            raise ValueError(f"Invalid best-time entry in save file: {path}")
        best_times[stage_key] = float(seconds)
    return best_times


def save_best_times(path, best_times):
    save_dir = os.path.dirname(path)
    os.makedirs(save_dir, exist_ok=True)
    temporary_path = path + ".tmp"
    with open(temporary_path, "w", encoding="utf-8") as save_file:
        json.dump(best_times, save_file, ensure_ascii=False, indent=2, sort_keys=True)
    os.replace(temporary_path, path)


def update_best_time(best_times, stage_key, clear_time):
    previous_best = best_times.get(stage_key)
    record_improved = previous_best is None or clear_time < previous_best
    if record_improved:
        best_times[stage_key] = clear_time
    return previous_best, record_improved


def format_clear_time(seconds):
    centiseconds = max(0, int(seconds * 100 + 0.5))
    minutes, remainder = divmod(centiseconds, 6000)
    whole_seconds, fractional = divmod(remainder, 100)
    return f"{minutes:02d}:{whole_seconds:02d}.{fractional:02d}"


@dataclass
class Structure:
    cells: list
    block_type: str
    group_id: int
    falling: bool = False
    vy: float = 0.0
    breaking_at: float = 0.0
    blink: bool = False


@dataclass
class FallingBlock:
    rect: pygame.Rect
    block_type: str = "normal"
    vy: float = 0.0
    landed: bool = False
    previous_y: float = 0.0
    breaking_at: float = 0.0
    fall_speed_mult: float = 1.0
    cells: list | None = None

    def cell_rects(self):
        if not self.cells:
            return [self.rect.copy()]
        return [pygame.Rect(self.rect.x + dx * TILE, self.rect.y + dy * TILE, TILE, TILE)
                for dx, dy in self.cells]


SHAPES = [
    [(0, 0), (1, 0), (2, 0), (3, 0)],
    [(0, 0), (1, 0), (0, 1), (1, 1)],
    [(0, 0), (1, 0), (2, 0), (1, 1)],
    [(1, 0), (2, 0), (0, 1), (1, 1)],
    [(0, 0), (1, 0), (1, 1), (2, 1)],
    [(0, 0), (0, 1), (1, 1), (2, 1)],
    [(2, 0), (0, 1), (1, 1), (2, 1)],
]


def rotate_shape(shape):
    rotated = [(-y, x) for x, y in shape]
    min_x = min(x for x, y in rotated)
    min_y = min(y for x, y in rotated)
    return [(x - min_x, y - min_y) for x, y in rotated]


# 설치 블록 슬롯 해석 (BUILD_SLOTS를 읽어 설치 순서 목록으로 바꿈)
SHAPE_LETTERS = {
    "I": SHAPES[0], "O": SHAPES[1], "T": SHAPES[2],
    "S": SHAPES[3], "Z": SHAPES[4], "J": SHAPES[5], "L": SHAPES[6],
}
BLOCK_TYPES = ("normal", "bounce", "glass", "climb", "jump")
SLOTS_PER_STAGE = 10


def build_queue_for(stage_index):
    """스테이지 번호(0부터)에 맞는 [(모양, 종류), ...] 설치 순서를 만든다. N 슬롯은 건너뜀."""
    stage_no = stage_index + 1
    slots = BUILD_SLOTS.get(stage_no, ())
    queue = []
    for slot, entry in enumerate(slots, 1):
        if not 1 <= slot <= SLOTS_PER_STAGE:
            raise ValueError(f"BUILD_SLOTS {stage_no}번 맵: 슬롯 번호는 1~{SLOTS_PER_STAGE}만 가능 (입력: {slot})")
        if isinstance(entry, str):
            letter, block_type = entry, "normal"
        elif len(entry) == 1:
            letter, block_type = entry[0], "normal"
        else:
            letter, block_type = entry
        letter = str(letter).upper()
        if letter == "N":
            continue
        if letter not in SHAPE_LETTERS:
            raise ValueError(f"BUILD_SLOTS {stage_no}번 맵 {slot}번 슬롯: 모양은 I,O,Z,S,J,L,T,N 중 하나 (입력: {letter!r})")
        block_type = str(block_type).lower()
        if block_type not in BLOCK_TYPES:
            raise ValueError(f"BUILD_SLOTS {stage_no}번 맵 {slot}번 슬롯: 종류는 {BLOCK_TYPES} 중 하나 (입력: {block_type!r})")
        queue.append((SHAPE_LETTERS[letter], block_type))
    return queue


for _stage_index in range(len(STAGES)):   # 오타가 있으면 게임 시작 때 바로 알려줌
    build_queue_for(_stage_index)


# ---------------------------------------------------------------------------
# World
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# World systems
# ---------------------------------------------------------------------------
# 월드 생성, 충돌 판정, 시간 기반 갱신을 책임별로 분리한다.
# 각 시스템은 World 인스턴스의 동일한 상태를 공유하므로 기존 동작은 유지된다.

class WorldBuildSystem:
    """스테이지 데이터를 실제 월드 오브젝트로 구성한다."""

    def build_base(self):
        pits = set()
        for a, b in self.stage["pits"]:
            pits.update(range(a, b))
        for x in range(self.length):
            if x not in pits:
                for y in range(GROUND_ROW, WORLD_ROWS):
                    self.grid[(x, y)] = "ground"

        for x, y, w, h in self.stage["platforms"]:
            for xx in range(x, x + w):
                for yy in range(y, y + h):
                    self.grid[(xx, yy)] = "platform"

        for x, y, w, h in self.stage["walls"]:
            wall_h = clamp(h, 2, 6)
            wall_y = max(2, y)
            for xx in range(x, x + w):
                for yy in range(wall_y, min(wall_y + wall_h, GROUND_ROW)):
                    self.grid[(xx, yy)] = "wall"

        for x, y, w, h in self.stage["hazards"]:
            self.hazards.append(pygame.Rect(x * TILE, y * TILE, w * TILE, h * TILE))

        for x, y in self.stage.get("switches", []):
            self.switches.append({"rect": pygame.Rect(x * TILE, y * TILE, TILE, TILE), "activated": False, "gate": None})
        for x, y, w, h in self.stage.get("gates", []):
            self.gates.append(pygame.Rect(x * TILE, y * TILE, w * TILE, h * TILE))
        for sw, gate in zip(self.switches, self.gates):
            sw["gate"] = gate

        for x, y, w, h in self.stage.get("bounce_pads", []):
            self.bounce_pads.append(pygame.Rect(x * TILE, y * TILE, w * TILE, h * TILE))

        for x, y, w, h, period, active_time in self.stage.get("timed_hazards", []):
            self.timed_hazards.append({
                "rect": pygame.Rect(x * TILE, y * TILE, w * TILE, h * TILE),
                "period": period,
                "active_time": active_time,
                "offset": (x % 4) * 0.31,
            })

        for start, end, trigger in self.stage.get("collapse_sections", []):
            for tx in range(start, end):
                for ty in range(GROUND_ROW, WORLD_ROWS):
                    self.grid.pop((tx, ty), None)
            self.collapse_sections.append({
                "start": start,
                "end": end,
                "trigger": trigger,
                "drop_at": None,
                "dropped": False,
                "cols": 0.0,
            })

        self._place_default_items()

    def _place_default_items(self):
        for index, ratio in enumerate((0.34, 0.68)):
            target_x = clamp(int(self.length * ratio), 4, self.length - 5)
            supports = sorted({
                (abs(x - target_x), y, x)
                for (x, y), tile in self.grid.items()
                if tile in ("ground", "platform") and (x, y - 1) not in self.grid
            })
            for _, support_y, support_x in supports:
                rect = pygame.Rect(
                    support_x * TILE + 2,
                    support_y * TILE - TILE - 12,
                    12,
                    12,
                )
                if (
                    self.rect_hits_solid(rect)
                    or any(rect.colliderect(hazard) for hazard in self.hazards)
                    or any(rect.colliderect(item["rect"]) for item in self.switches)
                    or any(rect.colliderect(item["rect"]) for item in self.timed_hazards)
                    or any(rect.colliderect(item["rect"]) for item in self.items)
                ):
                    continue
                self.items.append({
                    "kind": "djump" if index == 0 else "shield",
                    "rect": rect,
                    "taken": False,
                })
                break


class WorldHazardSystem:
    """함정과 붕괴 지형의 상태를 갱신한다."""

    def active_hazards(self, now):
        result = list(self.hazards)
        for item in self.timed_hazards:
            if (now + item["offset"]) % item["period"] < item["active_time"]:
                result.append(item["rect"])
        return result

    def update_dynamic(self, player_x, now):
        for section in self.collapse_sections:
            if section["drop_at"] is None and player_x >= section["trigger"] * TILE:
                section["drop_at"] = now + 0.32
            if section["drop_at"] is not None and now >= section["drop_at"]:
                width = section["end"] - section["start"]
                section["cols"] = min(width, (now - section["drop_at"]) * CRUMBLE_SPEED)
                if section["cols"] >= width:
                    section["dropped"] = True


class WorldCollisionSystem:
    """지형, 구조물, 설치 가능 위치의 충돌을 판정한다."""

    def floor_rect(self, section, height):
        left = section["start"] * TILE + int(section["cols"] * TILE)
        return pygame.Rect(left, GROUND_ROW * TILE, max(0, section["end"] * TILE - left), height)

    def solid_at(self, tx, ty):
        return (tx, ty) in self.grid

    def rect_hits_solid(self, rect):
        left = math.floor(rect.left / TILE)
        right = math.floor((rect.right - 1) / TILE)
        top = math.floor(rect.top / TILE)
        bottom = math.floor((rect.bottom - 1) / TILE)
        for tx in range(left, right + 1):
            for ty in range(top, bottom + 1):
                if self.solid_at(tx, ty):
                    return True
        for structure in self.structures:
            for tx, ty in structure.cells:
                if rect.colliderect(pygame.Rect(tx * TILE, ty * TILE, TILE, TILE)):
                    return True
        for block in self.falling_blocks:
            if block.landed:
                if any(rect.colliderect(cell_rect) for cell_rect in block.cell_rects()):
                    return True
        if any(rect.colliderect(gate) for gate in self.gates):
            return True
        if any(rect.colliderect(pad) for pad in self.bounce_pads):
            return True
        for section in self.collapse_sections:
            if section["dropped"]:
                continue
            floor_rect = self.floor_rect(section, (WORLD_ROWS - GROUND_ROW) * TILE)
            if rect.colliderect(floor_rect):
                return True
        return False

    def can_place(self, cells):
        for tx, ty in cells:
            if tx < 1 or tx >= self.length - 1 or ty < 2 or ty >= GROUND_ROW:
                return False
            if (tx, ty) in self.grid:
                return False
            for structure in self.structures:
                if (tx, ty) in structure.cells:
                    return False
            cell_rect = pygame.Rect(tx * TILE, ty * TILE, TILE, TILE)
            if any(cell_rect.colliderect(h) for h in self.hazards):
                return False
            if any(cell_rect.colliderect(g) for g in self.gates):
                return False
            if any(cell_rect.colliderect(p) for p in self.bounce_pads):
                return False
            if any(cell_rect.colliderect(item["rect"]) for item in self.switches):
                return False
            if any(cell_rect.colliderect(item["rect"]) for item in self.timed_hazards):
                return False
            if any(cell_rect.colliderect(item["rect"]) for item in self.items if not item["taken"]):
                return False
            if any(
                cell_rect.colliderect(block_rect)
                for block in self.falling_blocks
                for block_rect in block.cell_rects()
            ):
                return False
        return True

    def add_structure(self, cells, block_type):
        if not self.can_place(cells):
            return False
        structure = Structure(cells[:], block_type, self.next_group)
        self.next_group += 1
        self.structures.append(structure)
        return True

    def remove_last_structure(self):
        if self.structures:
            self.structures.pop()

    def block_rects(self):
        for structure in self.structures:
            for tx, ty in structure.cells:
                yield structure, pygame.Rect(tx * TILE, ty * TILE, TILE, TILE)


class WorldBlockSystem:
    """설치 블록과 낙하 블록의 시간 기반 동작을 처리한다."""

    def update_structures(self, dt, player_rect=None, now=0):
        self.structures = [
            structure for structure in self.structures
            if not (structure.block_type == "glass"
                    and structure.breaking_at > 0
                    and now >= structure.breaking_at)
        ]

    def update_falling_blocks(self, dt, player_x, now, elapsed=0.0):
        progress = clamp(player_x / max(1, (self.length - 10) * TILE), 0.0, 1.0)
        speed_ramp = 1.0 + progress * 0.75 + min(0.55, elapsed * 0.015)

        if now >= self.next_falling_spawn:
            min_x = int(max(2 * TILE, player_x - 20 * TILE) // TILE)  # 유저 머리 바로 위까지 포함
            max_x = int(min((self.length - 5) * TILE, player_x + SCREEN_W + 40) // TILE)
            if max_x > min_x:
                if random.random() < 0.55:
                    center_tx = int((player_x + 260) // TILE)
                    tx = clamp(center_tx + random.randint(-12, 10), min_x, max_x)
                else:
                    tx = random.randint(min_x, max_x)

                cells = list(random.choice(SHAPES))
                width = max(x for x, _ in cells) + 1
                height = max(y for _, y in cells) + 1
                tx = min(tx, self.length - width - 2)
                rect = pygame.Rect(tx * TILE, -height * TILE, width * TILE, height * TILE)
                falling_type = random.choice(["normal", "bounce", "glass", "climb", "jump"])
                mult = speed_ramp * random.uniform(0.95, 1.28)
                self.falling_blocks.append(
                    FallingBlock(rect, falling_type, 110.0 * mult, False, float(rect.y), 0.0, mult, cells)
                )

            base_interval = max(0.52, 1.55 - progress * 0.65 - min(0.35, elapsed * 0.01))
            self.next_falling_spawn = now + random.uniform(base_interval * 0.72, base_interval * 1.15)

        landed_blocks = []
        for block in self.falling_blocks:
            if block.landed:
                continue
            block.previous_y = float(block.rect.y)
            gravity = 1180.0 * block.fall_speed_mult
            max_fall = 450.0 * block.fall_speed_mult
            block.vy = min(block.vy + gravity * dt, max_fall)
            # 낙하 블록은 땅/기존 블록과 충돌하지 않고 그대로 통과해 화면 아래로 사라진다
            block.rect.y += max(2, int(block.vy * dt))

        self.falling_blocks = [
            block for block in self.falling_blocks
            if block not in landed_blocks
            and block.rect.top < WORLD_ROWS * TILE + 100
            and not (block.block_type == "glass" and block.breaking_at > 0 and now >= block.breaking_at)
        ]


class World(WorldBuildSystem, WorldHazardSystem, WorldCollisionSystem, WorldBlockSystem):
    """스테이지의 모든 월드 상태를 보유하는 객체."""

    def __init__(self, stage):
        self.stage = stage
        self.length = stage["length"]
        self.grid = {}
        self.hazards = []
        self.structures = []
        self.falling_blocks = []
        self.items = []
        self.next_group = 1
        self.next_falling_spawn = 0.0
        self.switches = []
        self.gates = []
        self.bounce_pads = []
        self.timed_hazards = []
        self.collapse_sections = []
        self.build_base()


# ---------------------------------------------------------------------------
# Player
# ---------------------------------------------------------------------------

class Player:
    def __init__(self, x, y):
        self.x = float(x)
        self.y = float(y)
        self.w = 12
        self.h = 12
        self.vx = 0.0
        self.vy = 0.0
        self.on_ground = False
        self.jumps_left = 1
        self.jumps_left_max = 1
        self.jump_mult = 1.0
        self.wall_mode = False
        self.wall_side = 0
        self.wall_climb_suppressed = False
        self.hp = 4 - selected_difficulty
        self.invulnerable_until = 0.0
        self.dead = False
        self.won = False
        self.has_djump = False
        self.has_shield = False
        self.skill_pickup_order = []
        self.head_cell = None
        self.head_timer = 0.0
        self.spike_grace = 0.0
        self.bounce_x_timer = 0.0

    @property
    def rect(self):
        return pygame.Rect(round(self.x), round(self.y), self.w, self.h)

    @property
    def center(self):
        return self.x + self.w / 2, self.y + self.h / 2

    def respawn(self, start_y=None):
        self.x, self.y = 2 * TILE, (GROUND_ROW - 3) * TILE if start_y is None else start_y
        self.vx = self.vy = 0.0
        self.on_ground = False
        self.jumps_left = self.jumps_left_max
        self.wall_mode = False
        self.wall_side = 0
        self.wall_climb_suppressed = False
        self.dead = self.won = False
        self.hp = 4 - selected_difficulty
        self.invulnerable_until = 0.0
        self.head_cell = None
        self.head_timer = 0.0
        self.spike_grace = 0.0

    def give(self, kind):
        if kind == "djump":
            if self.has_djump:
                return False
            self.has_djump = True
            self.skill_pickup_order.append(kind)
        elif kind == "shield":
            if self.has_shield:
                return False
            self.has_shield = True
            self.skill_pickup_order.append(kind)
        return True

    def consume_skill(self, kind):
        if kind == "djump":
            self.has_djump = False
        elif kind == "shield":
            self.has_shield = False
        if kind in self.skill_pickup_order:
            self.skill_pickup_order.remove(kind)

    def set_passive_jump(self, enabled):
        self.jump_mult = math.sqrt(0.7) if enabled else 1.0
        self.jumps_left_max = 2 if enabled else 1
        self.jumps_left = self.jumps_left_max

    def hurt(self, now):
        if now < self.invulnerable_until:
            return
        if self.has_shield:
            self.consume_skill("shield")
            self.invulnerable_until = now + 1.0
            self.vy = -260
            return
        self.hp -= 1
        self.invulnerable_until = now + 1.0
        if self.hp <= 0:
            self.dead = True

    def jump(self):
        if self.wall_mode:
            return
        if self.jumps_left > 0:
            self.vy = -350 * self.jump_mult
            self.jumps_left -= 1
            self.on_ground = False
        elif self.has_djump:
            self.consume_skill("djump")
            self.vy = -350 * self.jump_mult
            self.on_ground = False

    def wall_climbable(self, world, side):
        probe = self.rect.copy()
        probe.x += side * 2
        for structure in world.structures:
            if structure.block_type != "climb" or structure.breaking_at:
                continue
            for tx, ty in structure.cells:
                if probe.colliderect(pygame.Rect(tx * TILE, ty * TILE, TILE, TILE)):
                    return True
        for block in world.falling_blocks:
            if block.landed and block.block_type == "climb" and not block.breaking_at:
                if any(probe.colliderect(cell_rect) for cell_rect in block.cell_rects()):
                    return True
        return False

    def toggle_wall_climb(self, world, direction):
        if self.wall_mode:
            if direction == -self.wall_side:
                self.wall_mode = False
                self.wall_side = 0
                self.vx = 0
                self.wall_climb_suppressed = True
            return
        if self.wall_climbable(world, direction):
            self.wall_mode = True
            self.wall_side = direction
            self.vx = self.vy = 0

    def move_and_collide(self, dt, world, now):
        self.x += self.vx * dt
        if world.rect_hits_solid(self.rect):
            bounce_hit = any(
                structure.block_type == "bounce" and any(
                    self.rect.colliderect(pygame.Rect(tx * TILE, ty * TILE, TILE, TILE))
                    for tx, ty in structure.cells
                ) for structure in world.structures if not structure.breaking_at
            )
            if self.vx > 0:
                while world.rect_hits_solid(self.rect):
                    self.x -= 1
            elif self.vx < 0:
                while world.rect_hits_solid(self.rect):
                    self.x += 1
            if bounce_hit:
                self.vx = -math.copysign(440, self.vx)
                self.bounce_x_timer = 0.18
            else:
                self.vx = 0

        old_bottom = self.y + self.h
        self.y += self.vy * dt
        self.on_ground = False
        if world.rect_hits_solid(self.rect):
            hit_type = None
            hit_cells = []
            for structure in world.structures:
                if structure.breaking_at:
                    continue
                for tx, ty in structure.cells:
                    tile_rect = pygame.Rect(tx * TILE, ty * TILE, TILE, TILE)
                    if self.rect.colliderect(tile_rect):
                        hit_cells.append((structure.block_type, tx, ty))
            if hit_cells:
                hit_type = hit_cells[0][0]
            if self.vy > 0:
                while world.rect_hits_solid(self.rect):
                    self.y -= 1
                self.vy = 0
                self.on_ground = True
                if hit_type == "bounce":
                    self.vy = -440
                    self.on_ground = False
                elif hit_type == "jump":
                    self.vy = -530
                    self.on_ground = False
            elif self.vy < 0:
                while world.rect_hits_solid(self.rect):
                    self.y += 1
                if hit_type == "bounce":
                    self.vy = 440
                else:
                    self.vy = 0
                hit_row = int(self.y // TILE)
                hit_cols = range(max(0, self.rect.left // TILE), min(world.length - 1, self.rect.right // TILE) + 1)
                candidates = [(hit_row, c) for c in hit_cols]
                self.head_cell = next((cell for cell in candidates if any(
                    (cell[0], cell[1]) in st.cells for st in world.structures
                )), None)
                self.head_timer = 0.3
            else:
                self.vy = 0

        for block in world.falling_blocks:
            if block.landed:
                continue
            for block_rect in block.cell_rects():
                # 이번 프레임에 블록이 지나온 구간까지 검사 (빠른 블록이 몸을 건너뛰는 것 방지)
                fall_dy = block.rect.y - int(block.previous_y)
                swept = block_rect.union(block_rect.move(0, -fall_dy))
                if fall_dy > 0 and self.rect.colliderect(swept):
                    # 직전 프레임에 블록이 내 머리보다 위에 있었다면 위에서 맞은 것
                    if block_rect.bottom - fall_dy <= old_bottom - self.h + 2:
                        self.hurt(now)
                        continue
                if not self.rect.colliderect(block_rect):
                    continue
                if self.vy >= 0 and old_bottom <= block_rect.top + 12:
                    self.y = block_rect.top - self.h
                    self.vy = 0
                    self.on_ground = True
                else:
                    overlap_left = self.rect.right - block_rect.left
                    overlap_right = block_rect.right - self.rect.left
                    overlap_top = self.rect.bottom - block_rect.top
                    overlap_bottom = block_rect.bottom - self.rect.top
                    smallest = min(overlap_left, overlap_right, overlap_top, overlap_bottom)
                    if smallest == overlap_top:
                        self.y = block_rect.top - self.h
                        self.vy = 0
                        self.on_ground = True
                    elif smallest == overlap_bottom:
                        self.y = block_rect.bottom
                        self.vy = max(0, self.vy)
                        if world.rect_hits_solid(self.rect):
                            self.hurt(now)
                    elif smallest == overlap_left:
                        self.x = block_rect.left - self.w
                        self.vx = min(0, self.vx)
                    else:
                        self.x = block_rect.right
                        self.vx = max(0, self.vx)

        self.x = clamp(self.x, 0, world.length * TILE - self.w)

    def update(self, dt, keys, world, now):
        if self.dead or self.won:
            return

        direction = int(bool(keys[pygame.K_d] or keys[pygame.K_RIGHT])) - int(bool(keys[pygame.K_a] or keys[pygame.K_LEFT]))
        self.head_timer = max(0.0, self.head_timer - dt)
        self.spike_grace = max(0.0, self.spike_grace - dt)
        self.bounce_x_timer = max(0.0, self.bounce_x_timer - dt)

        if self.wall_mode and not self.wall_climbable(world, self.wall_side):
            self.wall_mode = False
            self.wall_side = 0

        if direction == 0:
            self.wall_climb_suppressed = False

        if not self.wall_mode and not self.wall_climb_suppressed:
            if direction and self.wall_climbable(world, direction):
                self.wall_mode = True
                self.wall_side = direction
                self.vx = self.vy = 0

        if self.wall_mode:
            self.vx = 0
            if keys[pygame.K_SPACE] and not (keys[pygame.K_LCTRL] or keys[pygame.K_RCTRL]):
                self.vy = -82
            elif keys[pygame.K_LCTRL] or keys[pygame.K_RCTRL]:
                self.vy = 82
            else:
                self.vy = 0
            self.jumps_left = self.jumps_left_max
        else:
            accel, max_speed = 1120, 165
            if self.bounce_x_timer <= 0:
                if direction:
                    self.vx += direction * accel * dt
                    self.vx = clamp(self.vx, -max_speed, max_speed)
                else:
                    braking = accel * dt
                    self.vx = 0 if abs(self.vx) <= braking else self.vx - math.copysign(braking, self.vx)
            self.vy = min(self.vy + 680 * dt, 430)

        self.move_and_collide(dt, world, now)
        if self.on_ground:
            self.jumps_left = self.jumps_left_max

        if self.y > WORLD_ROWS * TILE + 100:
            self.dead = True
            return

        for hazard in world.active_hazards(now):
            if self.rect.colliderect(hazard):
                if self.has_shield:
                    self.consume_skill("shield")
                    self.invulnerable_until = now + 1.0
                    self.vy = -520
                    self.on_ground = False
                    self.spike_grace = 0.5
                elif now >= self.invulnerable_until and self.spike_grace <= 0:
                    self.dead = True
                break

        for switch in world.switches:
            if self.rect.colliderect(switch["rect"]) and not switch["activated"]:
                switch["activated"] = True
                if switch["gate"] in world.gates:
                    world.gates.remove(switch["gate"])

        material_blocks = [(st.block_type, r, st) for st, r in world.block_rects()]
        material_blocks += [(b.block_type, cell_rect, b) for b in world.falling_blocks if b.landed
                            for cell_rect in b.cell_rects()]
        for block_type, block_rect, block_obj in material_blocks:
            if block_obj.breaking_at and now >= block_obj.breaking_at:
                continue
            touching_top = (abs(self.rect.bottom - block_rect.top) <= 3
                            and self.rect.right > block_rect.left and self.rect.left < block_rect.right)
            touching_side = (self.rect.bottom > block_rect.top and self.rect.top < block_rect.bottom
                             and (abs(self.rect.right - block_rect.left) <= 3
                                  or abs(self.rect.left - block_rect.right) <= 3))
            touching = self.rect.colliderect(block_rect) or touching_top or touching_side
            if not touching:
                continue
            top_contact = self.vy >= 0 and (touching_top or self.rect.bottom - block_rect.top <= 8)
            if block_type in ("bounce", "jump") and top_contact:
                self.y = block_rect.top - self.h
                self.vy = -440 if block_type == "bounce" else -530
                self.on_ground = False
            elif block_type == "glass" and block_obj.breaking_at == 0:
                block_obj.breaking_at = now + 1.0

        for item in world.items:
            if not item["taken"] and self.rect.colliderect(item["rect"]):
                if self.give(item["kind"]):
                    item["taken"] = True

        if self.on_ground:
            for pad in world.bounce_pads:
                if abs(self.rect.bottom - pad.top) <= 3 and self.rect.right > pad.left and self.rect.left < pad.right:
                    self.vy = -530
                    self.on_ground = False
                    break

        goal_y = world.stage.get("goal_y", GROUND_ROW - 4)
        goal_rect = pygame.Rect(world.stage["goal"] * TILE, goal_y * TILE, TILE * 2, TILE * 4)
        if self.rect.colliderect(goal_rect):
            self.won = True

    def touching_wall(self, world, side):
        return self.wall_climbable(world, side)


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

THEME_NAMES = ("fire", "forest", "ocean", "sky", "toy", "space")
THEME_BACKGROUND_SCROLL = {
    "fire": 0.22, "forest": 0.12, "ocean": 0.14,
    "sky": 0.12, "toy": 0.14, "space": 0.08,
}
THEME_ART_CACHE = {}
THEME_MAP_COLORS = {
    "fire": {"ground": (53, 29, 34), "platform": (79, 39, 42), "wall": (65, 34, 41)},
    "forest": {"ground": (18, 48, 45), "platform": (39, 76, 57), "wall": (17, 43, 42)},
    "ocean": {"ground": (14, 43, 54), "platform": (24, 72, 81), "wall": (11, 37, 50)},
    "sky": {"ground": (54, 72, 91), "platform": (77, 104, 119), "wall": (48, 65, 87)},
    "toy": {"ground": (118, 79, 81), "platform": (143, 88, 106), "wall": (117, 82, 98)},
    "space": {"ground": (31, 43, 69), "platform": (46, 61, 91), "wall": (26, 36, 61)},
}


def load_theme_art(theme_name):
    if theme_name not in THEME_NAMES:
        raise ValueError(f"Unknown visual theme: {theme_name}")
    if theme_name not in THEME_ART_CACHE:
        asset_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "images", "theme_art")
        background = pygame.image.load(os.path.join(asset_dir, f"{theme_name}_background.png"))
        atlas = pygame.image.load(os.path.join(asset_dir, f"{theme_name}_atlas.png"))
        THEME_ART_CACHE[theme_name] = background, atlas
    return THEME_ART_CACHE[theme_name]


def draw_background(surface, camera_x, theme, theme_name=None):
    if theme_name is None:
        raise ValueError("A stage theme is required to draw its background")
    background, _ = load_theme_art(theme_name)
    offset = int(camera_x * THEME_BACKGROUND_SCROLL[theme_name]) % SCREEN_W
    surface.blit(background, (0, 0), pygame.Rect(offset, 0, SCREEN_W, SCREEN_H))


def draw_theme_map_tile(surface, rect, kind, tx, ty, theme_name):
    _, atlas = load_theme_art(theme_name)
    rows = {"ground": 0, "platform": 1, "wall": 2}
    source = pygame.Rect(((tx * 7 + ty * 3) % 4) * TILE, rows.get(kind, 2) * TILE, TILE, TILE)
    surface.blit(atlas, rect, source)


def draw_theme_hazard(surface, rect, theme_name):
    _, atlas = load_theme_art(theme_name)
    sprite = atlas.subsurface((80, 48, 64, 32))
    if rect.width != 64:
        sprite = pygame.transform.scale(sprite, (rect.width, 32))
    surface.blit(sprite, (rect.left, rect.top - 8))


def draw_theme_bounce_pad(surface, rect, theme_name):
    _, atlas = load_theme_art(theme_name)
    sprite = atlas.subsurface((144, 48, 64, 32))
    if rect.width != 64:
        sprite = pygame.transform.scale(sprite, (rect.width, 32))
    surface.blit(sprite, (rect.left, rect.top - 8))


def draw_theme_goal(surface, x, y, theme_name):
    _, atlas = load_theme_art(theme_name)
    surface.blit(atlas, (int(x), int(y)), pygame.Rect(208, 48, 32, 64))


BLOCK_TYPE_COLORS = {
    "normal": (120, 130, 165),
    "climb": (70, 190, 110),
    "bounce": (240, 210, 90),
    "glass": (205, 210, 220),
    "jump": (110, 216, 230),
}


def draw_sky_platform_base(surface, left, top, width):
    right = left + width
    center = left + width // 2
    island = [(left, top + 5), (right, top + 5), (right - 9, top + 20),
              (center + 3, top + 34), (center - 4, top + 30), (left + 8, top + 19)]
    pygame.draw.polygon(surface, (45, 63, 87), island)
    pygame.draw.polygon(surface, (113, 142, 153), island, 1)
    pygame.draw.polygon(
        surface, (69, 89, 111),
        [(left + 4, top + 9), (right - 5, top + 9), (center + 2, top + 18)],
    )
    pygame.draw.line(surface, (40, 57, 78), (left + 11, top + 19),
                     (left + 17, top + 24), 1)
    pygame.draw.line(surface, (40, 57, 78), (right - 14, top + 17),
                     (right - 19, top + 23), 1)


def draw_space_laser(surface, rect, active):
    emitter = (46, 61, 93)
    pygame.draw.rect(surface, (16, 23, 47), rect)
    if active:
        glow = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
        glow.fill((255, 55, 142, 38))
        surface.blit(glow, rect.topleft)
        for offset, alpha_color in ((-3, (255, 78, 159)), (0, (255, 199, 236)), (3, (255, 78, 159))):
            x = rect.centerx + offset
            pygame.draw.line(surface, alpha_color, (x, rect.top + 10), (x, rect.bottom - 10), 2 if offset == 0 else 1)
        pygame.draw.line(surface, (255, 129, 195), (rect.left + 3, rect.top + 14),
                         (rect.right - 3, rect.top + 14), 1)
        pygame.draw.line(surface, (255, 129, 195), (rect.left + 3, rect.bottom - 14),
                         (rect.right - 3, rect.bottom - 14), 1)
    else:
        pygame.draw.line(surface, (70, 91, 128), (rect.centerx, rect.top + 9),
                         (rect.centerx, rect.bottom - 9), 1)
        pygame.draw.circle(surface, (105, 141, 177), rect.center, 2)

    pygame.draw.rect(surface, emitter, (rect.left - 4, rect.top - 3, rect.width + 8, 8), border_radius=2)
    pygame.draw.rect(surface, (93, 132, 174), (rect.left - 4, rect.top - 3, rect.width + 8, 8), 1, border_radius=2)
    pygame.draw.rect(surface, emitter, (rect.left - 4, rect.bottom - 5, rect.width + 8, 8), border_radius=2)
    pygame.draw.rect(surface, (93, 132, 174), (rect.left - 4, rect.bottom - 5, rect.width + 8, 8), 1, border_radius=2)
    indicator = (255, 107, 177) if active else (94, 210, 218)
    pygame.draw.circle(surface, indicator, (rect.centerx, rect.top + 1), 2)
    pygame.draw.circle(surface, indicator, (rect.centerx, rect.bottom - 1), 2)


def draw_type_block(surface, rect, block_type, theme_name=None):
    if theme_name not in THEME_NAMES:
        pygame.draw.rect(surface, BLOCK_TYPE_COLORS.get(block_type, BLOCK_TYPE_COLORS["normal"]), rect)
        pygame.draw.rect(surface, (35, 45, 65), rect, 1)
        return
    _, atlas = load_theme_art(theme_name)
    columns = {"normal": 0, "climb": 1, "bounce": 2, "glass": 3, "jump": 4}
    source = pygame.Rect(columns.get(block_type, 0) * TILE, 48, TILE, TILE)
    surface.blit(atlas, rect, source)


def draw_toy_bounce_pad(surface, rect, now):
    pygame.draw.rect(surface, (91, 56, 76), rect)
    pygame.draw.rect(surface, (216, 138, 150), rect, 1)
    pygame.draw.line(surface, (255, 211, 142), (rect.left + 3, rect.top + 2),
                     (rect.right - 3, rect.top + 2), 2)
    center_x = rect.centerx
    coil = [
        (center_x - 6, rect.top + 4), (center_x + 6, rect.top + 6),
        (center_x - 6, rect.top + 9), (center_x + 6, rect.top + 12),
        (center_x - 5, rect.bottom - 3),
    ]
    pygame.draw.lines(surface, (103, 55, 81), False, coil, 5)
    pygame.draw.lines(surface, (255, 205, 128), False, coil, 2)
    orb_y = rect.top - 8
    orb_radius = 5 + int(now * 3) % 2
    pygame.draw.circle(surface, (192, 106, 101), (center_x, orb_y), orb_radius + 2)
    pygame.draw.circle(surface, (255, 194, 110), (center_x, orb_y), orb_radius)
    pygame.draw.circle(surface, (255, 239, 191), (center_x - 1, orb_y - 1), 2)


def draw_space_bounce_pad(surface, rect, now):
    pygame.draw.rect(surface, (22, 38, 67), rect)
    pygame.draw.rect(surface, (93, 145, 187), rect, 1)
    pygame.draw.line(surface, SPACE_CYAN, (rect.left + 3, rect.top + 2),
                     (rect.right - 3, rect.top + 2), 2)
    center_x = rect.centerx
    coil = [
        (center_x - 6, rect.top + 4), (center_x + 6, rect.top + 7),
        (center_x - 6, rect.top + 10), (center_x + 6, rect.top + 13),
        (center_x - 4, rect.bottom - 3),
    ]
    pygame.draw.lines(surface, (30, 45, 80), False, coil, 5)
    pygame.draw.lines(surface, (113, 226, 238), False, coil, 2)
    pulse_y = rect.top - 7 - int(now * 5) % 3
    pygame.draw.polygon(surface, (58, 108, 155),
                        [(center_x, pulse_y - 5), (center_x + 5, pulse_y),
                         (center_x, pulse_y + 5), (center_x - 5, pulse_y)])
    pygame.draw.circle(surface, (225, 255, 255), (center_x, pulse_y), 2)


def get_player_ball_sprite(size):
    size = tuple(size)
    if size not in PLAYER_BALL_CACHE:
        PLAYER_BALL_CACHE[size] = pygame.transform.smoothscale(PLAYER_BALL_IMAGE, size)
    return PLAYER_BALL_CACHE[size]


def get_skill_ball_sprite(kind, color, size):
    size = tuple(size)
    key = (kind, color, size)
    if key not in SKILL_BALL_CACHE:
        source = pygame.transform.smoothscale(SKILLS_BALL_IMAGE, size)
        sprite = pygame.Surface(size, pygame.SRCALPHA)
        for y in range(size[1]):
            for x in range(size[0]):
                pixel = source.get_at((x, y))
                if pixel.a == 0:
                    continue
                brightness = (pixel.r + pixel.g + pixel.b) / 765
                shade = 0.45 + brightness * 0.55
                tinted = tuple(min(255, int(channel * shade)) for channel in color)
                sprite.set_at((x, y), (*tinted, pixel.a))
        draw_skill_symbol(sprite, kind)
        SKILL_BALL_CACHE[key] = sprite
    return SKILL_BALL_CACHE[key]


def draw_skill_symbol(surface, kind):
    width, height = surface.get_size()
    if min(width, height) < 32:
        return

    scale = min(width, height) / 32
    center_x, center_y = width // 2, height // 2
    line_width = max(1, round(2 * scale))
    shadow = (22, 18, 38)
    highlight = (255, 255, 255)

    def points_at(points):
        return [
            (round(center_x + x * scale), round(center_y + y * scale))
            for x, y in points
        ]

    def draw_path(points):
        points = points_at(points)
        pygame.draw.lines(surface, shadow, False, points, line_width + 2)
        pygame.draw.lines(surface, highlight, False, points, line_width)

    def draw_block():
        side = round(18 * scale)
        rect = pygame.Rect(0, 0, side, side)
        rect.center = (center_x, center_y)
        pygame.draw.rect(surface, shadow, rect, line_width + 2)
        pygame.draw.rect(surface, highlight, rect, line_width)

    if kind in ("passive_jump", "djump"):
        draw_path(((-8, 3), (0, -5), (8, 3)))
        draw_path(((-8, 11), (0, 3), (8, 11)))
    elif kind == "destroy":
        draw_block()
        draw_path(((-1, -8), (-4, -2), (1, 1), (-3, 8)))
    elif kind == "create":
        draw_block()
        draw_path(((-6, 0), (6, 0)))
        draw_path(((0, -6), (0, 6)))
    elif kind == "shield":
        outline = points_at(((0, -10), (8, -7), (7, 2), (0, 10), (-7, 2), (-8, -7)))
        pygame.draw.polygon(surface, shadow, outline, line_width + 2)
        pygame.draw.polygon(surface, highlight, outline, line_width)


def draw_world(surface, world, camera_x, now, build_preview=None):
    theme_name = world.stage["theme"]
    theme = THEMES[theme_name]
    style = THEME_UI.get(theme_name)
    themed = style is not None
    ocean_theme = theme_name == "ocean"
    sky_theme = theme_name == "sky"
    toy_theme = theme_name == "toy"
    space_theme = theme_name == "space"
    draw_background(surface, camera_x, theme, theme_name)

    for (tx, ty), kind in world.grid.items():
        sx = tx * TILE - camera_x
        if sx < -TILE or sx > SCREEN_W:
            continue
        draw_theme_map_tile(surface, (int(sx), ty * TILE, TILE, TILE), kind, tx, ty, world.stage["theme"])

    if sky_theme:
        platform_rows = {}
        for tx, ty in world.grid:
            if world.grid[(tx, ty)] == "platform":
                platform_rows.setdefault(ty, []).append(tx)
        for ty, positions in platform_rows.items():
            positions.sort()
            start_tx = previous_tx = positions[0]
            for tx in positions[1:] + [None]:
                if tx is None or tx != previous_tx + 1:
                    island_x = start_tx * TILE - camera_x
                    island_width = (previous_tx - start_tx + 1) * TILE
                    if island_x + island_width >= 0 and island_x <= SCREEN_W:
                        draw_sky_platform_base(surface, island_x, ty * TILE, island_width)
                    if tx is None:
                        break
                    start_tx = tx
                previous_tx = tx

    for hazard in world.hazards:
        r = hazard.move(-camera_x, 0)
        if r.right < 0 or r.left > SCREEN_W:
            continue
        draw_theme_hazard(surface, r, world.stage["theme"])

    for structure, rect in world.block_rects():
        r = rect.move(-camera_x, 0)
        if r.right < 0 or r.left > SCREEN_W:
            continue
        if structure.block_type == "glass" and structure.breaking_at and int(now * 9) % 2 == 0:
            continue
        draw_type_block(surface, r, structure.block_type, world.stage["theme"])

    for block in world.falling_blocks:
        if block.breaking_at and int(now * 9) % 2 == 0:
            continue
        for cell_rect in block.cell_rects():
            r = cell_rect.move(-camera_x, 0)
            if r.right < 0 or r.left > SCREEN_W:
                continue
            draw_type_block(surface, r, block.block_type, world.stage["theme"])

    for item in world.items:
        if item["taken"]:
            continue
        r = item["rect"].move(-camera_x, 0)
        color = (255, 215, 70) if item["kind"] == "djump" else (90, 210, 255)
        skill_sprite = get_skill_ball_sprite(item["kind"], color, (16, 16))
        surface.blit(skill_sprite, (r.centerx - 8, r.centery - 8))

    for switch in world.switches:
        r = switch["rect"].move(-camera_x, 0)
        if ocean_theme:
            color = (116, 231, 220) if switch["activated"] else (255, 112, 163)
            pygame.draw.rect(surface, (8, 39, 53), r)
            pygame.draw.rect(surface, (45, 122, 136), r, 1)
            pygame.draw.circle(surface, color, r.center, 5, 1)
            pygame.draw.circle(surface, (211, 255, 241), r.center, 2)
            pygame.draw.line(surface, color, (r.left + 3, r.bottom - 3), (r.right - 3, r.bottom - 3), 1)
        else:
            pygame.draw.rect(surface, (95, 235, 180) if switch["activated"] else (230, 205, 75), r)
            pygame.draw.circle(surface, (245, 255, 225), r.center, 4)
    for gate in world.gates:
        r = gate.move(-camera_x, 0)
        if ocean_theme:
            pygame.draw.rect(surface, (5, 30, 43), r)
            pygame.draw.rect(surface, (64, 162, 166), r, 2)
            for xx in range(r.left + 5, r.right, 10):
                pygame.draw.line(surface, (101, 204, 194), (xx, r.top + 2), (xx, r.bottom - 2), 2)
            for yy in range(r.top + 12, r.bottom, 32):
                pygame.draw.line(surface, (25, 82, 98), (r.left + 2, yy), (r.right - 2, yy), 1)
            pygame.draw.circle(surface, (255, 112, 163), r.center, 5, 1)
        else:
            pygame.draw.rect(surface, (115, 205, 220), r)
            for yy in range(r.top, r.bottom, 18):
                pygame.draw.line(surface, (35, 75, 105), (r.left, yy), (r.right, yy), 3)
    for pad in world.bounce_pads:
        r = pad.move(-camera_x, 0)
        if r.right < 0 or r.left > SCREEN_W:
            continue
        if world.stage["theme"] == "toy":
            draw_toy_bounce_pad(surface, r, now)
        elif world.stage["theme"] == "space":
            draw_space_bounce_pad(surface, r, now)
        else:
            draw_theme_bounce_pad(surface, r, world.stage["theme"])
    for item in world.timed_hazards:
        r = item["rect"].move(-camera_x, 0)
        active = (now + item["offset"]) % item["period"] < item["active_time"]
        if space_theme:
            draw_space_laser(surface, r, active)
        else:
            pygame.draw.rect(surface, (255, 65, 115) if active else (70, 95, 125), r)

    for section in world.collapse_sections:
        if section["dropped"]:
            continue
        r = world.floor_rect(section, (WORLD_ROWS - GROUND_ROW) * TILE).move(-camera_x, 0)
        floor_color = THEME_MAP_COLORS[world.stage["theme"]]["ground"]
        pygame.draw.rect(surface, floor_color, r)
        warn = section["drop_at"] is not None
        collapse_colors = style.get("collapse") if style else None
        edge_color = (collapse_colors[0 if warn else 1] if collapse_colors
                      else theme["hazard"] if warn else theme["top"])
        pygame.draw.line(surface, edge_color,
                         (r.left, r.top), (r.right, r.top), 3)
        if not warn:
            for cx in range(r.left + 12, r.right, 24):
                pygame.draw.line(surface, theme["far"], (cx, r.top + 3), (cx + 5, r.top + 12), 2)

    start_x = 2 * TILE - camera_x
    start_y = world.stage.get("start_y", GROUND_ROW - 3) * TILE
    if ocean_theme:
        pygame.draw.rect(surface, (16, 86, 100), (start_x, start_y, 9, 3 * TILE))
        pygame.draw.rect(surface, (116, 231, 220), (start_x, start_y, 2, 3 * TILE))
        draw_text(surface, "START", THEME_FONTS["ocean"][2], (177, 255, 235), start_x - 8, start_y - 19)
    elif sky_theme:
        pygame.draw.rect(surface, (54, 72, 91), (start_x, start_y, 9, 3 * TILE))
        pygame.draw.rect(surface, (239, 249, 226), (start_x, start_y, 2, 3 * TILE))
        draw_text(surface, "START", THEME_FONTS["sky"][2], (255, 255, 239), start_x - 8, start_y - 19)
    elif toy_theme:
        pygame.draw.rect(surface, (92, 56, 76), (start_x, start_y, 10, 3 * TILE))
        pygame.draw.rect(surface, (242, 188, 132), (start_x, start_y, 2, 3 * TILE))
        draw_text(surface, "START", THEME_FONTS["toy"][2], (255, 239, 203), start_x - 8, start_y - 19)
    elif space_theme:
        pygame.draw.rect(surface, (24, 42, 72), (start_x, start_y, 10, 3 * TILE))
        pygame.draw.rect(surface, SPACE_CYAN, (start_x, start_y, 2, 3 * TILE))
        draw_text(surface, "START", THEME_FONTS["space"][2], (139, 255, 238), start_x - 8, start_y - 19)
    else:
        pygame.draw.rect(surface, (90, 220, 145), (start_x, start_y, 8, 3 * TILE))
    goal_x = world.stage["goal"] * TILE - camera_x
    goal_y = world.stage.get("goal_y", GROUND_ROW - 4) * TILE
    draw_theme_goal(surface, goal_x, goal_y, world.stage["theme"])
    goal_font = style["fonts"][2] if style else SMALL
    goal_color = style["goal"] if style else WHITE
    themed_goal = themed
    draw_text(surface, "EXIT" if themed_goal else "GOAL", goal_font, goal_color, goal_x - 4, goal_y - 23)

    if build_preview:
        cells, valid, block_type = build_preview
        for tx, ty in cells:
            rect = pygame.Rect(tx * TILE - camera_x, ty * TILE, TILE, TILE)
            if valid and themed:
                draw_type_block(surface, rect, block_type, world.stage["theme"])
            else:
                color = BLOCK_TYPE_COLORS.get(block_type, BLOCK_TYPE_COLORS["normal"]) if valid else (235, 85, 85)
                pygame.draw.rect(surface, color, rect)


def draw_player(surface, player, camera_x, now):
    if player.invulnerable_until > now and int(now * 12) % 2 == 0:
        return
    r = player.rect.move(-camera_x, 0)
    center = r.center
    sprite_size = (TILE, TILE)
    sprite_rect = pygame.Rect((0, 0), sprite_size)
    sprite_rect.center = center
    surface.blit(get_player_ball_sprite(sprite_size), sprite_rect.topleft)
    active_skill_colors = []
    for kind in player.skill_pickup_order:
        if kind == "djump" and player.has_djump:
            active_skill_colors.append((255, 215, 70))
        elif kind == "shield" and player.has_shield:
            active_skill_colors.append((90, 210, 255))
    for index, color in enumerate(active_skill_colors):
        radius = TILE // 2 + index * 2
        pygame.draw.circle(surface, color, center, radius, 1)
    if player.wall_mode:
        sprite = get_skill_ball_sprite("wall", (90, 210, 255), (7, 7))
        surface.blit(sprite, (center[0] - 3, r.top - 7))


def draw_minimap(surface, world, camera_x, cursor_tx=None, player=None):
    theme = THEMES[world.stage["theme"]]
    mw = 720
    scale = mw / (world.length * TILE)
    mh = max(30, int(WORLD_ROWS * TILE * scale))
    x0, y0 = (SCREEN_W - mw) // 2, SCREEN_H - mh - 46
    if getattr(world, "_mini", None) is None:
        base = pygame.Surface((mw, mh), pygame.SRCALPHA)
        base.fill((8, 12, 24, 205))
        for (tx, ty), kind in world.grid.items():
            tile_colors = THEME_MAP_COLORS[world.stage["theme"]]
            c = tile_colors.get(kind, tile_colors["wall"])
            base.fill(c, (int(tx * TILE * scale), int(ty * TILE * scale),
                          max(1, int(TILE * scale) + 1), max(1, int(TILE * scale) + 1)))
        for hz in world.hazards:
            base.fill(theme["hazard"], (int(hz.x * scale), int(hz.y * scale), max(1, int(hz.w * scale)), 2))
        for pad in world.bounce_pads:
            pad_color = SPACE_CYAN if world.stage["theme"] == "space" else (255, 190, 65)
            base.fill(pad_color, (int(pad.x * scale), int(pad.y * scale), max(2, int(pad.w * scale)), 2))
        for item in world.timed_hazards:
            r = item["rect"]
            laser_color = SPACE_ROSE if world.stage["theme"] == "space" else (255, 65, 115)
            base.fill(laser_color, (int(r.x * scale), int(r.y * scale), 2, int(r.h * scale)))
        gx = int(world.stage["goal"] * TILE * scale)
        gy = int(world.stage.get("goal_y", GROUND_ROW - 4) * TILE * scale)
        goal_color = THEME_UI.get(world.stage["theme"], DEFAULT_THEME_UI)["minimap_goal"]
        base.fill(goal_color, (gx, gy, 3, max(4, int(4 * TILE * scale))))
        world._mini = base
    surface.blit(world._mini, (x0, y0))
    for section in world.collapse_sections:
        if not section["dropped"]:
            r = world.floor_rect(section, (WORLD_ROWS - GROUND_ROW) * TILE)
            surface.fill(theme["hazard"], (x0 + int(r.x * scale), y0 + int(r.y * scale), max(1, int(r.w * scale)), 3))
    for gate in world.gates:
        surface.fill((115, 205, 220), (x0 + int(gate.x * scale), y0 + int(gate.y * scale), 3, int(gate.h * scale)))
    for _, rect in world.block_rects():
        surface.fill((75, 235, 135), (x0 + int(rect.x * scale), y0 + int(rect.y * scale), 2, 2))
    pygame.draw.rect(surface, WHITE, (x0 + int(camera_x * scale), y0, int(SCREEN_W * scale), mh), 1)
    if cursor_tx is not None:
        pygame.draw.circle(surface, YELLOW, (x0 + int(cursor_tx * TILE * scale), y0 + mh // 2), 4)
    if player is not None:
        pygame.draw.circle(surface, (255, 150, 80), (x0 + int(player.x * scale), y0 + int(player.y * scale)), 3)
    pygame.draw.rect(surface, MUTED, (x0, y0, mw, mh), 1)


def draw_hud(surface, stage, phase, selected_type, pieces_left, progress=0.0, elapsed=0.0, player=None, skill_uses=None):
    style = THEME_UI.get(stage.get("theme"), DEFAULT_THEME_UI)
    themed = stage.get("theme") in THEME_UI
    title_font, text_font, small_font, _ = style["fonts"]
    title_color, muted_color, accent_color = style["title"], style["muted"], style["accent"]
    text_color = title_color
    pygame.draw.rect(surface, style["panel"], (0, 0, SCREEN_W, 54))
    if themed:
        pygame.draw.line(surface, style["edge"], (0, 52), (SCREEN_W, 52), 2)
        draw_text(surface, stage["name"], title_font, style["shadow"], 19, 10)
        draw_text(surface, stage["name"], title_font, title_color, 17, 8)
    else:
        draw_text(surface, stage["name"], title_font, title_color, 18, 13)

    phase_label = "블록 배치 단계" if phase == "build" else "플레이 단계"
    draw_text(surface, phase_label, text_font, accent_color, 300, 18)
    if phase == "build":
        names = {"normal": "일반", "climb": "벽타기", "bounce": "튕김", "glass": "투명", "jump": "점프"}
        draw_text(surface, f"선택 블록: {names.get(selected_type, '일반')}  |  남은 구조물: {pieces_left}",
                  text_font, text_color, 500, 18)
        draw_text(surface, "WASD/방향키 이동 · Space 배치 · R 회전 · BackSpace 되돌리기 · Enter 시작",
                  small_font, muted_color, 18, SCREEN_H - 28)
    else:
        if player:
            draw_text(surface, f"HP {player.hp}", small_font, accent_color if stage.get("theme") == "fire" else WHITE, 18, 36)
            held = []
            if player.has_djump:
                held.append("더블점프")
            if player.has_shield:
                held.append("방어막")
            draw_text(surface, "아이템: " + (", ".join(held) if held else "없음"),
                      small_font, muted_color, 110, 36)
        draw_text(surface, "A/D 이동 · Space 점프/벽 상승 · Ctrl 하강 · 반대 방향키로 벽타기 해제 · Q 파괴 · E 생성 · R 재시작",
                  small_font, muted_color, 18, SCREEN_H - 28)
        bar = pygame.Rect(SCREEN_W - 330, 20, 220, 14)
        pygame.draw.rect(surface, style["bar"], bar, border_radius=7)
        if themed:
            pygame.draw.rect(surface, style["outline"], bar, 1, border_radius=7)
        fill = bar.copy()
        fill.width = int(bar.width * clamp(progress, 0, 1))
        pygame.draw.rect(surface, accent_color, fill, border_radius=7)
        draw_text(surface, f"{int(progress * 100)}%  {int(elapsed) // 60}:{int(elapsed) % 60:02d}",
                  small_font, text_color, bar.right + 10, 17)
        if skill_uses:
            active = "  ".join(f"{key.upper()}:{value}" for key, value in skill_uses.items())
            draw_text(surface, active, small_font, accent_color, SCREEN_W - 300, 40)


def draw_end_overlay(surface, won, theme_name=None, clear_time=None, best_time=None,
                     previous_best_time=None, record_improved=False):
    overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
    overlay.fill((5, 8, 18, 190))
    surface.blit(overlay, (0, 0))
    style = THEME_UI.get(theme_name, DEFAULT_THEME_UI)
    themed = theme_name in THEME_UI
    accent = style["accent"] if themed else (116, 231, 183)
    border = style["border"]

    if not won:
        title_font = style["fonts"][3]
        if themed:
            draw_text(surface, "GAME OVER", title_font, style["shadow"],
                      SCREEN_W // 2 + 2, SCREEN_H // 2 - 33, True)
        draw_text(surface, "GAME OVER", title_font, style["failure"],
                  SCREEN_W // 2, SCREEN_H // 2 - 35, True)
        draw_text(surface, "R: 다시 시도  |  Esc: 종료",
                  style.get("body", style["fonts"][1]),
                  WHITE, SCREEN_W // 2, SCREEN_H // 2 + 28, True)
        return

    panel = pygame.Rect(175, 88, 770, 550)
    draw_framed_rect(surface, panel, (11, 17, 33), border, 14)

    badge = pygame.Rect(SCREEN_W // 2 - 25, 112, 50, 50)
    draw_framed_rect(surface, badge, (20, 27, 47), border, 8)
    cx, cy = badge.center
    pygame.draw.polygon(surface, accent,
                        [(cx - 8, cy - 11), (cx + 8, cy - 11), (cx + 6, cy + 1),
                         (cx + 3, cy + 6), (cx - 3, cy + 6), (cx - 6, cy + 1)])
    pygame.draw.lines(surface, accent, False, [(cx - 8, cy - 8), (cx - 15, cy - 8),
                                               (cx - 14, cy), (cx - 6, cy + 1)], 2)
    pygame.draw.lines(surface, accent, False, [(cx + 8, cy - 8), (cx + 15, cy - 8),
                                               (cx + 14, cy), (cx + 6, cy + 1)], 2)
    pygame.draw.line(surface, accent, (cx, cy + 6), (cx, cy + 12), 2)
    pygame.draw.line(surface, accent, (cx - 7, cy + 13), (cx + 7, cy + 13), 2)

    title_font = style["fonts"][3]
    body_font = style.get("body", style["fonts"][1])
    small_font = style["fonts"][2]
    title = "GAME CLEAR"
    if themed:
        draw_text(surface, title, title_font, style["shadow"], SCREEN_W // 2 + 2, 215, True)
    draw_text(surface, title, title_font, accent, SCREEN_W // 2, 213, True)
    draw_text(surface, "탈출 성공! 이번 기록과 최고 기록을 비교해보세요.",
              body_font, MUTED, SCREEN_W // 2, 263, True)

    card = pygame.Rect(260, 300, 600, 108)
    draw_framed_rect(surface, card, (18, 23, 43), border, 8)
    pygame.draw.line(surface, border, (card.centerx, card.top + 15),
                     (card.centerx, card.bottom - 15), 1)
    draw_text(surface, "CLEAR TIME", small_font, MUTED, card.left + 20, card.top + 16)
    draw_text(surface, "BEST TIME", small_font, MUTED, card.centerx + 20, card.top + 16)
    current_display = format_clear_time(clear_time or 0.0)
    best_display = format_clear_time(best_time) if best_time is not None else "--:--.--"
    draw_text(surface, current_display, TIME_DISPLAY_FONT, WHITE, card.left + 20, card.top + 42)
    draw_text(surface, best_display, TIME_DISPLAY_FONT, accent, card.centerx + 20, card.top + 42)

    if previous_best_time is None:
        status = "첫 클리어 기록을 저장했습니다!"
    elif record_improved:
        status = f"최고 기록 갱신! {previous_best_time - (clear_time or 0.0):.2f}초 단축"
    elif clear_time == previous_best_time:
        status = "기존 최고 기록과 같습니다."
    else:
        status = f"최고 기록까지 {((clear_time or 0.0) - previous_best_time):.2f}초 남았습니다."
    status_rect = pygame.Rect(280, 426, 560, 38)
    draw_framed_rect(surface, status_rect,
                     (20, 45, 39) if record_improved else (27, 31, 48),
                     border if record_improved else (65, 76, 97), 5)
    status_color = accent if record_improved else (208, 216, 231)
    draw_text(surface, status, small_font, status_color, status_rect.centerx, status_rect.centery, True)

    retry = pygame.Rect(330, 510, 220, 48)
    exit_button = pygame.Rect(570, 510, 220, 48)
    draw_framed_rect(surface, retry, (29, 37, 58), border, 5)
    draw_framed_rect(surface, exit_button, (29, 37, 58), (65, 76, 97), 5)
    draw_text(surface, "R   다시 도전", small_font, WHITE, retry.centerx, retry.centery, True)
    draw_text(surface, "ESC   종료", small_font, MUTED, exit_button.centerx, exit_button.centery, True)


# ---------------------------------------------------------------------------

# Integrated game controller
# ---------------------------------------------------------------------------

SKILL_INFO = {
    "passive_jump": {"name": "더블점프", "desc": "점프력이 조금 낮아지고 공중 점프 1회 추가"},
    "destroy": {"name": "블록 파괴", "desc": "가까운 블록 한 칸을 파괴 (Q, 2회)"},
    "create": {"name": "블록 생성", "desc": "캐릭터 아래에 블록 한 칸 생성 (E, 2회)"},
}


# ---------------------------------------------------------------------------
# Game systems
# ---------------------------------------------------------------------------
# 게임 진행, 스킬, 입력, 화면 배치, 갱신, 렌더링, 루프를 분리한다.
# Game은 이 시스템들을 조합하고 공통 상태를 초기화하는 역할만 맡는다.

class GameStageSystem:
    """스테이지 진입, 설치 순서, 플레이 시작과 재시작을 관리한다."""

    def load_stage(self, index):
        self.selected_stage = index
        self.reset_stage_timer()
        self.world = World(STAGES[index])
        self.player = Player(2 * TILE, self.stage_start_y(index) * TILE)
        self.camera_x = 0.0
        self.phase = "build"
        self.build_queue = build_queue_for(index)
        self.queue_pos = 0
        self.pieces_left = len(self.build_queue)
        self.apply_queue_piece()
        self.placed_count = 0
        self.build_cursor_tx = 8
        self.build_cursor_ty = GROUND_ROW - 5
        self.build_move_timer = 0.0
        self.clear_time = None
        self.previous_best_time = None
        self.record_improved = False
        self.selected_skills = []
        self.skill_uses = {}

    def reset_stage_timer(self):
        self.elapsed = 0.0
        self.stage_elapsed_by_map[self.selected_stage] = 0.0

    def advance_stage_timer(self, dt):
        self.elapsed = self.stage_elapsed_by_map[self.selected_stage] + dt
        self.stage_elapsed_by_map[self.selected_stage] = self.elapsed

    def record_stage_clear(self):
        self.clear_time = round(
            max(0.0, self.stage_elapsed_by_map[self.selected_stage]), 2
        )
        stage_key = str(self.selected_stage)
        self.previous_best_time, self.record_improved = update_best_time(
            self.best_times, stage_key, self.clear_time
        )
        if self.record_improved:
            save_best_times(BEST_TIMES_PATH, self.best_times)


    def apply_queue_piece(self):
        """현재 순서의 블록 모양·종류를 적용 (순서가 끝났으면 그대로 둠)"""
        if self.queue_pos < len(self.build_queue):
            self.shape, self.selected_type = self.build_queue[self.queue_pos]


    def stage_start_y(self, index):
        return STAGES[index].get("start_y", GROUND_ROW - 3)


    def current_cells_at(self, tx, ty):
        return [(tx + dx, ty + dy) for dx, dy in self.shape]


    def nudge_cursor(self, dx, dy):
        self.build_cursor_tx = max(1, min(self.world.length - 5, self.build_cursor_tx + dx))
        self.build_cursor_ty = max(2, min(GROUND_ROW - 1, self.build_cursor_ty + dy))


    def confirm_skills(self):
        if len(self.selected_skills) > 1:
            self.selected_skills = self.selected_skills[:1]
        self.skill_uses = {key: 2 for key in self.selected_skills if key in ("destroy", "create")}
        self.player.set_passive_jump("passive_jump" in self.selected_skills)
        self.phase = "build"
        if self.pieces_left <= 0:
            self.start_play()


    def start_play(self):
        self.reset_stage_timer()
        self.phase = "play"
        self.player.respawn(self.stage_start_y(self.selected_stage) * TILE)
        self.player.set_passive_jump("passive_jump" in self.selected_skills)
        self.stage_start_time = pygame.time.get_ticks() / 1000.0
        self.world.next_falling_spawn = self.stage_start_time + 2.5


    def restart_stage(self):
        saved_skills = list(self.selected_skills)
        self.load_stage(self.selected_stage)
        self.selected_skills = saved_skills
        self.confirm_skills()


class GameSkillSystem:
    """플레이어 스킬 선택과 사용 효과를 처리한다."""

    def use_destroy(self):
        if "destroy" not in self.selected_skills or self.skill_uses.get("destroy", 0) <= 0:
            return
        p = self.player
        block_cells = {
            cell for structure in self.world.structures if not structure.breaking_at
            for cell in structure.cells
        }
        target = p.head_cell if p.head_timer > 0 and p.head_cell in block_cells else None
        px, py = p.center
        if target is None:
            for side in (p.wall_side, -1, 1):
                if side == 0:
                    continue
                probe_x = p.rect.left - 2 if side < 0 else p.rect.right + 2
                col = int(probe_x // TILE)
                row0, row1 = p.rect.top // TILE, (p.rect.bottom - 1) // TILE
                adjacent = [(col, row) for row in range(row0, row1 + 1) if (col, row) in block_cells]
                if adjacent:
                    target = min(adjacent, key=lambda c: abs((c[1] + .5) * TILE - py))
                    break
        if target is None:
            candidates = [
                cell for cell in block_cells
                if math.hypot((cell[0] + .5) * TILE - px, (cell[1] + .5) * TILE - py) <= 6 * TILE
            ]
            if not candidates:
                return
            target = min(candidates, key=lambda c: math.hypot((c[0] + .5) * TILE - px, (c[1] + .5) * TILE - py))
        for structure in list(self.world.structures):
            if target in structure.cells:
                structure.cells.remove(target)
                if not structure.cells:
                    self.world.structures.remove(structure)
                self.skill_uses["destroy"] -= 1
                p.head_cell = None
                return


    def use_create(self):
        if "create" not in self.selected_skills or self.skill_uses.get("create", 0) <= 0:
            return
        p = self.player
        tx = int((p.x + p.w / 2) // TILE)
        ty = int((p.y + p.h + 1) // TILE)
        if self.world.can_place([(tx, ty)]):
            self.world.add_structure([(tx, ty)], "normal")
            self.skill_uses["create"] -= 1


class GameInputSystem:
    """마우스와 키보드 입력을 현재 게임 단계에 맞게 해석한다."""

    def handle_event(self, event):
        if event.type == pygame.QUIT:
            self.running = False
            return
        
        if event.type != pygame.KEYDOWN:
            return

        if event.key == pygame.K_ESCAPE:
            if self.phase == "win":
                self.return_to_map_select = True
            self.running = False
            return

        if self.phase == "build":
            if event.key == pygame.K_RETURN:
                self.start_play()
            elif event.key == pygame.K_SPACE and self.pieces_left > 0:
                cells = self.current_cells_at(self.build_cursor_tx, self.build_cursor_ty)
                if self.world.add_structure(cells, self.selected_type):
                    self.pieces_left -= 1
                    self.placed_count += 1
                    self.queue_pos += 1
                    self.apply_queue_piece()
                    if self.pieces_left <= 0:
                        self.start_play()
            elif event.key == pygame.K_r:
                self.shape = rotate_shape(self.shape)
            elif event.key == pygame.K_BACKSPACE:
                if self.world.structures:
                    self.world.remove_last_structure()
                    self.pieces_left += 1
                    self.placed_count = max(0, self.placed_count - 1)
                    self.queue_pos = max(0, self.queue_pos - 1)
                    self.apply_queue_piece()
            elif event.key in (pygame.K_a, pygame.K_LEFT, pygame.K_d, pygame.K_RIGHT,
                               pygame.K_w, pygame.K_UP, pygame.K_s, pygame.K_DOWN):
                dx = int(event.key in (pygame.K_d, pygame.K_RIGHT)) - int(event.key in (pygame.K_a, pygame.K_LEFT))
                dy = int(event.key in (pygame.K_s, pygame.K_DOWN)) - int(event.key in (pygame.K_w, pygame.K_UP))
                self.nudge_cursor(dx, dy)
                self.build_move_timer = CURSOR_FIRST_DELAY
            return

        if self.phase in ("play", "dead", "win"):
            if event.key == pygame.K_r:
                self.restart_stage()
            elif self.phase == "play":
                if event.key == pygame.K_SPACE:
                    if self.player.wall_mode:
                        return
                    self.player.jump()
                elif event.key in (pygame.K_a, pygame.K_LEFT):
                    self.player.toggle_wall_climb(self.world, -1)
                elif event.key in (pygame.K_d, pygame.K_RIGHT):
                    self.player.toggle_wall_climb(self.world, 1)
                elif event.key == pygame.K_q:
                    self.use_destroy()
                elif event.key == pygame.K_e:
                    self.use_create()


class GameUpdateSystem:
    """프레임 단위의 게임 상태 갱신을 담당한다."""

    def update(self, dt, now):
        if self.phase == "build":
            keys = pygame.key.get_pressed()
            move_x = int(keys[pygame.K_d] or keys[pygame.K_RIGHT]) - int(keys[pygame.K_a] or keys[pygame.K_LEFT])
            move_y = int(keys[pygame.K_s] or keys[pygame.K_DOWN]) - int(keys[pygame.K_w] or keys[pygame.K_UP])
            if move_x or move_y:
                self.build_move_timer -= dt
                while self.build_move_timer <= 0:
                    self.nudge_cursor(move_x, move_y)
                    self.build_move_timer += CURSOR_REPEAT
            else:
                self.build_move_timer = 0.0
            cursor_screen_x = self.build_cursor_tx * TILE - self.camera_x
            if cursor_screen_x < 150:
                self.camera_x = max(0, self.build_cursor_tx * TILE - 150)
            elif cursor_screen_x > SCREEN_W - 150:
                self.camera_x = min(self.world.length * TILE - SCREEN_W,
                                    self.build_cursor_tx * TILE - (SCREEN_W - 150))
        elif self.phase == "play":
            keys = pygame.key.get_pressed()
            self.world.update_falling_blocks(dt, self.player.x, now, self.elapsed)
            self.world.update_dynamic(self.player.x, now)
            self.player.update(dt, keys, self.world, now)
            if not self.player.dead and not self.player.won:
                self.advance_stage_timer(dt)
            self.world.update_structures(dt, self.player.rect, now)
            target = self.player.x - SCREEN_W * 0.36
            self.camera_x += (target - self.camera_x) * min(1, dt * 7)
            self.camera_x = clamp(self.camera_x, 0, self.world.length * TILE - SCREEN_W)
            if self.player.dead:
                self.phase = "dead"
            elif self.player.won:
                self.phase = "win"
                self.record_stage_clear()


class GameRenderSystem:
    """게임의 각 화면을 그리는 진입점을 제공한다."""
    def draw(self, now):
        stage = STAGES[self.selected_stage]
        if self.phase == "build":
            cells = self.current_cells_at(self.build_cursor_tx, self.build_cursor_ty)
            preview = (cells, self.pieces_left > 0 and self.world.can_place(cells), self.selected_type)
            draw_world(self.screen, self.world, self.camera_x, now, preview)
            draw_hud(self.screen, stage, "build", self.selected_type, self.pieces_left)
            draw_minimap(self.screen, self.world, self.camera_x, cursor_tx=self.build_cursor_tx)
        else:
            draw_world(self.screen, self.world, self.camera_x, now)
            draw_player(self.screen, self.player, self.camera_x, now)
            progress = (1.0
                         if self.phase == "win"
                         else self.player.x / (self.world.stage["goal"] * TILE))
            progress = clamp(progress, 0.0, 1.0)
            draw_hud(self.screen, stage, "play", self.selected_type, self.pieces_left,
                     progress, self.elapsed, self.player, self.skill_uses)
            draw_minimap(self.screen, self.world, self.camera_x, player=self.player)
            if self.phase == "dead":
                draw_end_overlay(self.screen, False, stage["theme"])
            elif self.phase == "win":
                draw_end_overlay(
                    self.screen,
                    True,
                    stage["theme"],
                    clear_time=self.clear_time,
                    best_time=self.best_times.get(str(self.selected_stage)),
                    previous_best_time=self.previous_best_time,
                    record_improved=self.record_improved,
                )


class GameLoopSystem:
    """메인 이벤트 루프와 종료 처리를 담당한다."""

    def run(self):
        self.running = True
        while self.running:
            dt = min(clock.tick(FPS) / 1000.0, 0.033)
            now = pygame.time.get_ticks() / 1000.0
            for event in pygame.event.get():
                self.handle_event(event)
            self.update(dt, now)
            self.draw(now)
            pygame.display.flip()
        if self.return_to_map_select:
            pygame.display.quit()
        else:
            pygame.quit()


class Game(GameStageSystem, GameSkillSystem, GameInputSystem, GameUpdateSystem, GameRenderSystem, GameLoopSystem):
    """게임 시스템들을 조합하고 실행 상태를 보유한다."""

    def __init__(self):
        self.screen = screen
        self.best_times = load_best_times(BEST_TIMES_PATH)
        self.selected_stage = 0
        self.phase = "build"
        self.world = None
        self.player = None
        self.camera_x = 0.0
        self.selected_type = "normal"
        self.shape = random.choice(SHAPES)
        self.pieces_left = PIECES
        self.placed_count = 0
        self.stage_start_time = 0.0
        self.build_cursor_tx = 8
        self.build_cursor_ty = GROUND_ROW - 5
        self.build_move_timer = 0.0
        self.elapsed = 0.0
        self.stage_elapsed_by_map = {}
        self.clear_time = None
        self.previous_best_time = None
        self.record_improved = False
        self.return_to_map_select = False
        self.selected_skills = []
        self.skill_uses = {}
# AI(chat GPT, 클로드) 생성 끝
        
#수작업

main_root = tk.Tk() #창 생성
main_root.title("Blockbound")
main_root.geometry("1120x720")
main_root.resizable(False, False)
main_root.configure(bg="#080C18")

menu_state = 1
selected_map = None
selected_skill = None
selected_difficulty = None
launch_game_requested = False

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BEST_TIMES_PATH = os.path.join(
    os.getenv("LOCALAPPDATA") or os.getenv("APPDATA") or BASE_DIR,
    "Blockbound",
    "best_times.json",
)
PLAYER_BALL_IMAGE = pygame.image.load(os.path.join(BASE_DIR, "images", "player_ball.png"))
SKILLS_BALL_IMAGE = pygame.image.load(os.path.join(BASE_DIR, "images", "skills_ball.png"))
PLAYER_BALL_CACHE = {}
SKILL_BALL_CACHE = {}
logo_path = os.path.join(BASE_DIR, "images", "logo.png")
background_path = os.path.join(BASE_DIR, "images", "background.png")
start_path = os.path.join(BASE_DIR, "images", "GAME START.png")
exit_path = os.path.join(BASE_DIR, "images", "EXIT.png")
map_background_path = os.path.join(BASE_DIR, "images", "neon.png")
select_path = os.path.join(BASE_DIR, "images", "선택.png")
skill_card_paths = [
    os.path.join(BASE_DIR, "images", filename)
    for filename in ("더블 점프.png", "블록 파괴.png", "블록 설치.png")
]
stage_card_paths = [
    os.path.join(BASE_DIR, "images", filename)
    for filename in (
        "화염의 성채.png",
        "마법의 숲.png",
        "심해의 유적.png",
        "하늘섬의 폐허.png",
        "거인의 장난감 방.png",
        "우주 정거장.png",
    )
]
stage_card_positions = ((32, 184), (382, 184), (732, 184),
                        (32, 377), (382, 377), (732, 377))
select_image_position = (782, 610)
stage_selection_colors = (
    "#FF638D",
    "#55FFB2",
    "#54B9FF",
    "#52EAF5",
    "#F477E8",
    "#A9A2FF",
)
skill_card_positions = ((30, 151), (390, 151), (750, 151))
skill_card_size = (340, 284)
skill_confirm_position = (778, 574)
BACK_BUTTON_RECT = (966, 30, 1090, 68)
BLOCK_GUIDE_ROWS = (
    ("normal", "일반", "특성 없음"),
    ("climb", "벽타기", "옆면을 잡고 오르기"),
    ("bounce", "튕김", "접촉 시 반동"),
    ("glass", "유리", "닿으면 깨짐"),
    ("jump", "점프", "밟으면 도약"),
)
SKILL_IDS = ("passive_jump", "destroy", "create")
SKILL_NAMES = ("더블 점프", "블록 파괴", "블록 설치")
skill_selection_colors = ("#62F1FF", "#F17CEB", "#65F3A3")
DIFFICULTY_NAMES = ("쉬움", "보통", "어려움")
DIFFICULTY_DESCRIPTIONS = (
    "넉넉한 아이템으로 가볍게 시작",
    "균형 잡힌 아이템과 맵 크기",
    "적은 아이템, 넓은 맵의 도전",
)
difficulty_colors = ("#65E5A0", "#FFC64F", "#FF5478")
difficulty_outline_colors = ("#28543F", "#705729", "#65283A")
difficulty_card_backgrounds = (
    ("#0C211B", "#151A29"),
    ("#282116", "#191622"),
    ("#26111C", "#171421"),
)
difficulty_selected_backgrounds = (
    ("#183B2B", "#18243A"),
    ("#65502C", "#30243B"),
    ("#4E1E31", "#26162E"),
)


def photo_from_surface(surface):
    image_buffer = io.BytesIO()
    pygame.image.save(surface, image_buffer, "menu-image.png")
    image_data = base64.b64encode(image_buffer.getvalue()).decode("ascii")
    return tk.PhotoImage(data=image_data, format="png")


def load_scaled_image(path, size):
    surface = pygame.image.load(path)
    surface = pygame.transform.smoothscale(surface, size)
    return photo_from_surface(surface)


def load_unselected_jump_card(path, texture_path, size):
    surface = pygame.image.load(path)
    texture = pygame.image.load(texture_path)
    edge_mask = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    edge_mask.fill((255, 255, 255, 255))
    width, height = surface.get_size()
    dim = (85, 85, 85, 255)
    pygame.draw.rect(edge_mask, dim, (0, 0, width, 22))
    pygame.draw.rect(edge_mask, dim, (0, height - 22, width, 22))
    pygame.draw.rect(edge_mask, dim, (0, 0, 22, height))
    pygame.draw.rect(edge_mask, dim, (width - 22, 0, 22, height))
    surface.blit(edge_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    for x in range(280, 384):
        for y in range(32, 62):
            source = texture.get_at((x, y))
            base_sample = surface.get_at((x, y + 36))
            texture_sample = texture.get_at((x, y + 36))
            color = tuple(
                max(0, min(255, source[channel] + base_sample[channel] - texture_sample[channel]))
                for channel in range(3)
            )
            surface.set_at((x, y), (*color, source.a))
    surface = pygame.transform.smoothscale(surface, size)
    return photo_from_surface(surface)


def draw_gradient_rectangle(x, y, width, height, start_color, end_color):
    start = tuple(int(start_color[i:i + 2], 16) for i in (1, 3, 5))
    end = tuple(int(end_color[i:i + 2], 16) for i in (1, 3, 5))
    steps = 96
    for step in range(steps):
        ratio = step / (steps - 1)
        color = tuple(
            round(start[channel] * (1 - ratio) + end[channel] * ratio)
            for channel in range(3)
        )
        fill = "#{:02X}{:02X}{:02X}".format(*color)
        left = x + width * step / steps
        right = x + width * (step + 1) / steps + 1
        menu_canvas.create_rectangle(
            left, y, right, y + height, fill=fill, outline="",
        )


def color_hex_to_rgb(color):
    return tuple(int(color[index:index + 2], 16) for index in (1, 3, 5))


logo_image = load_scaled_image(logo_path, (840, 194))
background_image = tk.PhotoImage(file=background_path)
start_image = load_scaled_image(start_path, (440, 129))
exit_image = load_scaled_image(exit_path, (420, 108))
map_background_image = tk.PhotoImage(file=map_background_path)
select_image = load_scaled_image(select_path, (322, 93))
select_image_size = (select_image.width(), select_image.height())
stage_card_images = [
    load_scaled_image(path, (366, 182))
    for path in stage_card_paths
]
skill_card_images = [
    load_scaled_image(path, skill_card_size)
    for path in skill_card_paths
]
unselected_jump_card_image = load_unselected_jump_card(
    skill_card_paths[0], skill_card_paths[1], skill_card_size,
)
skill_icon_images = [
    photo_from_surface(
        get_skill_ball_sprite(kind, color_hex_to_rgb(color), (64, 64))
    )
    for kind, color in zip(SKILL_IDS, skill_selection_colors)
]

menu_canvas = tk.Canvas(
    main_root,
    width=1120,
    height=720,
    highlightthickness=0,
    bd=0,
)


def draw_menu_background():
    menu_canvas.delete("all")
    menu_canvas.configure(bg="#080C18")
    menu_canvas.create_image(560, 360, image=background_image)
    menu_canvas.create_rectangle(0, 0, 1119, 719, outline="#B7C5D8", width=5)


def draw_back_button():
    left, top, right, bottom = BACK_BUTTON_RECT
    accent = "#62F1FF"
    menu_canvas.create_rectangle(
        left, top, right, bottom, fill="#111A2D", outline="#263552", width=1,
    )
    menu_canvas.create_line(
        left + 18, top + 19, left + 10, top + 19,
        left + 16, top + 13, fill=accent, width=2,
    )
    menu_canvas.create_line(
        left + 10, top + 19, left + 16, top + 25,
        fill=accent, width=2,
    )
    menu_canvas.create_text(
        left + 66, (top + bottom) // 2, text="뒤로가기",
        fill="#E6F3FF", font=("Malgun Gothic", 10, "bold"),
    )


def draw_block_guide():
    left, top, right, bottom = (676, 23, 1098, 162)
    menu_canvas.create_rectangle(
        left, top, right, bottom, fill="#0B1221", outline="#263552", width=1,
    )
    menu_canvas.create_text(
        left + 15, top + 14, anchor="w", text="블록 기능 안내",
        fill="#B5C9E6", font=("Malgun Gothic", 9, "bold"),
    )
    for index, (block_type, name, description) in enumerate(BLOCK_GUIDE_ROWS):
        y = top + 43 + index * 18
        red, green, blue = BLOCK_TYPE_COLORS[block_type]
        color = f"#{red:02X}{green:02X}{blue:02X}"
        menu_canvas.create_rectangle(
            left + 15, y - 5, left + 28, y + 7,
            fill=color, outline="#D5E4F5", width=1,
        )
        menu_canvas.create_text(
            left + 38, y, anchor="w", text=name,
            fill="#E6F0FF", font=("Malgun Gothic", 8, "bold"),
        )
        menu_canvas.create_text(
            left + 105, y, anchor="w", text=description,
            fill="#AEBBD0", font=("Malgun Gothic", 8),
        )
    draw_back_button()


def handle_back_click(event):
    left, top, right, bottom = BACK_BUTTON_RECT
    if left <= event.x <= right and top <= event.y <= bottom:
        back()
        return True
    return False


def draw_stage_select():
    menu_canvas.delete("all")
    menu_canvas.configure(bg="#070A18")
    menu_canvas.create_image(560, 360, image=map_background_image)

    menu_canvas.create_rectangle(5, 5, 1115, 715, outline="#263552", width=1)

    menu_canvas.create_text(
        50, 82, anchor="nw", text="맵을 선택하세요",
        fill="#F2F4FF", font=("Malgun Gothic", 30, "bold"),
    )
    menu_canvas.create_text(
        52, 155, anchor="nw", text="여섯 개의 맵 중 도전할 곳을 고르세요.",
        fill="#ADB3CA", font=("Malgun Gothic", 10),
    )
    draw_block_guide()

    for index, (x, y) in enumerate(stage_card_positions):
        menu_canvas.create_image(
            x, y, anchor="nw", image=stage_card_images[index],
            tags=(f"stage_card_{index}", "stage_card"),
        )
        if index == 0:
            menu_canvas.create_rectangle(
                x + 90, y + 29, x + 176, y + 54,
                fill="#2F1129", outline="",
            )
        if selected_map == index:
            accent = stage_selection_colors[index]
            menu_canvas.create_rectangle(
                x + 14, y + 16, x + 352, y + 165,
                outline=accent, width=3,
            )
            menu_canvas.create_line(
                x + 18, y + 18, x + 88, y + 18,
                fill=accent, width=3,
            )

    menu_canvas.create_line(50, 602, 1080, 602, fill="#40305C", width=1)
    if selected_map is None:
        menu_canvas.create_text(
            50, 644, anchor="w", text="맵을 선택하세요",
            fill="#ADB3CA", font=("Malgun Gothic", 12),
        )
    else:
        accent = stage_selection_colors[selected_map]
        menu_canvas.create_oval(
            50, 635, 69, 654, outline=accent, width=2,
        )
        menu_canvas.create_line(
            55, 644, 59, 648, 64, 640, fill=accent, width=2,
        )
        menu_canvas.create_text(
            80, 644, anchor="w", text=f"{selected_map + 1:02d}",
            fill=accent, font=("Malgun Gothic", 12, "bold"),
        )
        menu_canvas.create_text(
            108, 644, anchor="w", text=f"/  {STAGES[selected_map]['name']}",
            fill="#E6D8F4", font=("Malgun Gothic", 12, "bold"),
        )
    menu_canvas.create_image(
        *select_image_position, anchor="nw", image=select_image, tags=("confirm",),
    )


def handle_stage_select_click(event):
    if menu_state != 2:
        return
    if handle_back_click(event):
        return
    x, y = event.x, event.y
    select_x, select_y = select_image_position
    select_w, select_h = select_image_size
    if select_x <= x <= select_x + select_w and select_y <= y <= select_y + select_h:
        press_OK()
        return
    for index, (card_x, card_y) in enumerate(stage_card_positions):
        if card_x + 14 <= x <= card_x + 352 and card_y + 16 <= y <= card_y + 165:
            set_selected_map(index)
            return


def set_selected_map(index):
    global selected_map
    selected_map = index
    if menu_state == 2:
        draw_stage_select()


def draw_skill_select():
    menu_canvas.delete("all")
    menu_canvas.configure(bg="#070A18")
    menu_canvas.create_image(560, 360, image=map_background_image)
    menu_canvas.create_text(
        40, 48, anchor="nw", text="스킬을 선택하세요",
        fill="#F2F1FF", font=("Malgun Gothic", 34, "bold"),
    )
    menu_canvas.create_text(
        42, 109, anchor="nw", text="선택한 스킬로 스테이지에 도전하세요.",
        fill="#B5B1C9", font=("Malgun Gothic", 11),
    )
    draw_back_button()

    for index, (x, y) in enumerate(skill_card_positions):
        image = skill_card_images[index]
        if index == 0:
            image = unselected_jump_card_image
        menu_canvas.create_image(x, y, anchor="nw", image=image)
        menu_canvas.create_image(
            x + 170, y + 106, image=skill_icon_images[index],
        )
        if selected_skill == SKILL_IDS[index]:
            accent = skill_selection_colors[index]
            menu_canvas.create_rectangle(
                x + 228, y + 26, x + 312, y + 52,
                fill=accent, outline="",
            )
            menu_canvas.create_line(
                x + 239, y + 39, x + 244, y + 44, x + 253, y + 34,
                fill="#101426", width=2,
            )
            menu_canvas.create_text(
                x + 282, y + 39, text="선택됨",
                fill="#101426", font=("Malgun Gothic", 9, "bold"),
            )
            menu_canvas.create_rectangle(
                x + 13, y + 13, x + 327, y + 270,
                outline=accent, width=2,
            )

    menu_canvas.create_line(40, 551, 1080, 551, fill="#40305C", width=1)
    if selected_skill is None:
        menu_canvas.create_text(
            40, 616, anchor="w", text="스킬을 선택하세요",
            fill="#D9C9E9", font=("Malgun Gothic", 12, "bold"),
        )
    else:
        selected_index = SKILL_IDS.index(selected_skill)
        skill_name = SKILL_NAMES[selected_index]
        menu_canvas.create_text(
            40, 616, anchor="w",
            text=f"{selected_index + 1:02d}  /  {skill_name}",
            fill=skill_selection_colors[selected_index],
            font=("Malgun Gothic", 12, "bold"),
        )
    menu_canvas.create_image(
        *skill_confirm_position, anchor="nw", image=select_image,
    )


def handle_skill_select_click(event):
    if menu_state != 3:
        return
    if handle_back_click(event):
        return
    x, y = event.x, event.y
    confirm_x, confirm_y = skill_confirm_position
    confirm_w, confirm_h = select_image_size
    if confirm_x <= x <= confirm_x + confirm_w and confirm_y <= y <= confirm_y + confirm_h:
        press_OK()
        return
    for index, (card_x, card_y) in enumerate(skill_card_positions):
        if card_x <= x <= card_x + skill_card_size[0] and card_y <= y <= card_y + skill_card_size[1]:
            toggle_skill(SKILL_IDS[index])
            return


def draw_difficulty_select():
    menu_canvas.delete("all")
    menu_canvas.configure(bg="#070A18")
    menu_canvas.create_image(560, 360, image=map_background_image)
    menu_canvas.create_text(
        40, 48, anchor="nw", text="난이도를 선택하세요",
        fill="#F2F1FF", font=("Malgun Gothic", 34, "bold"),
    )
    menu_canvas.create_text(
        42, 109, anchor="nw", text="선택한 난이도로 스테이지에 도전하세요.",
        fill="#B5B1C9", font=("Malgun Gothic", 11),
    )
    draw_back_button()

    for index, (x, y) in enumerate(skill_card_positions):
        accent = difficulty_colors[index]
        selected = selected_difficulty == index + 1
        background_start, background_end = (
            difficulty_selected_backgrounds[index]
            if selected else difficulty_card_backgrounds[index]
        )
        draw_gradient_rectangle(
            x, y, skill_card_size[0], skill_card_size[1],
            background_start, background_end,
        )
        outline = accent if selected else difficulty_outline_colors[index]
        menu_canvas.create_rectangle(
            x, y, x + skill_card_size[0], y + skill_card_size[1],
            outline=outline, width=2 if selected else 1,
        )
        menu_canvas.create_text(
            x + 17, y + 17, anchor="nw", text=f"{index + 1:02d}",
            fill=accent, font=("Malgun Gothic", 9, "bold"),
        )

        center_x, center_y = x + 170, y + 110
        for side, inset in ((138, 1), (110, 0), (82, 0)):
            menu_canvas.create_rectangle(
                center_x - side // 2, center_y - side // 2,
                center_x + side // 2, center_y + side // 2,
                outline=accent if selected else difficulty_outline_colors[index],
                width=inset + 1,
            )
        menu_canvas.create_rectangle(
            center_x - 34, center_y - 34, center_x + 34, center_y + 34,
            fill="#0A101C", outline=accent, width=2,
        )
        bar_x = center_x - 15
        for bar_index, bar_height in enumerate((7, 13, 21)):
            left = bar_x + bar_index * 10
            menu_canvas.create_rectangle(
                left, center_y + 14 - bar_height,
                left + 6, center_y + 14,
                fill=accent, outline="",
            )

        menu_canvas.create_text(
            center_x, y + 212, text=DIFFICULTY_NAMES[index],
            fill="#F4F2FA", font=("Malgun Gothic", 21, "bold"),
        )
        menu_canvas.create_text(
            center_x, y + 249, text=DIFFICULTY_DESCRIPTIONS[index],
            fill="#C5C0D0", font=("Malgun Gothic", 9),
        )
        if selected:
            menu_canvas.create_rectangle(
                x + 244, y, x + 320, y + 25,
                fill=accent, outline="",
            )
            menu_canvas.create_line(
                x + 252, y + 12, x + 256, y + 16, x + 263, y + 8,
                fill="#101426", width=2,
            )
            menu_canvas.create_text(
                x + 287, y + 12, text="선택됨",
                fill="#101426", font=("Malgun Gothic", 8, "bold"),
            )

    menu_canvas.create_line(40, 551, 1080, 551, fill="#40305C", width=1)
    if selected_difficulty is None:
        menu_canvas.create_text(
            40, 616, anchor="w", text="난이도를 선택하세요",
            fill="#D9C9E9", font=("Malgun Gothic", 12, "bold"),
        )
    else:
        selected_index = selected_difficulty - 1
        menu_canvas.create_text(
            40, 616, anchor="w",
            text=f"{selected_difficulty:02d}  /  {DIFFICULTY_NAMES[selected_index]}",
            fill=difficulty_colors[selected_index],
            font=("Malgun Gothic", 12, "bold"),
        )

    menu_canvas.create_image(
        *skill_confirm_position, anchor="nw", image=select_image,
    )


def handle_difficulty_select_click(event):
    if menu_state != 4:
        return
    if handle_back_click(event):
        return
    x, y = event.x, event.y
    button_x, button_y = skill_confirm_position
    button_width, button_height = select_image_size
    if button_x <= x <= button_x + button_width and button_y <= y <= button_y + button_height:
        press_OK()
        return
    for index, (card_x, card_y) in enumerate(skill_card_positions):
        if card_x <= x <= card_x + skill_card_size[0] and card_y <= y <= card_y + skill_card_size[1]:
            toggle_difficulty(index + 1)
            return


def main_menu(): #메인 메뉴로 이동
    global menu_state
    menu_state = 1
    main_root.bind("<Return>", lambda event: map_choice())
    main_root.bind("<KeyPress-1>", lambda event: map_choice())
    main_root.bind("<KeyPress-2>", lambda event: press_exit())
    main_root.bind("<Escape>", lambda event: press_exit())
    for key in range(3, 7):
        main_root.unbind(f"<KeyPress-{key}>")
    draw_menu_background()
    menu_canvas.place(x=0, y=0)
    menu_canvas.create_image(560, 72, image=logo_image, anchor="n")
    start_button.place(relx=0.5, y=390, anchor="n")
    exit_button.place(relx=0.5, y=508, anchor="n")
    
def map_choice(): #맵 선택으로 이동
    global menu_state, selected_map
    menu_state = 2
    if selected_map is None:
        selected_map = 0
    main_root.bind("<Return>", lambda evnt: press_OK())
    main_root.bind("<Escape>", lambda event: back())
    for key, index in enumerate(range(6), start=1):
        main_root.bind(
            f"<KeyPress-{key}>",
            lambda event, stage_index=index: set_selected_map(stage_index),
        )
    menu_canvas.bind("<Button-1>", handle_stage_select_click)
    start_button.place_forget()
    exit_button.place_forget()
    draw_stage_select()
    menu_canvas.place(x=0, y=0)
    
    
def skill_choice(): #스킬 선택으로 이동
    global menu_state, selected_skill
    menu_state = 3
    if selected_skill is None:
        selected_skill = SKILL_IDS[0]
    main_root.bind("<Return>", lambda evnt: press_OK())
    main_root.bind("<Escape>", lambda event: back())
    for key, skill_id in enumerate(SKILL_IDS, start=1):
        main_root.bind(
            f"<KeyPress-{key}>",
            lambda event, selected_skill_id=skill_id: toggle_skill(selected_skill_id),
        )
    for key in range(len(SKILL_IDS) + 1, 7):
        main_root.unbind(f"<KeyPress-{key}>")
    menu_canvas.bind("<Button-1>", handle_skill_select_click)
    draw_skill_select()
    menu_canvas.place(x=0, y=0)
    
def difficulty_choice(): #난이도 선택으로 이동
    global menu_state, selected_difficulty
    menu_state = 4
    if selected_difficulty is None:
        selected_difficulty = 2
    main_root.bind("<Return>", lambda evnt: press_OK())
    main_root.bind("<Escape>", lambda event: back())
    for key, difficulty in enumerate(range(1, 4), start=1):
        main_root.bind(
            f"<KeyPress-{key}>",
            lambda event, selected_difficulty_value=difficulty: toggle_difficulty(
                selected_difficulty_value
            ),
        )
    menu_canvas.bind("<Button-1>", handle_difficulty_select_click)
    draw_difficulty_select()
    menu_canvas.place(x=0, y=0)


def press_exit(): #메인 메뉴 닫기
    main_root.destroy()
    
def back(): #뒤로가기
    if menu_state == 2:
        main_menu()
    elif menu_state == 3:
        map_choice()
    elif menu_state == 4:
        skill_choice()
        
def toggle_skill(skill_id):
    global selected_skill
    selected_skill = None if selected_skill == skill_id else skill_id
    if menu_state == 3:
        draw_skill_select()


def toggle_difficulty(difficulty):
    global selected_difficulty
    selected_difficulty = None if selected_difficulty == difficulty else difficulty
    if menu_state == 4:
        draw_difficulty_select()

def press_OK():
    global launch_game_requested
    if menu_state == 2 and selected_map != None:
        skill_choice()
    elif menu_state == 3:
        difficulty_choice()
    elif menu_state == 4 and selected_difficulty != None:
        launch_game_requested = True
        main_root.withdraw()
        main_root.quit()

#메뉴 위젯
start_button = tk.Button(
    main_root,
    image=start_image,
    command=map_choice,
    relief="flat",
    borderwidth=0,
    highlightthickness=0,
    background="#080C18",
    activebackground="#080C18",
    cursor="hand2",
)
exit_button = tk.Button(
    main_root,
    image=exit_image,
    command=press_exit,
    relief="flat",
    borderwidth=0,
    highlightthickness=0,
    background="#080C18",
    activebackground="#080C18",
    cursor="hand2",
)

main_menu()
main_root.mainloop()

def main():
    global screen

    pygame.display.init()
    pygame.display.set_caption("Block Escape - Blockbound")
    screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))

    game = Game()
    game.load_stage(selected_map)
    game.selected_skills = [selected_skill] if selected_skill else []
    game.confirm_skills()
    game.run()
    return game.return_to_map_select

if __name__ == "__main__" and launch_game_requested:
    return_to_map_select = main()
    while return_to_map_select:
        selected_map = None
        selected_skill = None
        selected_difficulty = None
        launch_game_requested = False
        main_root.deiconify()
        map_choice()
        main_root.mainloop()
        if not launch_game_requested:
            break
        return_to_map_select = main()