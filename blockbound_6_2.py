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
    1: {  # 1번 화염의 성채
        1: ("I", "glass"),
        2: ("O", "normal"),
        3: ("T", "jump"),
        4: ("T", "jump"),
        5: ("Z", "glass"),
        6: ("N", ),
        7: ("N", ),
        8: ("N", ),
        9: ("N", ),
        10: ("N", ),
    },
    2: {  # 2번 마법의 숲
        1: ("I", "climb"),
        2: ("J", "climb"),
        3: ("L", "climb"),
        4: ("O", "climb"),
        5: ("N", ),
        6: ("N", ),
        7: ("N", ),
        8: ("N", ),
        9: ("N", ),
        10: ("N", ),
    },
    3: {  # 3번 심해의 유적
        1: ("Z", "jump"),
        2: ("S", "bounce"),
        3: ("Z", "jump"),
        4: ("S", "bounce"),
        5: ("L", "glass"),
        6: ("N", ),
        7: ("N", ),
        8: ("N", ),
        9: ("N", ),
        10: ("N", ),
    },
    4: {  # 4번 하늘섬의 폐허
        1: ("J", "glass"),
        2: ("S", "glass"),
        3: ("O", "glass"),
        4: ("I", "bounce"),
        5: ("N", ),
        6: ("N", ),
        7: ("N", ),
        8: ("N", ),
        9: ("N", ),
        10: ("N", ),
    },
    5: {  # 5번 거인의 장난감 방
        1: ("S", "climb"),
        2: ("Z", "bounce"),
        3: ("Z", "bounce"),
        4: ("S", "climb"),
        5: ("N", ),
        6: ("N", ),
        7: ("N", ),
        8: ("N", ),
        9: ("N", ),
        10: ("N", ),
    },
    6: {  # 6번 우주 정거장
        1: ("O", "glass"),
        2: ("L", "glass"),
        3: ("N", ),
        4: ("N", ),
        5: ("N", ),
        6: ("N", ),
        7: ("N", ),
        8: ("N", ),
        9: ("N", ),
        10: ("N", ),
    },
}

clock = pygame.time.Clock()

FONT = pygame.font.SysFont("malgungothic", 22)
SMALL = pygame.font.SysFont("malgungothic", 16)
BIG = pygame.font.SysFont("malgungothic", 48, bold=True)

WHITE = (240, 244, 255)
MUTED = (170, 184, 207)
YELLOW = (245, 196, 75)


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
        "sky": (13, 48, 77), "far": (25, 91, 117), "ground": (42, 75, 91),
        "top": (65, 157, 175), "accent": (111, 220, 220), "hazard": (236, 103, 92)
    },
    "sky": {
        "sky": (91, 151, 203), "far": (140, 190, 220), "ground": (100, 115, 142),
        "top": (177, 195, 216), "accent": (240, 245, 255), "hazard": (225, 111, 105)
    },
    "toy": {
        "sky": (74, 59, 94), "far": (130, 91, 143), "ground": (89, 83, 115),
        "top": (230, 128, 165), "accent": (255, 211, 103), "hazard": (90, 205, 180)
    },
    "space": {
        "sky": (9, 13, 35), "far": (31, 42, 78), "ground": (54, 63, 89),
        "top": (104, 130, 177), "accent": (80, 225, 255), "hazard": (255, 60, 112)
    },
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
    return rect


def clamp(value, low, high):
    return max(low, min(high, value))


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
    slots = BUILD_SLOTS.get(stage_no, {})
    queue = []
    for slot in sorted(slots):
        if not 1 <= slot <= SLOTS_PER_STAGE:
            raise ValueError(f"BUILD_SLOTS {stage_no}번 맵: 슬롯 번호는 1~{SLOTS_PER_STAGE}만 가능 (입력: {slot})")
        entry = slots[slot]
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

        self._place_default_items()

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

    def _place_default_items(self):
        for index, ratio in enumerate((0.34, 0.68)):
            tx = clamp(int(self.length * ratio), 4, self.length - 5)
            candidates = sorted(
                (ty for (x, ty), kind in self.grid.items() if x == tx and kind in ("ground", "platform")),
                reverse=True,
            )
            if not candidates:
                nearby = [
                    (abs(x - tx), ty) for (x, ty), kind in self.grid.items()
                    if abs(x - tx) <= 5 and kind in ("ground", "platform")
                ]
                if nearby:
                    _, support_y = min(nearby)
                else:
                    continue
            else:
                support_y = min(candidates)
            kind = "djump" if index == 0 else "shield"
            self.items.append({
                "kind": kind,
                "rect": pygame.Rect(tx * TILE + 2, support_y * TILE - 14, 12, 12),
                "taken": False,
            })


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
        elif kind == "shield":
            if self.has_shield:
                return False
            self.has_shield = True
        return True

    def set_passive_jump(self, enabled):
        self.jump_mult = math.sqrt(0.7) if enabled else 1.0
        self.jumps_left_max = 2 if enabled else 1
        self.jumps_left = self.jumps_left_max

    def hurt(self, now):
        if now < self.invulnerable_until:
            return
        if self.has_shield:
            self.has_shield = False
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
            self.has_djump = False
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
                    self.has_shield = False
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

