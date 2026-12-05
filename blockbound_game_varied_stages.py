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
import sys
from dataclasses import dataclass

import pygame


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

pygame.init()
pygame.display.set_caption("Blockbound - Hardened Multi Stage Platformer")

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

screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
clock = pygame.time.Clock()

FONT = pygame.font.SysFont("malgungothic", 22)
SMALL = pygame.font.SysFont("malgungothic", 16)
BIG = pygame.font.SysFont("malgungothic", 48, bold=True)

SKY = (17, 22, 39)
WHITE = (240, 244, 255)
MUTED = (170, 184, 207)
PANEL = (27, 36, 58)
PANEL2 = (38, 51, 78)
GREEN = (80, 190, 115)
RED = (235, 85, 75)
YELLOW = (245, 196, 75)
BLUE = (85, 170, 235)
PURPLE = (166, 120, 230)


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


SHAPES = [
    [(0, 0), (1, 0), (0, 1), (1, 1)],
    [(0, 0), (1, 0), (2, 0), (3, 0)],
    [(0, 0), (0, 1), (1, 1), (2, 1)],
    [(1, 0), (0, 1), (1, 1), (2, 1)],
    [(1, 0), (2, 0), (0, 1), (1, 1)],
]


def rotate_shape(shape):
    rotated = [(-y, x) for x, y in shape]
    min_x = min(x for x, y in rotated)
    min_y = min(y for x, y in rotated)
    return [(x - min_x, y - min_y) for x, y in rotated]


# ---------------------------------------------------------------------------
# World
# ---------------------------------------------------------------------------