def draw_background(surface, camera_x, theme):
    surface.fill(theme["sky"])
    offset = int(camera_x * 0.22) % 420
    for i in range(-1, 5):
        x = i * 420 - offset
        pygame.draw.circle(surface, theme["far"], (x + 90, 330), 115)
        pygame.draw.circle(surface, theme["far"], (x + 230, 350), 145)
        pygame.draw.rect(surface, theme["far"], (x, 350, 420, 250))
    for i in range(35):
        x = (i * 137 - int(camera_x * 0.08)) % SCREEN_W
        y = 35 + (i * 71) % 245
        r = 1 + (i % 3 == 0)
        pygame.draw.circle(surface, theme["accent"], (x, y), r)


def draw_world(surface, world, camera_x, now, build_preview=None):
    theme = THEMES[world.stage["theme"]]
    draw_background(surface, camera_x, theme)

    for (tx, ty), kind in world.grid.items():
        sx = tx * TILE - camera_x
        sy = ty * TILE
        if sx < -TILE or sx > SCREEN_W:
            continue
        color = theme["ground"] if kind == "ground" else theme["top"]
        pygame.draw.rect(surface, color, (sx, sy, TILE, TILE))
        if kind == "ground":
            pygame.draw.line(surface, theme["top"], (sx, sy), (sx + TILE, sy), 2)
        else:
            pygame.draw.rect(surface, (255, 255, 255), (sx + 2, sy + 2, TILE - 4, 2))

    for hazard in world.hazards:
        r = hazard.move(-camera_x, 0)
        if r.right < 0 or r.left > SCREEN_W:
            continue
        pygame.draw.rect(surface, theme["hazard"], r)
        for x in range(r.left, r.right, 12):
            pygame.draw.polygon(surface, (255, 220, 150),
                                [(x, r.top + 4), (x + 6, r.top - 7), (x + 12, r.top + 4)])

    type_colors = {
        "normal": (120, 130, 165),
        "climb": (70, 190, 110),
        "bounce": (240, 210, 90),
        "glass": (205, 210, 220),
        "jump": (110, 216, 230),
    }
    for structure, rect in world.block_rects():
        r = rect.move(-camera_x, 0)
        if r.right < 0 or r.left > SCREEN_W:
            continue
        if structure.block_type == "glass" and structure.breaking_at and int(now * 9) % 2 == 0:
            continue
        pygame.draw.rect(surface, type_colors.get(structure.block_type, type_colors["normal"]), r)
        pygame.draw.rect(surface, (35, 45, 65), r, 1)

    for block in world.falling_blocks:
        if block.breaking_at and int(now * 9) % 2 == 0:
            continue
        for cell_rect in block.cell_rects():
            r = cell_rect.move(-camera_x, 0)
            if r.right < 0 or r.left > SCREEN_W:
                continue
            pygame.draw.rect(surface, type_colors.get(block.block_type, type_colors["normal"]), r)
            pygame.draw.rect(surface, (35, 45, 65), r, 1)

    for item in world.items:
        if item["taken"]:
            continue
        r = item["rect"].move(-camera_x, 0)
        color = (255, 215, 70) if item["kind"] == "djump" else (90, 210, 255)
        pygame.draw.circle(surface, color, r.center, 8)
        pygame.draw.circle(surface, WHITE, r.center, 8, 2)

    for switch in world.switches:
        r = switch["rect"].move(-camera_x, 0)
        pygame.draw.rect(surface, (95, 235, 180) if switch["activated"] else (230, 205, 75), r)
        pygame.draw.circle(surface, (245, 255, 225), r.center, 4)
    for gate in world.gates:
        r = gate.move(-camera_x, 0)
        pygame.draw.rect(surface, (115, 205, 220), r)
        for yy in range(r.top, r.bottom, 18):
            pygame.draw.line(surface, (35, 75, 105), (r.left, yy), (r.right, yy), 3)
    for pad in world.bounce_pads:
        r = pad.move(-camera_x, 0)
        pygame.draw.rect(surface, (255, 190, 65), r)
        pygame.draw.line(surface, (255, 245, 185), (r.left + 4, r.top + 3), (r.right - 4, r.top + 3), 3)
    for item in world.timed_hazards:
        r = item["rect"].move(-camera_x, 0)
        active = (now + item["offset"]) % item["period"] < item["active_time"]
        pygame.draw.rect(surface, (255, 65, 115) if active else (70, 95, 125), r)

    for section in world.collapse_sections:
        if section["dropped"]:
            continue
        r = world.floor_rect(section, (WORLD_ROWS - GROUND_ROW) * TILE).move(-camera_x, 0)
        pygame.draw.rect(surface, theme["ground"], r)
        warn = section["drop_at"] is not None
        pygame.draw.line(surface, theme["hazard"] if warn else theme["top"],
                         (r.left, r.top), (r.right, r.top), 3)
        if not warn:
            for cx in range(r.left + 12, r.right, 24):
                pygame.draw.line(surface, theme["far"], (cx, r.top + 3), (cx + 5, r.top + 12), 2)

    start_x = 2 * TILE - camera_x
    start_y = world.stage.get("start_y", GROUND_ROW - 3) * TILE
    pygame.draw.rect(surface, (90, 220, 145), (start_x, start_y, 8, 3 * TILE))
    goal_x = world.stage["goal"] * TILE - camera_x
    goal_y = world.stage.get("goal_y", GROUND_ROW - 4) * TILE
    pygame.draw.rect(surface, (255, 220, 80), (goal_x, goal_y, TILE * 2, TILE * 4), 3)
    draw_text(surface, "GOAL", SMALL, WHITE, goal_x - 4, goal_y - 23)

    if build_preview:
        cells, valid, block_type = build_preview
        preview_colors = {"normal": (120, 130, 165), "climb": (70, 190, 110), "bounce": (240, 210, 90), "glass": (205, 210, 220), "jump": (110, 216, 230)}
        color = preview_colors[block_type] if valid else (235, 85, 85)
        for tx, ty in cells:
            pygame.draw.rect(surface, color, pygame.Rect(tx * TILE - camera_x, ty * TILE, TILE, TILE))


def draw_player(surface, player, camera_x, now):
    if player.invulnerable_until > now and int(now * 12) % 2 == 0:
        return
    r = player.rect.move(-camera_x, 0)
    center = r.center
    radius = r.width // 2
    pygame.draw.circle(surface, (245, 190, 95), center, radius)
    pygame.draw.circle(surface, (255, 232, 175), (center[0] - 2, center[1] - 2), 2)
    pygame.draw.circle(surface, (90, 55, 45), (center[0] + 2, center[1] - 2), 2)
    pygame.draw.arc(surface, (110, 65, 45),
                    (r.left + 5, r.top + 7, r.width - 10, r.height - 9),
                    0.2, 2.8, 2)
    if player.has_djump:
        pygame.draw.circle(surface, (255, 225, 90), center, radius + 5, 1)
    if player.has_shield:
        pygame.draw.circle(surface, (100, 220, 255), center, radius + 7, 2)
    if player.wall_mode:
        pygame.draw.circle(surface, (100, 220, 255), (center[0], r.top - 5), 4)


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
            c = theme["ground"] if kind == "ground" else theme["top"]
            base.fill(c, (int(tx * TILE * scale), int(ty * TILE * scale),
                          max(1, int(TILE * scale) + 1), max(1, int(TILE * scale) + 1)))
        for hz in world.hazards:
            base.fill(theme["hazard"], (int(hz.x * scale), int(hz.y * scale), max(1, int(hz.w * scale)), 2))
        for pad in world.bounce_pads:
            base.fill((255, 190, 65), (int(pad.x * scale), int(pad.y * scale), max(2, int(pad.w * scale)), 2))
        for item in world.timed_hazards:
            r = item["rect"]
            base.fill((255, 65, 115), (int(r.x * scale), int(r.y * scale), 2, int(r.h * scale)))
        gx = int(world.stage["goal"] * TILE * scale)
        gy = int(world.stage.get("goal_y", GROUND_ROW - 4) * TILE * scale)
        base.fill((255, 220, 80), (gx, gy, 3, max(4, int(4 * TILE * scale))))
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
    pygame.draw.rect(surface, (10, 15, 28), (0, 0, SCREEN_W, 54))
    draw_text(surface, stage["name"], FONT, WHITE, 18, 13)
    phase_label = "블록 배치 단계" if phase == "build" else "플레이 단계"
    draw_text(surface, phase_label, SMALL, YELLOW, 300, 18)
    if phase == "build":
        names = {"normal": "일반", "climb": "벽타기", "bounce": "튕김", "glass": "투명", "jump": "점프"}
        draw_text(surface, f"선택 블록: {names.get(selected_type, '일반')}  |  남은 구조물: {pieces_left}",
                  SMALL, WHITE, 500, 18)
        draw_text(surface, "WASD/방향키 이동 · Space 배치 · R 회전 · BackSpace 되돌리기 · Enter 시작",
                  SMALL, MUTED, 18, SCREEN_H - 28)
    else:
        if player:
            draw_text(surface, f"HP {player.hp}", SMALL, WHITE, 18, 36)
            held = []
            if player.has_djump:
                held.append("더블점프")
            if player.has_shield:
                held.append("방어막")
            draw_text(surface, "아이템: " + (", ".join(held) if held else "없음"), SMALL, MUTED, 110, 36)
        draw_text(surface, "A/D 이동 · Space 점프/벽 상승 · Ctrl 하강 · 반대 방향키로 벽타기 해제 · Q 파괴 · E 생성 · R 재시작",
                  SMALL, MUTED, 18, SCREEN_H - 28)
        bar = pygame.Rect(SCREEN_W - 330, 20, 220, 14)
        pygame.draw.rect(surface, (38, 51, 78), bar, border_radius=7)
        fill = bar.copy()
        fill.width = int(bar.width * clamp(progress, 0, 1))
        pygame.draw.rect(surface, YELLOW, fill, border_radius=7)
        draw_text(surface, f"{int(progress * 100)}%  {int(elapsed) // 60}:{int(elapsed) % 60:02d}",
                  SMALL, WHITE, bar.right + 10, 17)
        if skill_uses:
            active = "  ".join(f"{key.upper()}:{value}" for key, value in skill_uses.items())
            draw_text(surface, active, SMALL, YELLOW, SCREEN_W - 300, 40)