class World:
    def __init__(self, stage):
        self.stage = stage
        self.length = stage["length"]
        self.grid = {}
        self.hazards = []
        self.structures = []
        self.falling_blocks = []
        self.next_group = 1
        self.next_falling_spawn = 0.0
        self.switches = []
        self.gates = []
        self.bounce_pads = []
        self.timed_hazards = []
        self.collapse_sections = []
        self.build_base()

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
            if structure.breaking_at:
                continue
            for tx, ty in structure.cells:
                if rect.colliderect(pygame.Rect(tx * TILE, ty * TILE, TILE, TILE)):
                    return True
        for block in self.falling_blocks:
            if block.landed and not block.breaking_at and rect.colliderect(block.rect):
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
            if structure.breaking_at:
                continue
            for tx, ty in structure.cells:
                yield structure, pygame.Rect(tx * TILE, ty * TILE, TILE, TILE)

    def update_structures(self, dt, player_rect=None, now=0):
        self.structures = [
            structure for structure in self.structures
            if not (structure.block_type == "glass"
                    and structure.breaking_at > 0
                    and now >= structure.breaking_at)
        ]

    def update_falling_blocks(self, dt, player_x, now, elapsed=0.0):
        # 진행도(0.0~1.0)와 경과 시간에 비례해 낙하 속도와 생성 빈도가 빨라짐
        progress = clamp(player_x / max(1, (self.length - 10) * TILE), 0.0, 1.0)
        speed_ramp = 1.0 + progress * 0.75 + min(0.55, elapsed * 0.015)

        if now >= self.next_falling_spawn:
            min_x = int(max(2 * TILE, player_x + 140) // TILE)
            max_x = int(min((self.length - 5) * TILE, player_x + SCREEN_W + 140) // TILE)
            if max_x > min_x:
                # 후반부에는 플레이어 전방 근처에도 자주 떨어지게 유도
                if random.random() < 0.55:
                    center_tx = int((player_x + 260) // TILE)
                    tx = clamp(center_tx + random.randint(-12, 10), min_x, max_x)
                else:
                    tx = random.randint(min_x, max_x)

                width_tiles = random.choice([2, 3, 3])
                height_tiles = random.choice([1, 2, 2])
                rect = pygame.Rect(tx * TILE, -height_tiles * TILE,
                                   width_tiles * TILE, height_tiles * TILE)
                falling_type = random.choice(["normal", "bounce", "glass", "glass"])
                mult = speed_ramp * random.uniform(0.95, 1.28)
                self.falling_blocks.append(
                    FallingBlock(rect, falling_type, 110.0 * mult, False, float(rect.y), 0.0, mult)
                )

            base_interval = max(0.52, 1.55 - progress * 0.65 - min(0.35, elapsed * 0.01))
            self.next_falling_spawn = now + random.uniform(base_interval * 0.72, base_interval * 1.15)

        for block in self.falling_blocks:
            if block.landed:
                continue
            block.previous_y = float(block.rect.y)
            gravity = 1180.0 * block.fall_speed_mult
            max_fall = 680.0 * block.fall_speed_mult
            block.vy = min(block.vy + gravity * dt, max_fall)
            block.rect.y += max(2, int(block.vy * dt))

            blocked = False
            left = block.rect.left // TILE
            right = (block.rect.right - 1) // TILE
            top = max(0, block.rect.top // TILE)
            bottom = (block.rect.bottom - 1) // TILE

            for tx in range(left, right + 1):
                for ty in range(top, bottom + 1):
                    if (tx, ty) in self.grid:
                        tile_rect = pygame.Rect(tx * TILE, ty * TILE, TILE, TILE)
                        if block.rect.colliderect(tile_rect):
                            block.rect.bottom = tile_rect.top
                            blocked = True
                            break
                if blocked:
                    break

            if not blocked:
                for _, tile_rect in self.block_rects():
                    if block.rect.colliderect(tile_rect):
                        block.rect.bottom = tile_rect.top
                        blocked = True
                        break

            if not blocked:
                for other in self.falling_blocks:
                    if other is not block and other.landed and block.rect.colliderect(other.rect):
                        block.rect.bottom = other.rect.top
                        blocked = True
                        break

            if not blocked:
                for section in self.collapse_sections:
                    if section["dropped"]:
                        continue
                    floor_rect = self.floor_rect(section, TILE)
                    if block.rect.colliderect(floor_rect):
                        block.rect.bottom = floor_rect.top
                        blocked = True
                        break

            if blocked:
                block.landed = True
                block.vy = 0.0

        self.falling_blocks = [
            block for block in self.falling_blocks
            if block.rect.top < WORLD_ROWS * TILE + 100
            and not (block.landed and block.block_type == "glass"
                     and block.breaking_at > 0 and now >= block.breaking_at)
        ]


# ---------------------------------------------------------------------------
# Player
# ---------------------------------------------------------------------------

class Player:
    def __init__(self, x, y):
        self.x = float(x)
        self.y = float(y)
        self.w = 24
        self.h = 24
        self.vx = 0.0
        self.vy = 0.0
        self.on_ground = False
        self.jumps_left = 1
        self.wall_mode = False
        self.wall_side = 0
        self.hp = 1
        self.invulnerable_until = 0.0
        self.dead = False
        self.won = False

    @property
    def rect(self):
        return pygame.Rect(round(self.x), round(self.y), self.w, self.h)

    def respawn(self, start_y=None):
        self.x, self.y = 2 * TILE, (GROUND_ROW - 3) * TILE if start_y is None else start_y
        self.vx = self.vy = 0
        self.on_ground = False
        self.jumps_left = 1
        self.wall_mode = False
        self.wall_side = 0

    def update(self, dt, keys, world, now):
        if self.dead or self.won:
            return

        direction = 0
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            direction -= 1
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            direction += 1

        accel = 1120
        max_speed = 165
        if direction:
            self.vx += direction * accel * dt
            self.vx = clamp(self.vx, -max_speed, max_speed)
        else:
            friction = 1250 * dt
            if abs(self.vx) <= friction:
                self.vx = 0
            else:
                self.vx -= math.copysign(friction, self.vx)

        if self.wall_mode:
            climb_dir = 0
            if keys[pygame.K_w] or keys[pygame.K_UP]:
                climb_dir -= 1
            if keys[pygame.K_s] or keys[pygame.K_LCTRL] or keys[pygame.K_DOWN]:
                climb_dir += 1
            self.vy = climb_dir * 82
            self.vx = 0
            self.move_and_collide(dt, world, now)
            if not self.touching_wall(world, self.wall_side):
                self.wall_mode = False
                self.wall_side = 0
        else:
            self.vy = min(self.vy + 680 * dt, 430)
            self.move_and_collide(dt, world, now)

            if direction != 0 and self.touching_wall(world, direction):
                self.wall_mode = True
                self.wall_side = direction
                self.vx = 0
                self.vy = 0

        if self.on_ground:
            self.jumps_left = 1

        if self.y > WORLD_ROWS * TILE + 100:
            self.dead = True
        for hazard in world.active_hazards(now):
            if self.rect.colliderect(hazard):
                self.dead = True

        for switch in world.switches:
            if self.rect.colliderect(switch["rect"]) and not switch["activated"]:
                switch["activated"] = True
                if switch["gate"] in world.gates:
                    world.gates.remove(switch["gate"])

        material_blocks = [(structure.block_type, block_rect, structure)
                           for structure, block_rect in world.block_rects()]
        material_blocks += [(block.block_type, block.rect, block)
                            for block in world.falling_blocks if block.landed]
        for block_type, block_rect, block_obj in material_blocks:
            touching_top = (abs(self.rect.bottom - block_rect.top) <= 2
                            and self.rect.right > block_rect.left
                            and self.rect.left < block_rect.right)
            touching_side = (self.rect.bottom > block_rect.top
                             and self.rect.top < block_rect.bottom
                             and (abs(self.rect.right - block_rect.left) <= 2
                                  or abs(self.rect.left - block_rect.right) <= 2))
            touching = self.rect.colliderect(block_rect) or touching_top or touching_side
            if touching:
                if block_type == "bounce" and self.vy >= 0 and (touching_top or self.on_ground):
                    self.y = block_rect.top - self.h
                    self.vy = -440
                    self.on_ground = False
                    self.jumps_left = 0
                elif block_type == "glass" and block_obj.breaking_at == 0:
                    block_obj.breaking_at = now + 0.65

        if self.on_ground:
            for pad in world.bounce_pads:
                if abs(self.rect.bottom - pad.top) <= 2 and self.rect.right > pad.left and self.rect.left < pad.right:
                    self.vy = -530
                    self.on_ground = False
                    self.jumps_left = 0
                    break

        goal_y = world.stage.get("goal_y", GROUND_ROW - 4)
        goal_rect = pygame.Rect(world.stage["goal"] * TILE, goal_y * TILE, TILE * 2, TILE * 4)
        if self.rect.colliderect(goal_rect):
            self.won = True

    def move_and_collide(self, dt, world, now):
        self.x += self.vx * dt
        if world.rect_hits_solid(self.rect):
            if self.vx > 0:
                while world.rect_hits_solid(self.rect):
                    self.x -= 1
            elif self.vx < 0:
                while world.rect_hits_solid(self.rect):
                    self.x += 1
            self.vx = 0

        old_bottom = self.y + self.h
        self.y += self.vy * dt
        self.on_ground = False
        if world.rect_hits_solid(self.rect):
            if self.vy > 0:
                while world.rect_hits_solid(self.rect):
                    self.y -= 1
                self.on_ground = True
            elif self.vy < 0:
                while world.rect_hits_solid(self.rect):
                    self.y += 1
            self.vy = 0

        player_rect = self.rect
        for block in world.falling_blocks:
            if block.landed or not player_rect.colliderect(block.rect):
                continue
            if self.vy >= 0 and old_bottom <= block.rect.top + 11:
                self.y = block.rect.top - self.h
                self.vy = 0
                self.on_ground = True
                player_rect = self.rect
            else:
                self.dead = True

        self.x = clamp(self.x, 0, world.length * TILE - self.w)

    def touching_wall(self, world, side):
        probe = self.rect.copy()
        probe.x += side * 2
        for structure in world.structures:
            if structure.block_type != "normal" or structure.breaking_at:
                continue
            for tx, ty in structure.cells:
                if probe.colliderect(pygame.Rect(tx * TILE, ty * TILE, TILE, TILE)):
                    return True
        for block in world.falling_blocks:
            if block.landed and block.block_type == "normal" and not block.breaking_at:
                if probe.colliderect(block.rect):
                    return True
        return False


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
        "normal": (75, 190, 115),
        "bounce": (247, 198, 65),
        "glass": (105, 205, 235),
    }
    for structure, rect in world.block_rects():
        r = rect.move(-camera_x, 0)
        if r.right < 0 or r.left > SCREEN_W:
            continue
        if structure.block_type == "glass" and structure.breaking_at and int(now * 9) % 2 == 0:
            continue
        pygame.draw.rect(surface, type_colors[structure.block_type], r)

    for block in world.falling_blocks:
        r = block.rect.move(-camera_x, 0)
        if r.right < 0 or r.left > SCREEN_W or (block.breaking_at and int(now * 9) % 2 == 0):
            continue
        pygame.draw.rect(surface, type_colors[block.block_type], r)
        if not block.landed:
            pygame.draw.line(surface, WHITE, (r.left, r.bottom - 2), (r.right, r.bottom - 2), 2)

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
        preview_colors = {"normal": (75, 190, 115), "bounce": (247, 198, 65), "glass": (105, 205, 235)}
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
    pygame.draw.circle(surface, (255, 232, 175), (center[0] - 5, center[1] - 6), 5)
    pygame.draw.circle(surface, (90, 55, 45), (center[0] + 5, center[1] - 2), 2)
    pygame.draw.arc(surface, (110, 65, 45),
                    (r.left + 5, r.top + 7, r.width - 10, r.height - 9),
                    0.2, 2.8, 2)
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


def draw_hud(surface, stage, phase, selected_type, pieces_left, progress=0.0, elapsed=0.0):
    pygame.draw.rect(surface, (10, 15, 28), (0, 0, SCREEN_W, 54))
    draw_text(surface, stage["name"], FONT, WHITE, 18, 13)
    phase_label = "블록 배치 단계" if phase == "build" else "플레이 단계"
    draw_text(surface, phase_label, SMALL, YELLOW, 300, 18)
    if phase == "build":
        names = {"normal": "일반", "bounce": "튕김", "glass": "유리"}
        draw_text(surface, f"선택 블록: {names[selected_type]}  |  구조물 남음: {pieces_left}",
                  SMALL, WHITE, 500, 18)
        draw_text(surface, "WASD/방향키: 배치 위치 이동 · Space: 배치 · R: 회전 · 1/2/3: 블록 종류 · Enter: 시작",
                  SMALL, MUTED, 18, SCREEN_H - 28)
    else:
        draw_text(surface, "A/D 이동 · Space 점프 · 벽에 붙은 상태에서 W/S 등반 · R 재시작",
                  SMALL, MUTED, 18, SCREEN_H - 28)
        bar = pygame.Rect(SCREEN_W - 330, 20, 220, 14)
        pygame.draw.rect(surface, (38, 51, 78), bar, border_radius=7)
        fill = bar.copy()
        fill.width = int(bar.width * clamp(progress, 0, 1))
        pygame.draw.rect(surface, YELLOW, fill, border_radius=7)
        draw_text(surface, f"{int(progress * 100)}%  {int(elapsed) // 60}:{int(elapsed) % 60:02d}",
                  SMALL, WHITE, bar.right + 10, 17)


def draw_menu(surface, selected):
    surface.fill((13, 19, 35))
    draw_text(surface, "BLOCKBOUND", BIG, WHITE, SCREEN_W // 2, 95, True)
    draw_text(surface, "원하는 스테이지를 선택하세요", FONT, MUTED, SCREEN_W // 2, 150, True)
    cards_w, cards_h = 330, 112
    gap_x, gap_y = 28, 20
    start_x, start_y = (SCREEN_W - (cards_w * 3 + gap_x * 2)) // 2, 215
    for i, stage in enumerate(STAGES):
        col, row = i % 3, i // 3
        x = start_x + col * (cards_w + gap_x)
        y = start_y + row * (cards_h + gap_y)
        theme = THEMES[stage["theme"]]
        rect = pygame.Rect(x, y, cards_w, cards_h)
        pygame.draw.rect(surface, (38, 50, 75), rect, border_radius=12)
        pygame.draw.rect(surface, theme["accent"], rect, 3 if i == selected else 1, border_radius=12)
        pygame.draw.rect(surface, theme["far"], (x + 12, y + 12, 76, 86), border_radius=8)
        pygame.draw.rect(surface, theme["ground"], (x + 18, y + 68, 64, 18))
        pygame.draw.rect(surface, theme["top"], (x + 32, y + 49, 30, 9))
        pygame.draw.circle(surface, theme["accent"], (x + 57, y + 34), 9)
        draw_text(surface, f"{i + 1}. {stage['name']}", FONT, WHITE, x + 102, y + 24)
        draw_text(surface, stage["subtitle"], SMALL, MUTED, x + 102, y + 59)
        if i == selected:
            draw_text(surface, "선택됨", SMALL, theme["accent"], x + cards_w - 70, y + 82)
    draw_text(surface, "방향키 또는 A/D 선택 · Enter 시작", SMALL, MUTED, SCREEN_W // 2, 625, True)


def draw_end_overlay(surface, won):
    overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
    overlay.fill((5, 8, 18, 190))
    surface.blit(overlay, (0, 0))
    title = "STAGE CLEAR!" if won else "GAME OVER"
    color = (120, 235, 160) if won else (255, 110, 100)
    draw_text(surface, title, BIG, color, SCREEN_W // 2, SCREEN_H // 2 - 35, True)
    draw_text(surface, "Enter: 스테이지 선택으로  |  R: 다시 시작", FONT, WHITE, SCREEN_W // 2, SCREEN_H // 2 + 28, True)


# ---------------------------------------------------------------------------
# Main game controller
# ---------------------------------------------------------------------------

class Game:
    def __init__(self):
        self.screen = screen
        self.selected_stage = 0
        self.phase = "menu"
        self.world = None
        self.player = None
        self.camera_x = 0.0
        self.selected_type = "normal"
        self.shape = random.choice(SHAPES)
        self.rotation = 0
        self.pieces_left = PIECES
        self.placed_count = 0
        self.stage_start_time = 0.0
        self.build_cursor_tx = 8
        self.build_cursor_ty = GROUND_ROW - 5
        self.build_move_timer = 0.0
        self.elapsed = 0.0

    def load_stage(self, index):
        self.selected_stage = index
        self.world = World(STAGES[index])
        self.player = Player(2 * TILE, self.stage_start_y(index) * TILE)
        self.camera_x = 0
        self.phase = "build"
        self.selected_type = "normal"
        self.shape = random.choice(SHAPES)
        self.rotation = 0
        self.pieces_left = PIECES
        self.placed_count = 0
        self.build_cursor_tx = 8
        self.build_cursor_ty = GROUND_ROW - 5
        self.build_move_timer = 0.0
        self.elapsed = 0.0

    def stage_start_y(self, index):
        return STAGES[index].get("start_y", GROUND_ROW - 3)

    def current_cells_at(self, tx, ty):
        return [(tx + dx, ty + dy) for dx, dy in self.shape]

    def nudge_cursor(self, dx, dy):
        self.build_cursor_tx = max(1, min(self.world.length - 5, self.build_cursor_tx + dx))
        self.build_cursor_ty = max(2, min(GROUND_ROW - 1, self.build_cursor_ty + dy))

    def start_play(self):
        self.phase = "play"
        self.player.respawn(self.stage_start_y(self.selected_stage) * TILE)
        self.stage_start_time = pygame.time.get_ticks() / 1000

    def handle_event(self, event):
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()

        if self.phase == "menu":
            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_RIGHT, pygame.K_d):
                    self.selected_stage = (self.selected_stage + 1) % len(STAGES)
                elif event.key in (pygame.K_LEFT, pygame.K_a):
                    self.selected_stage = (self.selected_stage - 1) % len(STAGES)
                elif event.key == pygame.K_DOWN:
                    self.selected_stage = (self.selected_stage + 3) % len(STAGES)
                elif event.key == pygame.K_UP:
                    self.selected_stage = (self.selected_stage - 3) % len(STAGES)
                elif event.key == pygame.K_RETURN:
                    self.load_stage(self.selected_stage)

        elif self.phase == "build":
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.phase = "menu"
                elif event.key == pygame.K_RETURN:
                    self.start_play()
                elif event.key == pygame.K_SPACE:
                    cells = self.current_cells_at(self.build_cursor_tx, self.build_cursor_ty)
                    if self.pieces_left > 0 and self.world.add_structure(cells, self.selected_type):
                        self.pieces_left -= 1
                        self.placed_count += 1
                        self.shape = random.choice(SHAPES)
                        if self.pieces_left == 0:
                            self.start_play()
                elif event.key == pygame.K_r:
                    self.shape = rotate_shape(self.shape)
                elif event.key == pygame.K_1:
                    self.selected_type = "normal"
                elif event.key == pygame.K_2:
                    self.selected_type = "bounce"
                elif event.key == pygame.K_3:
                    self.selected_type = "glass"
                elif event.key in (pygame.K_a, pygame.K_LEFT, pygame.K_d, pygame.K_RIGHT,
                                   pygame.K_w, pygame.K_UP, pygame.K_s, pygame.K_DOWN):
                    dx = int(event.key in (pygame.K_d, pygame.K_RIGHT)) - int(event.key in (pygame.K_a, pygame.K_LEFT))
                    dy = int(event.key in (pygame.K_s, pygame.K_DOWN)) - int(event.key in (pygame.K_w, pygame.K_UP))
                    self.nudge_cursor(dx, dy)
                    self.build_move_timer = CURSOR_FIRST_DELAY
                elif event.key == pygame.K_BACKSPACE:
                    self.world.remove_last_structure()
                    self.pieces_left = min(PIECES, self.pieces_left + 1)
                    self.placed_count = max(0, self.placed_count - 1)

        elif self.phase == "play":
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.phase = "menu"
                elif event.key == pygame.K_r:
                    self.load_stage(self.selected_stage)
                elif event.key == pygame.K_SPACE and not self.player.dead and not self.player.won:
                    if self.player.on_ground or self.player.jumps_left > 0:
                        self.player.vy = -395
                        self.player.on_ground = False
                        self.player.jumps_left = 0
                elif event.key in (pygame.K_a, pygame.K_LEFT, pygame.K_d, pygame.K_RIGHT):
                    if self.player.wall_mode:
                        self.player.wall_mode = False
                        self.player.wall_side = 0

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

    def draw(self, now):
        if self.phase == "menu":
            draw_menu(self.screen, self.selected_stage)
            return

        stage = STAGES[self.selected_stage]
        if self.phase == "build":
            cursor_screen_x = self.build_cursor_tx * TILE - self.camera_x
            if cursor_screen_x < 150:
                self.camera_x = max(0, self.build_cursor_tx * TILE - 150)
            elif cursor_screen_x > SCREEN_W - 150:
                self.camera_x = min(
                    self.world.length * TILE - SCREEN_W,
                    self.build_cursor_tx * TILE - (SCREEN_W - 150)
                )

            cells = self.current_cells_at(self.build_cursor_tx, self.build_cursor_ty)
            preview = (cells, self.pieces_left > 0 and self.world.can_place(cells), self.selected_type)
            draw_world(self.screen, self.world, self.camera_x, now, preview)
            draw_hud(self.screen, stage, "build", self.selected_type, self.pieces_left)
            draw_minimap(self.screen, self.world, self.camera_x, cursor_tx=self.build_cursor_tx)
            pygame.draw.rect(self.screen, (12, 18, 31), (SCREEN_W - 265, 65, 245, 105), border_radius=8)
            draw_text(self.screen, "블록 종류 (색상으로 구분)", SMALL, MUTED, SCREEN_W - 248, 78)
            draw_text(self.screen, "1 일반   2 튕김   3 유리", SMALL, WHITE, SCREEN_W - 248, 104)
            draw_text(self.screen, "WASD/방향키 꾹 누르기: 이동", SMALL, WHITE, SCREEN_W - 248, 130)
            draw_text(self.screen, "Space 배치 · R 회전 · Enter 조기 시작", SMALL, YELLOW, SCREEN_W - 248, 151)
        else:
            draw_world(self.screen, self.world, self.camera_x, now)
            draw_player(self.screen, self.player, self.camera_x, now)
            progress = self.player.x / (self.world.length * TILE)
            draw_hud(self.screen, stage, "play", self.selected_type, self.pieces_left,
                     progress, self.elapsed)
            draw_minimap(self.screen, self.world, self.camera_x, player=self.player)
            if self.player.dead:
                draw_end_overlay(self.screen, False)
            elif self.player.won:
                draw_end_overlay(self.screen, True)


def main():
    game = Game()
    running = True
    while running:
        dt = min(clock.tick(FPS) / 1000.0, 0.033)
        now = pygame.time.get_ticks() / 1000.0
        for event in pygame.event.get():
            game.handle_event(event)
        game.update(dt, now)
        game.draw(now)
        pygame.display.flip()


if __name__ == "__main__":
    main()