def draw_end_overlay(surface, won):
    overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
    overlay.fill((5, 8, 18, 190))
    surface.blit(overlay, (0, 0))
    title = "STAGE CLEAR!" if won else "GAME OVER"
    color = (120, 235, 160) if won else (255, 110, 100)
    draw_text(surface, title, BIG, color, SCREEN_W // 2, SCREEN_H // 2 - 35, True)
    draw_text(surface, "ESC: 게임 종료  |  R: 다시 시작", FONT, WHITE, SCREEN_W // 2, SCREEN_H // 2 + 28, True)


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
        self.elapsed = 0.0
        self.selected_skills = []
        self.skill_uses = {}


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
                self.elapsed += dt
            self.world.update_structures(dt, self.player.rect, now)
            target = self.player.x - SCREEN_W * 0.36
            self.camera_x += (target - self.camera_x) * min(1, dt * 7)
            self.camera_x = clamp(self.camera_x, 0, self.world.length * TILE - SCREEN_W)
            if self.player.dead:
                self.phase = "dead"
            elif self.player.won:
                self.phase = "win"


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
            progress = 1.0 if self.phase == "win" else self.player.x / (self.world.length * TILE)
            draw_hud(self.screen, stage, "play", self.selected_type, self.pieces_left,
                     progress, self.elapsed, self.player, self.skill_uses)
            draw_minimap(self.screen, self.world, self.camera_x, player=self.player)
            if self.phase == "dead":
                draw_end_overlay(self.screen, False)
            elif self.phase == "win":
                draw_end_overlay(self.screen, True)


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
        pygame.quit()


class Game(GameStageSystem, GameSkillSystem, GameInputSystem, GameUpdateSystem, GameRenderSystem, GameLoopSystem):
    """게임 시스템들을 조합하고 실행 상태를 보유한다."""

    def __init__(self):
        self.screen = screen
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

def main_menu(): #메인 메뉴로 이동
    global menu_state
    menu_state = 1
    main_root.bind("<Return>", lambda event: map_choice())
    main_root.bind("<Escape>", lambda event: press_exit())
    main_root.unbind("<KeyPress-1>")
    main_root.unbind("<KeyPress-2>")
    main_root.unbind("<KeyPress-3>")
    main_root.unbind("<KeyPress-4>")
    main_root.unbind("<KeyPress-5>")
    main_root.unbind("<KeyPress-6>")
    map_text_label.place_forget()
    map_button_1.place_forget()
    map_button_2.place_forget()
    map_button_3.place_forget()
    map_button_4.place_forget()
    map_button_5.place_forget()
    map_button_6.place_forget()
    block_text_label.place_forget()
    back_button.place_forget()
    title_label.place(x= 360, y= 180)
    subtitle_label.place(x= 370, y= 250)
    start_button.place(x= 480, y= 400)
    exit_button.place(x= 480, y= 500)
    OK_button.place_forget()
    
def map_choice(): #맵 선택으로 이동
    global menu_state, selected_map
    menu_state = 2
    main_root.bind("<Return>", lambda evnt: press_OK())
    main_root.bind("<Escape>", lambda event: back())
    main_root.bind("<KeyPress-1>", lambda event: choice_map_1())
    main_root.bind("<KeyPress-2>", lambda event: choice_map_2())
    main_root.bind("<KeyPress-3>", lambda event: choice_map_3())
    main_root.bind("<KeyPress-4>", lambda event: choice_map_4())
    main_root.bind("<KeyPress-5>", lambda event: choice_map_5())
    main_root.bind("<KeyPress-6>", lambda event: choice_map_6())
    title_label.place_forget()
    subtitle_label.place_forget()
    start_button.place_forget()
    exit_button.place_forget()
    back_button.place(x= 20, y= 20)
    map_text_label.place(x= 400, y= 160)
    map_button_1.place(x= 100, y= 240)
    map_button_2.place(x= 400, y= 240)
    map_button_3.place(x= 700, y= 240)
    map_button_4.place(x= 100, y= 420)
    map_button_5.place(x= 400, y= 420)
    map_button_6.place(x= 700, y= 420)
    block_text_label.place(x= 800, y= 25)
    OK_button.place(x= 400, y= 600)
    skill_text_label.place_forget()
    skill_button_1.place_forget()
    skill_button_2.place_forget()
    skill_button_3.place_forget()
    skill_text_label_1.place_forget()
    skill_text_label_2.place_forget()
    skill_text_label_3.place_forget()
    
    
def skill_choice(): #스킬 선택으로 이동
    global menu_state
    menu_state = 3
    main_root.bind("<Return>", lambda evnt: press_OK())
    main_root.bind("<Escape>", lambda event: back())
    main_root.bind("<KeyPress-1>", lambda event: choice_skill_1())
    main_root.bind("<KeyPress-2>", lambda event: choice_skill_2())
    main_root.bind("<KeyPress-3>", lambda event: choice_skill_3())
    main_root.unbind("<KeyPress-4>")
    main_root.unbind("<KeyPress-5>")
    main_root.unbind("<KeyPress-6>")
    map_text_label.place_forget()
    map_button_1.place_forget()
    map_button_2.place_forget()
    map_button_3.place_forget()
    map_button_4.place_forget()
    map_button_5.place_forget()
    map_button_6.place_forget()
    block_text_label.place_forget()
    skill_text_label.place(x= 380, y= 160)
    skill_button_1.place(x= 100, y= 300)
    skill_button_2.place(x= 400, y= 300)
    skill_button_3.place(x= 700, y= 300)
    skill_text_label_1.place(x=100, y= 500)
    skill_text_label_2.place(x=400, y= 500)
    skill_text_label_3.place(x=700, y= 500)
    difficulty_text_label.place_forget()
    difficulty_button_1.place_forget()
    difficulty_button_2.place_forget()
    difficulty_button_3.place_forget()
    
def difficulty_choice(): #난이도 선택으로 이동
    global menu_state
    menu_state = 4
    main_root.bind("<Return>", lambda evnt: press_OK())
    main_root.bind("<Escape>", lambda event: back())
    main_root.bind("<KeyPress-1>", lambda event: choice_difficulty_1())
    main_root.bind("<KeyPress-2>", lambda event: choice_difficulty_2())
    main_root.bind("<KeyPress-3>", lambda event: choice_difficulty_3())
    skill_text_label.place_forget()
    skill_button_1.place_forget()
    skill_button_2.place_forget()
    skill_button_3.place_forget()
    skill_text_label_1.place_forget()
    skill_text_label_2.place_forget()
    skill_text_label_3.place_forget()
    difficulty_text_label.place(x= 360, y= 160)
    difficulty_button_1.place(x= 100, y= 300)
    difficulty_button_2.place(x= 400, y= 300)
    difficulty_button_3.place(x= 700, y= 300)
    
def press_exit(): #메인 메뉴 닫기
    main_root.destroy()
    
def back(): #뒤로가기
    if menu_state == 2:
        main_menu()
    elif menu_state == 3:
        map_choice()
    elif menu_state == 4:
        skill_choice()
        
def choice_map_1():
    global selected_map
    if selected_map != 0:
        selected_map = 0
        map_button_1.configure(fg="Black", bg="White")
        map_button_2.configure(fg="White", bg="#009B00")
        map_button_3.configure(fg="White", bg="#190075")
        map_button_4.configure(fg="Black", bg="#AFEBEB")
        map_button_5.configure(fg="White", bg="#7D00B8")
        map_button_6.configure(fg="Black", bg="#707070")
    elif selected_map == 0:
        selected_map = None
        map_button_1.configure(fg="White", bg="#9B0000")
        map_button_2.configure(fg="White", bg="#009B00")
        map_button_3.configure(fg="White", bg="#190075")
        map_button_4.configure(fg="Black", bg="#AFEBEB")
        map_button_5.configure(fg="White", bg="#7D00B8")
        map_button_6.configure(fg="Black", bg="#707070")
    
def choice_map_2():
    global selected_map
    if selected_map != 1:
        selected_map = 1
        map_button_1.configure(fg="White", bg="#9B0000")
        map_button_2.configure(fg="Black", bg="White")
        map_button_3.configure(fg="White", bg="#190075")
        map_button_4.configure(fg="Black", bg="#AFEBEB")
        map_button_5.configure(fg="White", bg="#7D00B8")
        map_button_6.configure(fg="Black", bg="#707070")
    elif selected_map == 1:
        selected_map = None
        map_button_1.configure(fg="White", bg="#9B0000")
        map_button_2.configure(fg="White", bg="#009B00")
        map_button_3.configure(fg="White", bg="#190075")
        map_button_4.configure(fg="Black", bg="#AFEBEB")
        map_button_5.configure(fg="White", bg="#7D00B8")
        map_button_6.configure(fg="Black", bg="#707070")

def choice_map_3():
    global selected_map
    if selected_map != 2:
        selected_map = 2
        map_button_1.configure(fg="White", bg="#9B0000")
        map_button_2.configure(fg="White", bg="#009B00")
        map_button_3.configure(fg="Black", bg="White")
        map_button_4.configure(fg="Black", bg="#AFEBEB")
        map_button_5.configure(fg="White", bg="#7D00B8")
        map_button_6.configure(fg="Black", bg="#707070")
    elif selected_map == 2:
        selected_map = None
        map_button_1.configure(fg="White", bg="#9B0000")
        map_button_2.configure(fg="White", bg="#009B00")
        map_button_3.configure(fg="White", bg="#190075")
        map_button_4.configure(fg="Black", bg="#AFEBEB")
        map_button_5.configure(fg="White", bg="#7D00B8")
        map_button_6.configure(fg="Black", bg="#707070")

def choice_map_4():
    global selected_map
    if selected_map != 3:
        selected_map = 3
        map_button_1.configure(fg="White", bg="#9B0000")
        map_button_2.configure(fg="White", bg="#009B00")
        map_button_3.configure(fg="White", bg="#190075")
        map_button_4.configure(fg="Black", bg="White")
        map_button_5.configure(fg="White", bg="#7D00B8")
        map_button_6.configure(fg="Black", bg="#707070")
    elif selected_map == 3:
        selected_map = None
        map_button_1.configure(fg="White", bg="#9B0000")
        map_button_2.configure(fg="White", bg="#009B00")
        map_button_3.configure(fg="White", bg="#190075")
        map_button_4.configure(fg="Black", bg="#AFEBEB")
        map_button_5.configure(fg="White", bg="#7D00B8")
        map_button_6.configure(fg="Black", bg="#707070")

def choice_map_5():
    global selected_map
    if selected_map != 4:
        selected_map = 4
        map_button_1.configure(fg="White", bg="#9B0000")
        map_button_2.configure(fg="White", bg="#009B00")
        map_button_3.configure(fg="White", bg="#190075")
        map_button_4.configure(fg="Black", bg="#AFEBEB")
        map_button_5.configure(fg="Black", bg="White")
        map_button_6.configure(fg="Black", bg="#707070")
    elif selected_map == 4:
        selected_map = None
        map_button_1.configure(fg="White", bg="#9B0000")
        map_button_2.configure(fg="White", bg="#009B00")
        map_button_3.configure(fg="White", bg="#190075")
        map_button_4.configure(fg="Black", bg="#AFEBEB")
        map_button_5.configure(fg="White", bg="#7D00B8")
        map_button_6.configure(fg="Black", bg="#707070")

def choice_map_6():
    global selected_map
    if selected_map != 5:
        selected_map = 5
        map_button_1.configure(fg="White", bg="#9B0000")
        map_button_2.configure(fg="White", bg="#009B00")
        map_button_3.configure(fg="White", bg="#190075")
        map_button_4.configure(fg="Black", bg="#AFEBEB")
        map_button_5.configure(fg="White", bg="#7D00B8")
        map_button_6.configure(fg="Black", bg="White")
    elif selected_map == 5:
        selected_map = None
        map_button_1.configure(fg="White", bg="#9B0000")
        map_button_2.configure(fg="White", bg="#009B00")
        map_button_3.configure(fg="White", bg="#190075")
        map_button_4.configure(fg="Black", bg="#AFEBEB")
        map_button_5.configure(fg="White", bg="#7D00B8")
        map_button_6.configure(fg="Black", bg="#707070")
    
def choice_skill_1():
    global selected_skill
    if selected_skill != "passive_jump":
        selected_skill = "passive_jump"
        skill_button_1.configure(fg="Black", bg="White")
        skill_button_2.configure(fg="#BBD8EB", bg="#2A2080")
        skill_button_3.configure(fg="#BBD8EB", bg="#2A2080")
    elif selected_skill == "passive_jump":
        selected_skill = None
        skill_button_1.configure(fg="#BBD8EB", bg="#2A2080")
        skill_button_2.configure(fg="#BBD8EB", bg="#2A2080")
        skill_button_3.configure(fg="#BBD8EB", bg="#2A2080")
    

def choice_skill_2():
    global selected_skill
    if selected_skill != "destroy":
        selected_skill = "destroy"
        skill_button_1.configure(fg="#BBD8EB", bg="#2A2080")
        skill_button_2.configure(fg="Black", bg="White")
        skill_button_3.configure(fg="#BBD8EB", bg="#2A2080")
    elif selected_skill == "destroy":
        selected_skill = None
        skill_button_1.configure(fg="#BBD8EB", bg="#2A2080")
        skill_button_2.configure(fg="#BBD8EB", bg="#2A2080")
        skill_button_3.configure(fg="#BBD8EB", bg="#2A2080")

def choice_skill_3():
    global selected_skill
    if selected_skill != "create":
        selected_skill = "create"
        skill_button_1.configure(fg="#BBD8EB", bg="#2A2080")
        skill_button_2.configure(fg="#BBD8EB", bg="#2A2080")
        skill_button_3.configure(fg="Black", bg="White")
    elif selected_skill == "create":
        selected_skill = None
        skill_button_1.configure(fg="#BBD8EB", bg="#2A2080")
        skill_button_2.configure(fg="#BBD8EB", bg="#2A2080")
        skill_button_3.configure(fg="#BBD8EB", bg="#2A2080")
        
def choice_difficulty_1():
    global selected_difficulty
    if selected_difficulty != 1:
        selected_difficulty = 1
        difficulty_button_1.configure(fg="Black", bg="White")
        difficulty_button_2.configure(fg="Black", bg="#CAC84C")
        difficulty_button_3.configure(fg="Black", bg="#C20000")
    elif selected_difficulty == 1:
        selected_difficulty = None
        difficulty_button_1.configure(fg="Black", bg="#87D470")
        difficulty_button_2.configure(fg="Black", bg="#CAC84C")
        difficulty_button_3.configure(fg="Black", bg="#C20000")
    
def choice_difficulty_2():
    global selected_difficulty
    if selected_difficulty != 2:
        selected_difficulty = 2
        difficulty_button_1.configure(fg="Black", bg="#87D470")
        difficulty_button_2.configure(fg="Black", bg="White")
        difficulty_button_3.configure(fg="Black", bg="#C20000")
    elif selected_difficulty == 2:
        selected_difficulty = None
        difficulty_button_1.configure(fg="Black", bg="#87D470")
        difficulty_button_2.configure(fg="Black", bg="#CAC84C")
        difficulty_button_3.configure(fg="Black", bg="#C20000")
    
def choice_difficulty_3():
    global selected_difficulty
    if selected_difficulty != 3:
        selected_difficulty = 3
        difficulty_button_1.configure(fg="Black", bg="#87D470")
        difficulty_button_2.configure(fg="Black", bg="#CAC84C")
        difficulty_button_3.configure(fg="Black", bg="White")
    elif selected_difficulty == 3:
        selected_difficulty = None
        difficulty_button_1.configure(fg="Black", bg="#87D470")
        difficulty_button_2.configure(fg="Black", bg="#CAC84C")
        difficulty_button_3.configure(fg="Black", bg="#C20000")

def press_OK():
    if menu_state == 2 and selected_map != None:
        skill_choice()
    elif menu_state == 3:
        difficulty_choice()
    elif menu_state == 4 and selected_difficulty != None:
        main_root.destroy()

#라벨, 버튼
title_label = tk.Label(main_root, text="Block Escape", font=("Arial", 50), fg="White", bg="#080C18")
subtitle_label = tk.Label(main_root, text="BLOCKBOUND MULTI-STAGE ADVENTURE", font=("Arial", 15), fg="Gray", bg="#080C18")
start_button = tk.Button(main_root, text="START", command=map_choice, font=("Arial", 30), fg="White", bg="#070A92", width=7, height=1)
exit_button = tk.Button(main_root, text="EXIT", command=press_exit, font=("Arial", 30), fg="White", bg="#464646", width=7, height=1)
back_button = tk.Button(main_root, text="BACK", command=back, font=("Arial", 30), fg="White", bg="#B60000", width=6, height=1)
map_text_label = tk.Label(main_root, text="맵을 선택하세요", font=("Arial", 30), fg= "#BBD8EB", bg="#584C30")
block_text_label = tk.Label(main_root, text="회색 블록: 고유 특성이 없는 기본 블록입니다.\n초록색 블록: 측면을 잡고 벽을 탈 수 있습니다.\n투명 블록: 접촉시 깨져 사라지는 유리 블록입니다.\n노란색 블록: 닿으면 반대로 튕겨나가는 블록입니다.\n하늘색 블록: 밟으면 위로 뛰어오르는 점프 블록입니다.", font=("Arial", 8), fg="White", bg="#080C18")
map_button_1 = tk.Button(main_root, text="1. 화염의 성채", command=choice_map_1, font=("Arial", 20), fg="White", bg="#9B0000", width=18, height=2)
map_button_2 = tk.Button(main_root, text="2. 마법의 숲", command=choice_map_2, font=("Arial", 20), fg="White", bg="#009B00", width=18, height=2)
map_button_3 = tk.Button(main_root, text="3. 심해의 유적", command=choice_map_3, font=("Arial", 20), fg="White", bg="#190075", width=18, height=2)
map_button_4 = tk.Button(main_root, text="4. 하늘섬의 폐허", command=choice_map_4, font=("Arial", 20), fg="Black", bg="#AFEBEB", width=18, height=2)
map_button_5 = tk.Button(main_root, text="5. 거인의 장난감 방", command=choice_map_5, font=("Arial", 20), fg="White", bg="#7D00B8", width=18, height=2)
map_button_6 = tk.Button(main_root, text="6. 우주 정거장", command=choice_map_6, font=("Arial", 20), fg="Black", bg="#707070", width=18, height=2)
skill_text_label = tk.Label(main_root, text="스킬을 선택하세요", font=("Arial", 30), fg= "#BBD8EB", bg="#584C30")
skill_button_1 = tk.Button(main_root, text="1. 더블 점프", command=choice_skill_1, font=("Arial", 20), fg="#BBD8EB", bg="#2A2080", width=18, height=5)
skill_button_2 = tk.Button(main_root, text="2. 블록 파괴", command=choice_skill_2, font=("Arial", 20), fg="#BBD8EB", bg="#2A2080", width=18, height=5)
skill_button_3 = tk.Button(main_root, text="3. 블록 설치", command=choice_skill_3, font=("Arial", 20), fg="#BBD8EB", bg="#2A2080", width=18, height=5)
skill_text_label_1 = tk.Label(main_root, text="점프 높이가 감소하지만,\n두 번 점프할 수 있습니다.", font=("Arial", 10), fg= "#BBD8EB", bg="#2A2080", width=18, height=3)
skill_text_label_2 = tk.Label(main_root, text="자신이 설치해둔\n블록을 파괴합니다.", font=("Arial", 10), fg= "#BBD8EB", bg="#2A2080", width=18, height=3)
skill_text_label_3 = tk.Label(main_root, text="발 밑에 블록을\n한 칸 설치합니다", font=("Arial", 10), fg= "#BBD8EB", bg="#2A2080", width=18, height=3)
difficulty_text_label = tk.Label(main_root, text="난이도를 선택하세요", font=("Arial", 30), fg= "#BBD8EB", bg="#584C30")
difficulty_button_1 = tk.Button(main_root, text="쉬움", command=choice_difficulty_1, font=("Arial", 20), fg="Black", bg="#87D470", width=18, height=5)
difficulty_button_2 = tk.Button(main_root, text="보통", command=choice_difficulty_2, font=("Arial", 20), fg="Black", bg="#CAC84C", width=18, height=5)
difficulty_button_3 = tk.Button(main_root, text="어려움", command=choice_difficulty_3, font=("Arial", 20), fg="Black", bg="#C20000", width=18, height=5)
OK_button = tk.Button(main_root, text="선 택", command=press_OK, font=("Arial", 20), fg="Black", bg="#2A2080", width=18, height=1)


main_menu()
main_root.mainloop()

def main():
    global screen

    screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))

    game = Game()
    game.load_stage(selected_map)
    game.selected_skills = [selected_skill] if selected_skill else []
    game.confirm_skills()
    game.run()

if __name__ == "__main__" and selected_map is not None and selected_difficulty is not None:
    main()