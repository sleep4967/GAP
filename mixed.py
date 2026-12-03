"""
공 플랫포머 + 테트로미노 사전 설치 데모 (pygame / pygame-ce)

[스킬 선택]  1·2·3 키 또는 클릭으로 선택 · Enter 시작
[배치 단계]  A/D 이동 · W 회전 · Space 낙하(설치) · Enter 배치 종료(출발)
[플레이 단계] A/D 이동 · Space 점프 · 벽타기: 벽 옆에서 방향키 1회로 고정 / 반대 방향키로 해제 · Space 상승 / Ctrl 하강
            Q 블록 파괴 · E 블록 생성 (선택한 스킬만)
[아이템]     기본 배치 없음. ITEM_PLACEMENTS 에 추가하거나 Game.add_item() 으로 배치
            djump = 공중 점프 1회용 / shield = 피해 1회 방어용
R: 재시작 · Esc: 종료
"""
#// [AI-assisted code] 시작
import math
import random
import sys
import pygame

# ------------------------------------------------------------------ 설정
T = 16                       # 타일(블록) 크기
COLS, ROWS = 80, 40          # 맵 가로 열 수, 세로 행 수 (타일 단위)
HUD_H = 90                   # 화면 아래 HUD 영역 높이(px)
W, H = COLS * T, ROWS * T + HUD_H  # 창 크기(px) = 맵 크기 + HUD

FPS = 60                     # 초당 프레임 수

GROUND_TOP = 30              # 땅이 시작되는 행
PITS = []                    # 구덩이 열 범위 목록(양끝 포함, 바닥에 가시). 지금은 없음. 예) [(10, 13)]
WALL_SPACING = 20            # 벽 사이 간격(열). 첫 벽은 이 열에서 시작
WALL_HEIGHT = 10             # 벽 높이(칸)
BUILD_MIN_COL = 4            # 설치 가능한 열 범위 (왼쪽 시작 지점 / 오른쪽 골 지역 제외)
GOAL_COL = 76                # 골(깃발) 지점 열 번호
BUILD_MAX_COL = GOAL_COL - 1 # 설치 가능한 가장 오른쪽 열 (골 바로 앞까지)
PIECE_COUNT = 5              # 시작 시 주어지는 구조물 개수

BALL = 12                    # 공 판정 크기
SPEED = 110                  # 좌우 최대 이동 속도(px/초)
ACCELERATION = SPEED / 0.2   # 0.2초 만에 최대 속도에 도달하는 가속도(px/초²) - 속도를 바꿔도 가속 시간은 유지
GRAVITY = 600               # 중력 가속도(px/초²)
JUMP_V = -255                # 점프 초기 속도 (음수 = 위쪽)
MAX_FALL = 400               # 낙하 속도 상한(px/초)
BOUNCE_SPEED = 320            # 노란 튕기기 블록의 반사 속도(px/초)
GLASS_BREAK_TIME = 1.0        # 투명 블록 접촉 후 소멸까지 걸리는 시간(초)
GLASS_BLINK_INTERVAL = 0.12   # 투명 블록 깜빡임 간격(초)
CLIMB_SPEED = 75            # 벽타기 중 상승/하강 속도(px/초)
MANTLE_V = -120              # 벽 꼭대기를 넘어갈 때의 작은 점프
MAX_HP = 1                   # 최대 체력
INVULN_TIME = 1.0            # 피격 후 무적 시간(초)
SPIKE_BOUNCE = -520          # 방어막이 가시를 막아줄 때 튕겨 오르는 속도
SPIKE_GRACE = 0.5            # 가시 튕김 직후 가시 판정을 무시하는 시간(초)

SPAWN_INTERVAL = 1.0         # 하늘에서 구조물이 떨어지는 주기(초)
FALL_SPEED = 220             # 구조물 낙하 속도(px/초)
WARN_TIME = 1.2              # 낙하 직전 경고 표시 시간
SIDE_BUMP_MAX = 4            # 낙하 블록이 공을 이 px 이하로만 걸쳐 스치면 '옆 접촉'으로 보고 옆으로 밀어냄(머리 접촉 아님)
SPAWN_MAX_HEIGHT = 18        # 구조물 생성 높이 상한: 플레이어보다 이 칸 수보다 높이 생성되지 않음
STAY_RANGE_COLS = 10         # 플레이어가 이 칸 수 안쪽 범위에서만 움직이면 '머무르는 중'으로 봄
STAY_RAMP = 4.0              # 머무른 시간이 이만큼(초)에 이르면 가까이 떨어질 확률이 최대치가 됨 (서서히 증가)
STAY_NEAR_MAX_PROB = 0.8     # 머무를 때 플레이어 가까이에 떨어질 확률의 최대치 (0~1)
STAY_NEAR_COLS = 4           # '가까이'의 기준: 구조물 중심이 플레이어 열에서 좌우 이 칸 이내
SPAWN_LEAD_COLS = 5          # 한 방향으로 계속 이동할 때 낙하 범위가 그 방향으로 최대 이동하는 칸 수
SPAWN_LEAD_RAMP = 1.5        # 같은 방향으로 이만큼(초) 계속 이동하면 최대치까지 이동 (천천히 늘어남)
SPAWN_RANGE_COLS = 15        # 구조물 생성 열 범위: 플레이어 기준 좌우 이 칸 수 안쪽으로만 생성

# --- 스킬
SKILL_SLOTS = 1              # 시작 전에 고를 수 있는 스킬 개수
SKILL_USES = 2               # 액티브 스킬(블록 파괴/생성)의 사용 가능 횟수 (스킬마다)
PASSIVE_JUMP_MULT = 0.7      # 패시브 더블점프 선택 시 점프 '높이' 배율 (속도는 제곱근으로 보정해 높이가 이 비율이 되게 함)
DESTROY_RANGE = 6 * T        # 블록 파괴 스킬의 최대 사거리(px)
HEAD_GRACE = 0.3             # 머리를 박은 뒤 '머리 블록'이 파괴 1순위로 유지되는 시간(초)

BG = (24, 28, 44)                     # 배경색
CLIMB_COLOR = (70, 190, 110, 255)     # 벽타기 가능한 초록 블록
PLAIN_COLOR = (120, 130, 165, 255)    # 벽타기 불가한 회색 블록
BOUNCE_COLOR = (240, 210, 90, 255)    # 닿으면 튕기는 노란 블록
GLASS_COLOR = (220, 220, 220, 120)    # 닿으면 사라지는 투명 블록
GROUND_COLOR = (96, 72, 52, 255)      # 땅 색(갈색)
CEILING_COLOR = (135, 206, 235, 120)  # 천장 색(하늘색)
JUMP_COLOR = (110, 216, 230, 120)     # 밟으면 점프하는 블록
CREATE_COLOR = (130, 215, 240, 255)   # 블록 생성 스킬로 만든 블록
CLIMB_BORDER = (0, 120, 40, 185)
PLAIN_BORDER = (50, 60, 95, 185)
BOUNCE_BORDER = (170, 140, 20, 185)
GLASS_BORDER = (190, 160, 230, 185)
GROUND_BORDER = (70, 50, 36, 185)
CEILING_BORDER = (135, 206, 235, 120)
JUMP_BORDER = (20, 20, 20, 255)
CREATE_BORDER = (50, 130, 165, 255)
WALL_COLOR = (140, 75, 130, 255)      # 맵 기본 벽 (보라색) - 낙하 블록이 통과함
WALL_BORDER = (75, 35, 70, 255)
GROUND = ("ground", GROUND_COLOR, False, "normal")  # 타일 튜플: (종류, 색, 벽타기 가능 여부, 특수 효과)
SPIKE = ("spike", (225, 60, 60), False)  # 가시 타일(닿으면 즉사), 같은 형식

# --- 아이템 (기본으로는 배치하지 않음)
# 배치하려면 아래 목록에 (종류, 열, 행)을 추가하세요. 예) [("shield", 20, 29), ("djump", 35, 27)]
# 종류: "djump"(공중 점프 1회) / "shield"(피해 1회 방어). 행 29 = 땅 바로 위 칸
ITEM_PLACEMENTS = []
ITEM_COLORS = {"djump": (255, 215, 70), "shield": (90, 210, 255)}
ITEM_NAMES = {"djump": "더블점프", "shield": "방어막"}

# 스킬 정의
SKILL_ORDER = ["passive_jump", "destroy", "create"]
SKILLS = {
    "passive_jump": dict(
        name="더블점프", short="더블점프", key=None, active=False, color=(185, 160, 255),
        desc=["점프 높이가 0.7배로 줄어드는 대신", "공중에서 한 번 더 점프할 수 있다", "(착지하거나 벽에 붙으면 다시 충전)"]),
    "destroy": dict(
        name="블록 파괴", short="블록 파괴", key="Q", active=True, color=(255, 110, 100),
        desc=[f"블록 한 칸을 부순다 (사거리 {DESTROY_RANGE // T}칸)", "우선순위: 1 머리에 닿은 블록",
              "2 옆에 붙은 블록 · 3 가장 가까운 블록"]),
    "create": dict(
        name="블록 생성", short="블록 생성", key="E", active=True, color=(120, 210, 235),
        desc=["캐릭터 바로 밑에 블록 한 칸 생성", "이미 밑에 블록이 있으면 사용 불가"]),
}

# 테트로미노 7종: (x, y) 칸 오프셋 목록
SHAPES = {
    "I": [(0, 0), (1, 0), (2, 0), (3, 0)],
    "O": [(0, 0), (1, 0), (0, 1), (1, 1)],
    "T": [(0, 0), (1, 0), (2, 0), (1, 1)],
    "S": [(1, 0), (2, 0), (0, 1), (1, 1)],
    "Z": [(0, 0), (1, 0), (1, 1), (2, 1)],
    "J": [(0, 0), (0, 1), (1, 1), (2, 1)],
    "L": [(2, 0), (0, 1), (1, 1), (2, 1)],
}


# ------------------------------------------------------------------ 유틸
# 칸 좌표 목록을 시계방향 90° 회전하고, 최소 좌표가 (0, 0)이 되도록 평행이동해 반환
def rotate_cells(cells):
    rot = [(-y, x) for x, y in cells]
    mx = min(x for x, _ in rot)
    my = min(y for _, y in rot)
    return [(x - mx, y - my) for x, y in rot]

# 한글이 지원되는 시스템 폰트를 우선순위대로 찾아 지정 크기의 폰트를 생성
def load_font(size):
    return pygame.font.SysFont("malgungothic,nanumgothic,applegothic,notosanscjkkr,arial", size)

# 격자의 (r행, c열) 칸 반환. 범위 밖: 좌우·아래는 벽(GROUND), 위는 None(하늘)
def cell_at(grid, r, c):
    if c < 0 or c >= COLS or r >= ROWS:
        return GROUND            # 맵 좌우/아래 바깥은 벽
    if r < 0:
        return None              # 위쪽은 열린 하늘
    return grid[r][c]

# 통과할 수 없는 칸인지 판정 (비어 있지 않고 가시가 아니면 고체)
def cell_kind(cell):
    return cell.kind if hasattr(cell, "kind") else cell[0]


def cell_has_effect(cell, effect):
    if hasattr(cell, "effects"):
        return effect in cell.effects
    if effect == "climb":
        return cell[2] if len(cell) > 2 else False
    return len(cell) > 3 and cell[3] == effect


def cell_group_id(cell):
    return cell.group_id if hasattr(cell, "group_id") else (cell[4] if len(cell) > 4 else None)


def is_solid(cell):
    return cell is not None and cell_kind(cell) != "spike"


# 맵의 고정 벽 칸인지 (낙하하는 구조물은 벽을 통과함)
def is_wall(cell):
    return getattr(cell, "wall", False)


# 낙하하는 구조물이 멈춰 서게 되는 칸인지 (비어 있지 않고 벽이 아닌 칸)
def stops_falling(cell):
    return cell is not None and not is_wall(cell)


# 스킬로 부수거나 만들 수 있는 '블록' 칸인지 (땅·가시 제외)
def is_block(cell):
    return cell is not None and cell_kind(cell) == "block"

# 사각형(x, y, w, h)이 걸친 타일 범위를 (첫 열, 끝 열, 첫 행, 끝 행)으로 반환
def span(x, y, w, h):
    return int(x // T), int((x + w - 0.001) // T), int(y // T), int((y + h - 0.001) // T)

# 땅과 구덩이(바닥 가시 포함)가 채워진 초기 맵 격자 생성
def make_grid():
    grid = [[None] * COLS for _ in range(ROWS)]
    for r in range(GROUND_TOP, ROWS):
        for c in range(COLS):
            grid[r][c] = GROUND
    for a, b in PITS:
        for c in range(a, b + 1):
            for r in range(GROUND_TOP, ROWS):
                grid[r][c] = None
            grid[ROWS - 1][c] = SPIKE      # 구덩이 바닥의 즉사 함정
    # 벽: WALL_SPACING열마다 땅 위로 WALL_HEIGHT칸 높이. 아무 기능 없는 보라색 벽 (벽타기 불가, 낙하하는 블록은 통과, 블록 파괴 스킬로는 부술 수 있음)
    for c in range(WALL_SPACING, GOAL_COL, WALL_SPACING):
        for r in range(GROUND_TOP - WALL_HEIGHT, GROUND_TOP):
            grid[r][c] = Tile("wall", wall=True)
    return grid


# 블록 한 칸을 지정된 내부 색상과 테두리 색상으로 그린다.
def draw_cell(surf, x, y, color, border_color, climb, size=T):
    rect = pygame.Rect(int(x), int(y), size, size)
    pygame.draw.rect(surf, color, rect)
    pygame.draw.rect(surf, border_color, rect, 2)
    if climb:
        n = max(4, size // 6)
        for i in range(1, 4):
            yy = rect.y + i * size // 4
            pygame.draw.line(surf, (225, 255, 225), (rect.x + 2, yy), (rect.x + 2 + n, yy), 2)
            pygame.draw.line(surf, (225, 255, 225), (rect.right - 3 - n, yy), (rect.right - 3, yy), 2)

#구조물 칸을 그린다. 투명 블록은 알파값을 실제 화면에 반영한다.
def draw_piece_cell(surf, x, y, tile, size=T):
    if cell_has_effect(tile, "glass"):
        rect = pygame.Rect(int(x), int(y), size, size)
        overlay = pygame.Surface((size, size), pygame.SRCALPHA)
        overlay.fill(tile.color)
        surf.blit(overlay, rect.topleft)
        pygame.draw.rect(surf, GLASS_BORDER, rect, max(1, size // 10))
    else:
        draw_cell(surf, x, y, tile.color, tile.border_color, cell_has_effect(tile, "climb"), size)


# ------------------------------------------------------------------ 이펙트(파티클)
# 스킬 사용/획득 시 보여줄 간단한 파티클: 점(dot) · 퍼지는 링(ring) · 떠오르는 글자(text)
class Particle:
    def __init__(self, kind, x, y, color, life, vx=0.0, vy=0.0, size=2, grav=0.0,
                 r0=0, r1=0, text=""):
        self.kind, self.x, self.y, self.color = kind, x, y, color
        self.life, self.age = life, 0.0
        self.vx, self.vy, self.size, self.grav = vx, vy, size, grav
        self.r0, self.r1, self.text = r0, r1, text

    def update(self, dt):
        self.age += dt
        self.vy += self.grav * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        return self.age < self.life

    def draw(self, surf, font):
        t = min(1.0, self.age / self.life)
        alpha = int(255 * (1 - t))
        if self.kind == "dot":
            s = self.size * 2 + 2
            tmp = pygame.Surface((s, s), pygame.SRCALPHA)
            pygame.draw.circle(tmp, (*self.color, alpha), (s // 2, s // 2), self.size)
            surf.blit(tmp, (self.x - s // 2, self.y - s // 2))
        elif self.kind == "ring":
            r = int(self.r0 + (self.r1 - self.r0) * t)
            s = r * 2 + 6
            tmp = pygame.Surface((s, s), pygame.SRCALPHA)
            pygame.draw.circle(tmp, (*self.color, alpha), (s // 2, s // 2), r, 2)
            surf.blit(tmp, (self.x - s // 2, self.y - s // 2))
        else:  # text
            img = font.render(self.text, True, self.color)
            img.set_alpha(alpha)
            surf.blit(img, img.get_rect(center=(self.x, self.y)))


FX = []


def spawn_burst(x, y, color, n=14, speed=130, size=(1, 3)):
    for _ in range(n):
        a = random.uniform(0, math.tau)
        s = random.uniform(0.3, 1.0) * speed
        FX.append(Particle("dot", x, y, color[:3], random.uniform(0.35, 0.7),
                           math.cos(a) * s, math.sin(a) * s,
                           size=random.randint(*size), grav=200))


def spawn_ring(x, y, color, r0=4, r1=24, life=0.4):
    FX.append(Particle("ring", x, y, color[:3], life, r0=r0, r1=r1))


def spawn_text(x, y, text, color):
    FX.append(Particle("text", x, y, color[:3], 1.0, vy=-30, text=text))


def update_fx(dt):
    FX[:] = [p for p in FX if p.update(dt)]


def draw_fx(surf, font):
    for p in FX:
        p.draw(surf, font)


# 스킬 아이콘 (선택 카드 / HUD 공용)
def draw_skill_icon(surf, sid, cx, cy, r):
    col = SKILLS[sid]["color"]
    w = max(2, r // 8)
    pygame.draw.circle(surf, (20, 24, 40), (cx, cy), r + 4)
    pygame.draw.circle(surf, col, (cx, cy), r + 4, max(2, w))
    if sid == "passive_jump":
        for off in (-r * 0.3, r * 0.3):
            pts = [(cx - r * 0.6, cy + off + r * 0.25), (cx, cy + off - r * 0.35), (cx + r * 0.6, cy + off + r * 0.25)]
            pygame.draw.lines(surf, col, False, pts, w + 1)
    elif sid == "destroy":
        q = r * 0.5
        pygame.draw.rect(surf, col, (int(cx - q), int(cy - q), int(q * 2), int(q * 2)), w)
        pygame.draw.line(surf, col, (cx - q, cy - q), (cx + q, cy + q), w)
        pygame.draw.line(surf, col, (cx + q, cy - q), (cx - q, cy + q), w)
    else:
        q = r * 0.5
        pygame.draw.rect(surf, col, (int(cx - q), int(cy - q), int(q * 2), int(q * 2)), w)
        pygame.draw.line(surf, col, (cx - q * 0.6, cy), (cx + q * 0.6, cy), w + 1)
        pygame.draw.line(surf, col, (cx, cy - q * 0.6), (cx, cy + q * 0.6), w + 1)


# ------------------------------------------------------------------ 아이템
# 맵에 놓이는 획득형 아이템 한 개 (열/행은 타일 좌표)
class Item:
    def __init__(self, kind, col, row):
        self.kind, self.col, self.row = kind, col, row

    @property
    def rect(self):
        return pygame.Rect(self.col * T, self.row * T, T, T)


# 아이템 아이콘 (맵 / HUD 공용). active=False면 회색
def draw_item_icon(surf, kind, cx, cy, r, active=True):
    base = ITEM_COLORS[kind] if active else (90, 90, 100)
    pygame.draw.circle(surf, (20, 24, 40), (cx, cy), r + 2)
    pygame.draw.circle(surf, base, (cx, cy), r + 2, 2)
    if kind == "djump":      # 위쪽 화살표 두 개
        for off in (-r * 0.35, r * 0.35):
            pts = [(cx - r * 0.55, cy + off + r * 0.2), (cx, cy + off - r * 0.35), (cx + r * 0.55, cy + off + r * 0.2)]
            pygame.draw.lines(surf, base, False, pts, 2)
    else:                    # 방패
        pts = [(cx - r * 0.65, cy - r * 0.55), (cx + r * 0.65, cy - r * 0.55),
               (cx + r * 0.65, cy + r * 0.05), (cx, cy + r * 0.7), (cx - r * 0.65, cy + r * 0.05)]
        pygame.draw.polygon(surf, base, pts)


# 맵 위 아이템: 둥둥 떠다니며 빛난다
def draw_item(surf, it, t):
    color = ITEM_COLORS[it.kind]
    cx = it.col * T + T // 2
    cy = it.row * T + T // 2 + math.sin(t * 3 + it.col) * 2
    pulse = 0.5 + 0.5 * math.sin(t * 4 + it.col)
    glow = pygame.Surface((40, 40), pygame.SRCALPHA)
    pygame.draw.circle(glow, (*color, int(40 + 50 * pulse)), (20, 20), int(11 + 3 * pulse))
    surf.blit(glow, (cx - 20, cy - 20))
    draw_item_icon(surf, it.kind, int(cx), int(cy), 5)


# ------------------------------------------------------------------ 타일 및 구조물
# 타일 종류별 기본 외형과 특성
TILE_TYPES = {
    "normal": {"color": PLAIN_COLOR, "border": PLAIN_BORDER, "effects": ()},
    "climb": {"color": CLIMB_COLOR, "border": CLIMB_BORDER, "effects": ("climb",)},
    "bounce": {"color": BOUNCE_COLOR, "border": BOUNCE_BORDER, "effects": ("bounce",)},
    "glass": {"color": GLASS_COLOR, "border": GLASS_BORDER, "effects": ("glass",)},
    "jump": {"color": JUMP_COLOR, "border": JUMP_BORDER, "effects": ("jump",)},
    "created": {"color": CREATE_COLOR, "border": CREATE_BORDER, "effects": ()},   # 블록 생성 스킬 전용
    "wall": {"color": WALL_COLOR, "border": WALL_BORDER, "effects": ()},          # 맵 기본 벽 전용
}


# 맵의 한 칸을 구성하는 독립적인 1x1 타일 객체
class Tile:
    def __init__(self, tile_type="normal", group_id=None, wall=False):
        config = TILE_TYPES[tile_type]
        self.wall = wall            # True면 맵의 고정 벽: 낙하하는 구조물이 통과함
        self.kind = "block"
        self.tile_type = tile_type
        self.color = config["color"]
        self.border_color = config["border"]
        self.effects = frozenset(config["effects"])
        self.group_id = group_id


# 여러 Tile 객체를 모아 테트로미노 형태를 만드는 조립 단위
class Piece:
    def __init__(self):
        self.name = random.choice(list(SHAPES))
        self.cells = list(SHAPES[self.name])
        for _ in range(random.randint(0, 3)):
            self.rotate()

        self.group_id = random.getrandbits(64)
        tile_type = random.choices(
            ["normal", "climb", "bounce", "glass", "jump"],
            weights=[20, 20, 20, 20, 20], k=1
        )[0]
        self.tiles = {
            (x, y): Tile(tile_type, self.group_id)
            for x, y in self.cells
        }

    # 시계방향 90° 회전. 이미 타일이 만들어진 경우 타일 좌표도 함께 회전
    def rotate(self):
        old_cells = self.cells
        rotated = [(-y, x) for x, y in old_cells]
        min_x = min(x for x, _ in rotated)
        min_y = min(y for _, y in rotated)
        self.cells = [(x - min_x, y - min_y) for x, y in rotated]

        if hasattr(self, "tiles"):
            rotated_tiles = {}
            for (x, y), tile in self.tiles.items():
                nx, ny = -y, x
                rotated_tiles[(nx - min_x, ny - min_y)] = tile
            self.tiles = rotated_tiles

    def tile_at(self, x, y):
        return self.tiles[(x, y)]

    @property
    def width(self):
        return max(x for x, _ in self.cells) + 1

    @property
    def height(self):
        return max(y for _, y in self.cells) + 1


# 낙하 중인 구조물: 구조물, 떨어지는 열, 현재 y 픽셀 위치를 보관
class Falling:
    def __init__(self, piece, col, y=None):
        self.piece = piece
        self.col = col
        self.y = -piece.height * T if y is None else y   # 기본은 화면 위에서 시작
        self.prev_y = self.y            # 이번 프레임 이동 전 위치(플랫폼 착지 판정용)


# ------------------------------------------------------------------ 공
# 플레이어 공: 위치·속도·체력 상태와 이동/충돌/벽타기/점프/그리기 처리
class Ball:
    # 생성하면서 초기 상태로 리셋
    def __init__(self):
        self.reset()

    # 시작 위치(왼쪽 땅 위)·속도·체력·점프 횟수 등 상태 초기화
    def reset(self):
        self.x = 1 * T + (T - BALL) / 2
        self.y = GROUND_TOP * T - BALL
        self.vx = self.vy = 0.0
        self.on_ground = True
        self.jumps_left_max = 1
        self.jumps_left = self.jumps_left_max
        self.cling_dir = 0
        self.hp = MAX_HP
        self.invuln = 0.0
        self.bounce_x_timer = 0.0
        self.dead = False
        self.passive_jump = False    # 스킬: 패시브 더블점프
        self.jump_mult = 1.0         # 점프력 배율
        self.head_cell = None        # 점프하다 머리를 박은 블록 칸
        self.head_timer = 0.0
        self.has_djump = False       # 아이템: 공중 추가 점프 1회(일회용)
        self.has_shield = False      # 아이템: 피해 1회 방어
        self.spike_grace = 0.0

    # 패시브 더블점프 적용/해제: 점프 높이 0.7배, 점프 가능 횟수 2회(지상 1회 + 공중 1회)
    def set_passive_jump(self, on):
        self.passive_jump = on
        # 점프 높이는 초기 속도의 제곱에 비례하므로, 높이가 PASSIVE_JUMP_MULT배가 되도록 속도 배율은 제곱근을 쓴다
        self.jump_mult = math.sqrt(PASSIVE_JUMP_MULT) if on else 1.0
        self.jumps_left_max = 2 if on else 1
        self.jumps_left = self.jumps_left_max

    # 아이템 획득. 같은 능력을 이미 갖고 있으면 False(획득 안 됨)
    def give(self, kind):
        if kind == "djump":
            if self.has_djump:
                return False
            self.has_djump = True
        else:
            if self.has_shield:
                return False
            self.has_shield = True
        return True

    # 방어막 파괴 이펙트
    def break_shield(self):
        self.has_shield = False
        cx, cy = self.center
        spawn_ring(cx, cy, ITEM_COLORS["shield"], 6, 32, 0.45)
        spawn_burst(cx, cy, ITEM_COLORS["shield"], 18, 170)
        spawn_text(cx, cy - 18, "방어!", (170, 235, 255))

    # 현재 위치의 판정용 사각형
    @property
    def rect(self):
        return pygame.Rect(int(self.x), int(self.y), BALL, BALL)

    @property
    def center(self):
        return self.x + BALL / 2, self.y + BALL / 2

    # --- 충돌
    # 공과 겹쳐 있는 고체 칸들의 (행, 열) 목록 반환
    def solid_cells(self, grid):
        c0, c1, r0, r1 = span(self.x, self.y, BALL, BALL)
        return [(r, c) for r in range(r0, r1 + 1) for c in range(c0, c1 + 1)
                if is_solid(cell_at(grid, r, c))]

    # x축 이동 및 고체 충돌. 노란 블록은 접촉한 면의 반대 방향으로 반사
    def move_x(self, grid, dx):
        self.x += dx
        hits = self.solid_cells(grid)
        if hits:
            bounce_hit = any(
                cell_at(grid, r, c) is not None
                and cell_has_effect(cell_at(grid, r, c), "bounce")
                for r, c in hits
            )
            if dx > 0:
                self.x = min(c for _, c in hits) * T - BALL
                self.vx = -BOUNCE_SPEED if bounce_hit else 0
                self.bounce_x_timer = 0.18 if bounce_hit else 0.0
            elif dx < 0:
                self.x = (max(c for _, c in hits) + 1) * T
                self.vx = BOUNCE_SPEED if bounce_hit else 0
                self.bounce_x_timer = 0.18 if bounce_hit else 0.0

    # y축 이동 및 충돌 보정. 낙하 구조물은 윗면만 밟을 수 있는 일방향 발판
    def move_y(self, grid, dy, platforms=None):
        old_y = self.y
        self.y += dy
        hits = self.solid_cells(grid)
        if hits:
            bounce_hit = any(
                cell_at(grid, r, c) is not None
                and cell_has_effect(cell_at(grid, r, c), "bounce")
                for r, c in hits
            )
            if dy > 0:
                self.y = min(r for r, _ in hits) * T - BALL
                self.on_ground = True
                jump_hit = any(
                    cell_at(grid, r, c) is not None
                    and cell_has_effect(cell_at(grid, r, c), "jump")
                    for r, c in hits
                )
                self.vy = -BOUNCE_SPEED if bounce_hit or jump_hit else 0
            elif dy < 0:
                top = max(r for r, _ in hits)
                self.y = (top + 1) * T
                self.vy = BOUNCE_SPEED if bounce_hit else 0
                # 머리를 박은 블록 기억 (블록 파괴 스킬 1순위 대상)
                bumped = [(r, c) for r, c in hits
                          if r == top and is_block(cell_at(grid, r, c))]
                if bumped:
                    cx = self.x + BALL / 2
                    self.head_cell = min(bumped, key=lambda rc: abs(rc[1] * T + T / 2 - cx))
                    self.head_timer = HEAD_GRACE

        # 낙하 중인 구조물은 위에서 내려와 닿을 때만 밟을 수 있음
        if dy > 0 and platforms:
            old_bottom = old_y + BALL
            new_bottom = self.y + BALL
            candidates = []
            ball_left, ball_right = self.x, self.x + BALL
            for platform in platforms:
                rect, old_top = platform
                horizontal_overlap = ball_right > rect.left and ball_left < rect.right
                crossed_top = old_bottom <= old_top + 1 and new_bottom >= rect.top
                if horizontal_overlap and crossed_top:
                    candidates.append(rect.top)
            if candidates:
                platform_top = min(candidates)
                if not hits or platform_top - BALL < self.y:
                    self.y = platform_top - BALL
                    self.vy = 0
                    self.on_ground = True

    # 머리를 박았거나 머리에 닿아 있는 블록 칸 (없으면 None)
    def head_target(self, grid):
        if self.head_timer > 0 and self.head_cell:
            if is_block(cell_at(grid, *self.head_cell)):
                return self.head_cell
        r = int((self.y - 2) // T)
        if r < 0:
            return None
        c0, c1, _, _ = span(self.x, self.y, BALL, BALL)
        cx = self.x + BALL / 2
        cands = [(r, c) for c in range(c0, c1 + 1) if is_block(cell_at(grid, r, c))]
        return min(cands, key=lambda rc: abs(rc[1] * T + T / 2 - cx)) if cands else None

    # 공 좌/우에 맞닿아 있는 블록 칸 (벽타기 여부·블록 종류와 무관). 없으면 None
    # 양쪽 모두 닿아 있으면: 벽타기 방향 > 누르고 있는 방향 > 공 높이에 가까운 쪽
    def side_target(self, grid, pref=0):
        r0 = int(self.y // T)
        r1 = int((self.y + BALL - 0.001) // T)
        cy = self.y + BALL / 2
        found = {}
        for d in (-1, 1):
            px = self.x - 2 if d < 0 else self.x + BALL + 2
            c = int(px // T)
            cands = [(r, c) for r in range(r0, r1 + 1) if is_block(cell_at(grid, r, c))]
            if cands:
                found[d] = min(cands, key=lambda rc: abs(rc[0] * T + T / 2 - cy))
        if not found:
            return None
        for d in (self.cling_dir, pref):
            if d in found:
                return found[d]
        return min(found.values(), key=lambda rc: abs(rc[0] * T + T / 2 - cy))

    #d 방향(-1 왼쪽 / +1 오른쪽)에 밀착한 벽타기 가능 블록이 있는가
    def wall_climbable(self, grid, d):
        px = self.x - 1 if d < 0 else self.x + BALL + 1
        c = int(px // T)
        r0 = int(self.y // T)
        r1 = int((self.y + BALL - 0.001) // T)
        for r in range(r0, r1 + 1):
            cell = cell_at(grid, r, c)
            if cell and cell_kind(cell) == "block" and cell_has_effect(cell, "climb"):
                return True
        return False

    # 고체 안에 끼었을 때 위로 조금씩 밀어 올려 빠져나오게 함 (최대 300회)
    def unstuck(self, grid):
        n = 0
        while self.solid_cells(grid) and n < 300:
            self.y -= 2
            n += 1
        self.vy = 0

    # 피해 1 입음. 무적 시간 중이면 무시, 체력이 0이 되면 사망 처리
    def hurt(self):
        if self.invuln > 0:
            return
        if self.has_shield:              # 방어막이 피해를 대신 받고 사라짐
            self.invuln = INVULN_TIME
            self.break_shield()
            return
        self.hp -= 1
        self.invuln = INVULN_TIME
        if self.hp <= 0:
            self.dead = True

    # --- 입력/갱신
    # 좌우 입력 축 값: 왼쪽 -1 / 오른쪽 +1 / 입력 없음 또는 동시 입력 0
    @staticmethod
    def _axis(keys):
        left = keys[pygame.K_a] or keys[pygame.K_LEFT]
        right = keys[pygame.K_d] or keys[pygame.K_RIGHT]
        return int(bool(right)) - int(bool(left))

    # 방향키를 한 번 눌러 벽타기 모드를 켜거나, 반대 방향키로 해제
    def toggle_wall_climb(self, grid, direction):
        if self.cling_dir:
            if direction == -self.cling_dir:
                self.cling_dir = 0
                self.vx = 0
            return
        if self.wall_climbable(grid, direction):
            self.cling_dir = direction
            self.vx = 0
            self.vy = 0

    # 점프 키를 눌렀을 때 호출. 벽타기 모드에서는 Space가 상승 조작이므로 점프하지 않음
    # 패시브 더블점프를 선택했다면 점프력이 낮아지는 대신 공중에서 한 번 더 점프 가능
    def jump(self, grid, keys):
        if self.cling_dir:
            return
        if self.jumps_left > 0:
            self.vy = JUMP_V * self.jump_mult
            self.jumps_left -= 1
            self.on_ground = False
        elif self.has_djump:                        # 아이템 더블점프 (일회용)
            self.has_djump = False
            self.vy = JUMP_V * self.jump_mult
            cx, cy = self.center
            spawn_ring(cx, cy + BALL / 2, ITEM_COLORS["djump"], 3, 20, 0.35)
            for _ in range(10):
                FX.append(Particle("dot", cx + random.uniform(-5, 5), cy + BALL / 2,
                                   ITEM_COLORS["djump"][:3], random.uniform(0.3, 0.6),
                                   random.uniform(-40, 40), random.uniform(40, 120), size=random.randint(1, 2)))

    # 매 프레임 갱신: 고정된 벽타기 모드/이동/중력/충돌/가시 판정
    def update(self, dt, keys, grid, platforms=None):
        ax = self._axis(keys)
        space = keys[pygame.K_SPACE]
        ctrl = keys[pygame.K_LCTRL] or keys[pygame.K_RCTRL]
        self.invuln = max(0.0, self.invuln - dt)
        self.bounce_x_timer = max(0.0, self.bounce_x_timer - dt)
        self.head_timer = max(0.0, self.head_timer - dt)
        self.spike_grace = max(0.0, self.spike_grace - dt)

        if self.cling_dir and not self.wall_climbable(grid, self.cling_dir):
            self.cling_dir = 0

        # 방향키를 미리 누른 채 벽에 접근해도 벽타기 모드에 진입
        if not self.cling_dir and ax != 0 and self.wall_climbable(grid, ax):
            self.cling_dir = ax
            self.vx = 0
            self.vy = 0

        if self.cling_dir:
            self.vx = 0
            if space and not ctrl:
                self.vy = -CLIMB_SPEED
            elif ctrl and not space:
                self.vy = CLIMB_SPEED
            else:
                self.vy = 0
            # 벽에 붙어 있는 동안 점프 횟수 완전 충전 (벽에서 뗀 뒤 더블점프 소모 없이 점프 가능)
            self.jumps_left = self.jumps_left_max
        else:
            if self.bounce_x_timer <= 0:
                if ax != 0:
                    if ax * self.vx <= 0 or abs(self.vx) < SPEED:
                        self.vx += ax * ACCELERATION * dt
                        if ax * self.vx > SPEED:
                            self.vx = ax * SPEED
                elif self.vx != 0:
                    braking = ACCELERATION * dt
                    if abs(self.vx) <= braking:
                        self.vx = 0
                    else:
                        self.vx -= (1 if self.vx > 0 else -1) * braking
            self.vy = min(self.vy + GRAVITY * dt, MAX_FALL)

        was_ground = self.on_ground
        self.on_ground = False
        self.move_x(grid, self.vx * dt)
        self.move_y(grid, self.vy * dt, platforms)
        if was_ground and not self.on_ground:
            self.jumps_left = min(self.jumps_left, 1)
        if self.on_ground:
            self.jumps_left = self.jumps_left_max

        # 가시: 닿으면 즉사 (방어막이 있으면 1회 막고 위로 튕겨 나옴)
        touched = False
        c0, c1, r0, r1 = span(self.x + 4, self.y + 4, BALL - 8, BALL - 8)
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                cell = cell_at(grid, r, c)
                if cell and cell_kind(cell) == "spike":
                    touched = True
        if touched and self.spike_grace <= 0:
            if self.has_shield:
                self.break_shield()
                self.vy = SPIKE_BOUNCE
                self.spike_grace = SPIKE_GRACE
                self.invuln = INVULN_TIME
            else:
                self.dead = True

    # 공 그리기. 무적 중에는 깜빡이고, 벽에 붙어 있으면 붙은 쪽에 흰 선 표시
    # 아이템 능력을 갖고 있는 동안에만 해당 이펙트가 보인다 (스킬은 이펙트 없음)
    def draw(self, surf):
        t = pygame.time.get_ticks() / 1000.0
        cx, cy = int(self.x + BALL / 2), int(self.y + BALL / 2)

        if self.has_djump:                       # 아이템 더블점프: 노란 오라 + 날개 + 반짝이
            color = ITEM_COLORS["djump"]
            glow = pygame.Surface((48, 48), pygame.SRCALPHA)
            pulse = 0.5 + 0.5 * math.sin(t * 6)
            pygame.draw.circle(glow, (*color, int(35 + 35 * pulse)), (24, 24), int(14 + 3 * pulse))
            surf.blit(glow, (cx - 24, cy - 24))
            f = math.sin(t * 9) * 2.5
            for sd in (-1, 1):
                p1 = [(cx + sd * 5, cy), (cx + sd * (16 + f), cy - 6 - f), (cx + sd * (12 + f), cy - 1)]
                p2 = [(cx + sd * 5, cy + 2), (cx + sd * (13 + f), cy - 1), (cx + sd * (10 + f), cy + 5)]
                for poly in (p1, p2):
                    pygame.draw.polygon(surf, (255, 246, 175), poly)
                    pygame.draw.polygon(surf, (255, 195, 50), poly, 1)
            for i in range(3):
                a = t * 3 + i * math.tau / 3
                pygame.draw.circle(surf, (255, 255, 210),
                                   (int(cx + math.cos(a) * 9), int(cy - BALL // 2 - 5 + math.sin(a) * 3)), 1)

        if not (self.invuln > 0 and int(self.invuln * 10) % 2 == 0):
            pygame.draw.circle(surf, (255, 170, 40), (cx, cy), BALL // 2)
            pygame.draw.circle(surf, (255, 235, 160), (cx - 4, cy - 4), 4)
            pygame.draw.circle(surf, (150, 80, 10), (cx, cy), BALL // 2, 2)
            if self.cling_dir:
                xx = cx + self.cling_dir * (BALL // 2 + 1)
                pygame.draw.line(surf, (255, 255, 255), (xx, cy - 8), (xx, cy + 8), 3)

        if self.has_shield:                      # 아이템 방어막: 하늘색 구체 + 회전 하이라이트
            color = ITEM_COLORS["shield"]
            r = int(BALL // 2 + 7 + math.sin(t * 5))
            size = r * 2 + 8
            mid = size // 2
            tmp = pygame.Surface((size, size), pygame.SRCALPHA)
            pygame.draw.circle(tmp, (*color, 55), (mid, mid), r)
            pygame.draw.circle(tmp, (150, 230, 255, 220), (mid, mid), r, 2)
            rect = pygame.Rect(mid - r + 3, mid - r + 3, (r - 3) * 2, (r - 3) * 2)
            a = t * 2.5
            pygame.draw.arc(tmp, (255, 255, 255, 235), rect, a, a + 0.9, 2)
            pygame.draw.arc(tmp, (255, 255, 255, 150), rect, a + math.pi, a + math.pi + 0.5, 2)
            surf.blit(tmp, (cx - mid, cy - mid))


# ------------------------------------------------------------------ 게임
# 게임 전체 관리: 단계(select → build → play → dead/win) 전환, 입력, 갱신, 그리기, 메인 루프
class Game:
    # pygame 초기화, 창·폰트·반투명 표면(고스트/설치불가/골 지역/경고/암전) 준비 후 reset
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((W, H))
        pygame.display.set_caption("공 플랫포머 + 테트로미노 데모")
        self.clock = pygame.time.Clock()
        self.font = load_font(20)
        self.small = load_font(16)
        self.mid = load_font(30)
        self.big = load_font(56)

        self.ghost_tile = pygame.Surface((T, T), pygame.SRCALPHA)
        self.ghost_tile.fill((255, 255, 255, 70))
        self.nobuild = pygame.Surface((T, GROUND_TOP * T), pygame.SRCALPHA)
        self.nobuild.fill((0, 0, 0, 90))
        self.goal_zone = pygame.Surface(((COLS - GOAL_COL) * T, GROUND_TOP * T), pygame.SRCALPHA)
        self.goal_zone.fill((255, 220, 80, 35))
        self.warn_tile = pygame.Surface((T, 44), pygame.SRCALPHA)
        self.warn_tile.fill((255, 60, 60, 120))
        self.dim = pygame.Surface((W, ROWS * T), pygame.SRCALPHA)
        self.dim.fill((0, 0, 0, 150))
        self.selected = []            # 선택한 스킬 (재시작해도 유지)
        self.reset()

    # 게임 상태를 처음(스킬 선택 단계)으로 되돌림: 맵 재생성, 구조물 큐 생성 등
    def reset(self):
        FX.clear()
        self.grid = make_grid()
        self.ball = Ball()
        self.phase = "select"         # select / build / play / dead / win
        self.skill_uses = {}          # 액티브 스킬별 남은 사용 횟수
        self.queue = [Piece() for _ in range(PIECE_COUNT)]
        self.cur = self.queue.pop(0)
        self.cur_col = BUILD_MIN_COL + 4
        self.clamp_col()
        self.hold_dir = 0
        self.hold_t = 0.0
        self.falling = []
        self.pending = None
        self.stay_min = self.stay_max = None   # 머무름 판정: 최근 이동 범위(가로 px)의 양 끝
        self.stay_time = 0.0            # 같은 범위(STAY_RANGE_COLS칸) 안에서 머문 시간(초)
        self.run_dir = 0                # 플레이어가 지금 이동 중인 방향 (-1 왼쪽 / 0 정지 / +1 오른쪽)
        self.run_time = 0.0             # 같은 방향으로 계속 이동한 시간(초)
        self.pending_pos = None         # 다음 낙하 구조물의 확정된 생성 위치 (열, y). 경고 시작 시 한 번만 정해짐
        self.spawn_timer = 0.0
        self.time = 0.0
        self.glass_timers = {}          # 구조물 group_id: 접촉 후 경과 시간
        self.items = []                 # 맵 위 아이템 (기본: 없음)
        for kind, col, row in ITEM_PLACEMENTS:
            self.add_item(kind, col, row)

    # --- 아이템
    # 아이템을 (열, 행) 타일 위치에 배치. 예) game.add_item("shield", 20, 29)
    def add_item(self, kind, col, row):
        if kind not in ITEM_COLORS:
            raise ValueError(f"알 수 없는 아이템 종류: {kind}")
        self.items.append(Item(kind, col, row))

    # 블록이 아이템 위치를 덮으면 아이템을 위로 올려 계속 먹을 수 있게 유지
    def fix_items(self):
        for it in self.items:
            while it.row > 0 and is_solid(cell_at(self.grid, it.row, it.col)):
                it.row -= 1

    # 공과 겹친 아이템 획득 (이미 같은 능력이 있으면 그대로 남김)
    def collect_items(self):
        for it in self.items[:]:
            if it.rect.colliderect(self.ball.rect) and self.ball.give(it.kind):
                self.items.remove(it)
                color = ITEM_COLORS[it.kind]
                x, y = it.rect.center
                spawn_ring(x, y, color, 4, 28, 0.45)
                spawn_burst(x, y, color, 16, 140)
                spawn_text(x, y - 16, f"{ITEM_NAMES[it.kind]} 획득!", color)

    # --- 스킬 선택
    # 스킬 카드 3장의 화면 영역
    def card_rects(self):
        cw, ch, gap = 340, 330, 40
        left = (W - (len(SKILL_ORDER) * cw + (len(SKILL_ORDER) - 1) * gap)) // 2
        return {sid: pygame.Rect(left + i * (cw + gap), 150, cw, ch) for i, sid in enumerate(SKILL_ORDER)}

    # 스킬 선택/해제. SKILL_SLOTS를 넘으면 가장 먼저 고른 스킬이 빠짐
    def toggle_skill(self, sid):
        if sid in self.selected:
            self.selected.remove(sid)
        else:
            self.selected.append(sid)
            while len(self.selected) > SKILL_SLOTS:
                self.selected.pop(0)

    # 선택 확정: 사용 횟수 지급, 패시브 적용 후 배치 단계로
    def confirm_skills(self):
        self.skill_uses = {sid: SKILL_USES for sid in self.selected if SKILLS[sid]["active"]}
        self.ball.set_passive_jump("passive_jump" in self.selected)
        self.phase = "build"

    # --- 스킬 사용
    # 사거리 안에서 공과 가장 가까운 '블록' 칸 (땅·가시 제외)
    def nearest_block(self):
        bx, by = self.ball.center
        best, best_d = None, DESTROY_RANGE ** 2
        for r in range(ROWS):
            for c in range(COLS):
                if is_block(self.grid[r][c]):
                    d = (c * T + T / 2 - bx) ** 2 + (r * T + T / 2 - by) ** 2
                    if d <= best_d:
                        best, best_d = (r, c), d
        return best

    # 블록 파괴 대상: 1) 머리를 박은 블록 2) 몸 옆에 붙어 있는 블록 3) 가장 가까운 블록 -> ((r, c), 이유)
    def target_block(self):
        t = self.ball.head_target(self.grid)
        if t:
            return t, "head"
        t = self.ball.side_target(self.grid, Ball._axis(pygame.key.get_pressed()))
        if t:
            return t, "wall"
        t = self.nearest_block()
        return (t, "near") if t else (None, None)

    # 블록 생성 위치: 공이 차지한 맨 아랫줄의 바로 아래 칸. 이미 블록이 있거나 놓을 수 없으면 None
    def create_target(self):
        b = self.ball
        c0, c1, _, r1 = span(b.x, b.y, BALL, BALL)
        r = r1 + 1
        if r < 0 or r >= ROWS:
            return None
        for c in range(c0, c1 + 1):                 # 공 발밑에 이미 블록이 있으면 사용 불가
            if is_solid(cell_at(self.grid, r, c)):
                return None
        c = int((b.x + BALL / 2) // T)
        if not (0 <= c < COLS) or self.grid[r][c] is not None:
            return None
        return (r, c)

    # Q: 블록 파괴
    def use_destroy(self):
        if "destroy" not in self.selected:
            return
        bx, by = self.ball.center
        if self.skill_uses.get("destroy", 0) <= 0:
            spawn_text(bx, by - 16, "사용 횟수 없음", (180, 180, 190))
            return
        tgt, _ = self.target_block()
        if tgt is None:
            spawn_text(bx, by - 16, "범위 안에 블록 없음", (180, 180, 190))
            return
        r, c = tgt
        cell = self.grid[r][c]
        self.grid[r][c] = None
        self.skill_uses["destroy"] -= 1
        x, y = c * T + T / 2, r * T + T / 2
        col = SKILLS["destroy"]["color"]
        spawn_ring(x, y, col, 4, 24, 0.4)
        spawn_burst(x, y, cell.color, 16, 150, (1, 3))
        spawn_text(x, y - 16, "블록 파괴!", col)

    # E: 블록 생성
    def use_create(self):
        if "create" not in self.selected:
            return
        bx, by = self.ball.center
        if self.skill_uses.get("create", 0) <= 0:
            spawn_text(bx, by - 16, "사용 횟수 없음", (180, 180, 190))
            return
        tgt = self.create_target()
        if tgt is None:
            spawn_text(bx, by - 16, "여기엔 생성 불가", (180, 180, 190))
            return
        r, c = tgt
        self.grid[r][c] = Tile("created")
        self.fix_items()
        self.skill_uses["create"] -= 1
        x, y = c * T + T / 2, r * T + T / 2
        col = SKILLS["create"]["color"]
        spawn_ring(x, y, col, 4, 24, 0.4)
        spawn_burst(x, y, col, 12, 100, (1, 2))
        spawn_text(x, y + 18, "블록 생성!", col)

    # --- 배치 단계
    # 현재 구조물이 설치 가능 열 범위 안에 있도록 cur_col 보정
    def clamp_col(self):
        hi = BUILD_MAX_COL - self.cur.width + 1
        self.cur_col = max(BUILD_MIN_COL, min(hi, self.cur_col))

    # piece를 (row, col)에 놓을 수 있는지 검사 (설치 범위 안인지, 다른 칸과 안 겹치는지)
    def piece_fits(self, piece, col, row):
        for dx, dy in piece.cells:
            c, r = col + dx, row + dy
            if not (BUILD_MIN_COL <= c <= BUILD_MAX_COL) or r >= ROWS:
                return False
            if r >= 0 and stops_falling(self.grid[r][c]):   # 벽은 통과
                return False
        return True

    # 해당 열에서 piece를 떨어뜨렸을 때 멈추는 행 반환. 놓을 수 없으면 None
    def drop_row(self, piece, col):
        if not self.piece_fits(piece, col, 0):
            return None
        row = 0
        while self.piece_fits(piece, col, row + 1):
            row += 1
        return row

    # 현재 구조물을 바닥까지 떨어뜨려 격자에 고정하고 다음 구조물로 교체. 다 썼으면 플레이 시작
    def drop_current(self):
        row = self.drop_row(self.cur, self.cur_col)
        if row is None:
            return
        for dx, dy in self.cur.cells:
            if not is_wall(self.grid[row + dy][self.cur_col + dx]):   # 벽과 겹친 칸은 벽을 그대로 두고 그 칸의 블록은 사라짐
                self.grid[row + dy][self.cur_col + dx] = self.cur.tile_at(dx, dy)
        self.fix_items()
        if self.queue:
            self.cur = self.queue.pop(0)
            self.clamp_col()
        else:
            self.cur = None
            self.start_play()

    # 플레이 단계 시작: 구조물 큐 비우고 첫 낙하 구조물 예약(3초 뒤 첫 낙하)
    def start_play(self):
        self.cur = None
        self.queue = []
        self.phase = "play"
        self.spawn_timer = 3.0
        self.make_pending()

    # 배치 단계 좌우 이동 입력: 누르면 1칸, 계속 누르면 0.25초 뒤부터 0.05초 간격으로 반복 이동
    def build_input(self, dt):
        keys = pygame.key.get_pressed()
        d = int(bool(keys[pygame.K_d] or keys[pygame.K_RIGHT])) - int(bool(keys[pygame.K_a] or keys[pygame.K_LEFT]))
        if d == 0:
            self.hold_dir = 0
            return
        if d != self.hold_dir:
            self.hold_dir = d
            self.cur_col += d
            self.clamp_col()
            self.hold_t = 0.25
        else:
            self.hold_t -= dt
            if self.hold_t <= 0:
                self.cur_col += d
                self.clamp_col()
                self.hold_t = 0.05

    # --- 플레이 단계
    # 다음에 떨어뜨릴 구조물과 떨어질 열을 무작위로 예약
    def make_pending(self):
        self.pending = Piece()
        self.pending_pos = None

    # 플레이어의 이동 방향 추적: 같은 방향으로 계속 움직이면 시간이 쌓이고, 멈추거나 방향을 바꾸면 처음부터 다시 센다
    def track_run(self, dt):
        vx = self.ball.vx
        d = 0 if abs(vx) < 1.0 else (1 if vx > 0 else -1)
        if d != 0 and d == self.run_dir:
            self.run_time += dt
        else:
            self.run_dir = d
            self.run_time = 0.0

    # 머무름 추적: 플레이어의 가로 이동 범위가 STAY_RANGE_COLS칸 안쪽으로 유지되는 동안 시간이 쌓이고,
    # 범위를 벗어나면 현재 위치에서 처음부터 다시 센다
    def track_stay(self, dt):
        cx = self.ball.x + BALL / 2
        if self.stay_min is None:
            self.stay_min = self.stay_max = cx
        lo, hi = min(self.stay_min, cx), max(self.stay_max, cx)
        if hi - lo > STAY_RANGE_COLS * T:
            self.stay_min = self.stay_max = cx
            self.stay_time = 0.0
        else:
            self.stay_min, self.stay_max = lo, hi
            self.stay_time += dt

    # 이번 구조물이 플레이어 가까이에 떨어질 확률: 머문 시간에 비례해 0 -> STAY_NEAR_MAX_PROB
    def near_chance(self):
        return STAY_NEAR_MAX_PROB * min(1.0, self.stay_time / STAY_RAMP)

    # 낙하 범위가 플레이어 위치에서 이동 방향으로 밀리는 칸 수 (이동 시간에 따라 0 -> SPAWN_LEAD_COLS로 서서히 증가)
    def spawn_lead(self):
        if self.run_dir == 0:
            return 0
        return self.run_dir * round(SPAWN_LEAD_COLS * min(1.0, self.run_time / SPAWN_LEAD_RAMP))

    # 구조물이 생성될 수 있는 열 범위: (플레이어 열 + 이동 방향 보정) 기준 좌우 SPAWN_RANGE_COLS칸 안쪽(구조물 전체가 범위 안),
    # 그리고 설치 가능 열 범위 안. (맵 끝 등으로 범위가 비면 가장 가까운 유효 열로 대체)
    def spawn_col_range(self, piece):
        w = piece.width
        center = int((self.ball.x + BALL / 2) // T) + self.spawn_lead()
        lo = max(BUILD_MIN_COL, center - SPAWN_RANGE_COLS)
        hi = min(BUILD_MAX_COL - w + 1, center + SPAWN_RANGE_COLS - w + 1)
        if lo > hi:
            lo = hi = max(BUILD_MIN_COL, min(BUILD_MAX_COL - w + 1, center - w // 2))
        return lo, hi

    # 구조물 생성 높이(구조물 윗변의 y): 화면 위쪽이 기본이지만, 플레이어보다 SPAWN_MAX_HEIGHT칸보다 높으면 그 높이로 제한
    def spawn_y(self, piece):
        return max(-piece.height * T, self.ball.y - SPAWN_MAX_HEIGHT * T)

    # (col, y)에 구조물을 놓았을 때 기존 블록/땅/가시, 이미 떨어지는 구조물과 겹치지 않는가
    def spawn_free(self, piece, col, y):
        others = []
        for fp in self.falling:
            for dx, dy in fp.piece.cells:
                others.append(pygame.Rect((fp.col + dx) * T, int(fp.y) + dy * T, T, T))
        for dx, dy in piece.cells:
            c = col + dx
            top = y + dy * T
            for r in range(int(math.floor(top / T)), int(math.floor((top + T - 0.001) / T)) + 1):
                if 0 <= r < ROWS and stops_falling(self.grid[r][c]):
                    return False
            rect = pygame.Rect(c * T, int(top), T, T)
            if any(rect.colliderect(o) for o in others):
                return False
        return True

    # 생성 위치 결정: 플레이어 기준 높이/좌우 범위 안에서 기존 블록과 겹치지 않는 열을 무작위로 고른다.
    # 해당 높이에 빈 열이 없으면 한 칸씩 위로 올려서 다시 찾는다.
    def find_spawn(self, piece):
        lo, hi = self.spawn_col_range(piece)
        cols = list(range(lo, hi + 1))
        random.shuffle(cols)
        # 머무르는 중이면 확률적으로 플레이어 가까운 열(구조물 중심 기준 STAY_NEAR_COLS 이내)을 먼저 시도
        if cols and random.random() < self.near_chance():
            pc = (self.ball.x + BALL / 2) / T
            half = (piece.width - 1) / 2
            near = [c for c in cols if abs(c + half + 0.5 - pc) <= STAY_NEAR_COLS]
            cols = near + [c for c in cols if c not in near]
        y = self.spawn_y(piece)
        top_limit = -piece.height * T
        while True:
            for col in cols:
                if self.spawn_free(piece, col, y):
                    return col, y
            if y <= top_limit:
                break
            y = max(top_limit, y - T)
        return cols[0], top_limit            # 끝까지 못 찾으면 화면 맨 위에서 생성

    #낙하 갱신. 착지하면 격자에 고정하고 True 반환
    def step_falling(self, fp, dt):
        fp.prev_y = fp.y
        new_y = fp.y + FALL_SPEED * dt
        land_y = None
        for dx, dy in fp.piece.cells:
            c = fp.col + dx
            r = int((new_y + (dy + 1) * T) // T)
            if 0 <= r < ROWS and stops_falling(self.grid[r][c]):
                y_c = r * T - (dy + 1) * T
                land_y = y_c if land_y is None else min(land_y, y_c)
        if land_y is None:
            fp.y = new_y
            return False
        fp.y = land_y
        for dx, dy in fp.piece.cells:
            r = int(round((land_y + dy * T) / T))
            c = fp.col + dx
            if 0 <= r < ROWS and not is_wall(self.grid[r][c]):    # 벽과 겹친 칸은 벽을 그대로 두고 그 칸의 블록은 사라짐
                self.grid[r][c] = fp.piece.tile_at(dx, dy)
        self.fix_items()
        return True

    # 낙하(또는 방금 착지한) 블록 한 칸(rect)과 공이 겹쳤을 때의 처리. 가장 얕게 겹친 방향으로 공을 밀어낸다.
    #  - 블록이 머리 위에서 닿음: 공을 아래로 밀어 부딪힘(피해 없음). 밀린 곳이 땅/블록이라 위아래로 끼이면 피해
    #  - 블록이 옆에서 닿음: 공을 옆으로 밀어 부딪힘(피해 없음)
    #  - 블록 윗면 위에 서 있음: 발판으로 취급(착지한 블록이면 위로 올려 줌)
    def resolve_block_contact(self, rect, landed):
        b = self.ball
        br = b.rect
        if not br.colliderect(rect):
            return
        pen_d = rect.bottom - br.top          # 블록이 머리 위: 공을 아래로 밀어야 하는 깊이
        pen_l = br.right - rect.left          # 공을 왼쪽으로 밀어야 하는 깊이
        pen_r = rect.right - br.left          # 공을 오른쪽으로 밀어야 하는 깊이
        pen_u = br.bottom - rect.top          # 블록 윗면 위로 올려야 하는 깊이
        m = min(pen_d, pen_l, pen_r, pen_u)
        side_pen = min(pen_l, pen_r)

        if pen_u == m:                        # 블록 윗면 위에 서 있음 -> 발판 처리
            if landed:                        # 방금 착지한 블록의 윗면이면 그 위에 서게 함
                b.y = rect.top - BALL
                b.vy = min(b.vy, 0.0)
        elif pen_d == m and side_pen > SIDE_BUMP_MAX:   # 머리에 닿음 -> 아래로 밀려 부딪힘
            b.y = rect.bottom
            b.vy = max(b.vy, 0.0)
            hits = b.solid_cells(self.grid)
            if hits:                          # 아래가 땅/블록이면 위아래로 끼임 -> 피해
                b.y = min(r for r, _ in hits) * T - BALL
                b.vy = 0.0
                b.hurt()
        else:                                 # 옆에 닿음(얕게 스침 포함) -> 옆으로 밀려 부딪힘
            dx = -pen_l if pen_l <= pen_r else pen_r
            old_x = b.x
            b.x += dx
            if b.solid_cells(self.grid) and not landed:
                b.x = old_x                   # 벽에 막혀 밀 수 없으면 그대로 둠
            if (dx < 0 and b.vx > 0) or (dx > 0 and b.vx < 0):
                b.vx = 0.0

    # 플레이 단계 매 프레임 갱신: 낙하 구조물, 플레이어, 특수 블록 처리
    def update_play(self, dt):
        self.time += dt
        self.track_run(dt)
        self.track_stay(dt)

        self.spawn_timer -= dt
        # 낙하 경고가 시작되는 순간 생성 위치를 확정한다. 이후 플레이어가 움직여도 바뀌지 않는다.
        if self.pending and self.pending_pos is None and self.spawn_timer <= WARN_TIME:
            self.pending_pos = self.find_spawn(self.pending)
        if self.spawn_timer <= 0 and self.pending:
            if self.pending_pos is None:
                self.pending_pos = self.find_spawn(self.pending)
            col, y = self.pending_pos
            self.falling.append(Falling(self.pending, col, y))
            self.make_pending()
            self.spawn_timer = SPAWN_INTERVAL

        # 낙하 구조물을 이동시킨다. 이번 프레임에 바닥에 고정된 구조물은 별도 기록한다.
        landed_rects = []
        for fp in self.falling[:]:
            if self.step_falling(fp, dt):
                for dx, dy in fp.piece.cells:
                    r, c = int(round((fp.y + dy * T) / T)), fp.col + dx
                    if 0 <= r < ROWS and self.grid[r][c] is fp.piece.tile_at(dx, dy):   # 실제로 고정된 칸만 (벽과 겹쳐 사라진 칸 제외)
                        landed_rects.append(pygame.Rect(
                            (fp.col + dx) * T, int(fp.y) + dy * T, T, T
                        ))
                self.falling.remove(fp)

        # 아직 낙하 중인 구조물의 각 타일을 일방향 발판으로 전달
        platforms = []
        falling_rects = []
        for fp in self.falling:
            for dx, dy in fp.piece.cells:
                rect = pygame.Rect((fp.col + dx) * T, int(fp.y) + dy * T, T, T)
                old_rect = pygame.Rect((fp.col + dx) * T, int(fp.prev_y) + dy * T, T, T)
                platforms.append((rect, old_rect.top))
                falling_rects.append((rect, old_rect))

        # 이미 낙하 블록 위에 서 있었다면 블록의 이동량만큼 플레이어도 함께 이동
        ball_bottom = self.ball.y + BALL
        for i, (rect, old_top) in enumerate(platforms):
            if (self.ball.x + BALL > rect.left and self.ball.x < rect.right
                    and abs(ball_bottom - old_top) <= 2 and self.ball.vy >= 0):
                self.ball.y += rect.top - old_top
                # 이동한 플랫폼의 새 윗면을 기준으로 이번 프레임 착지 판정
                platforms[i] = (rect, rect.top)
                break

        keys = pygame.key.get_pressed()
        self.ball.update(dt, keys, self.grid, platforms)
        self.collect_items()

        # 낙하 중이거나 방금 착지한 블록과 공이 겹치면: 머리/옆에 닿는 것만으로는 피해가 없고 부딪혀 밀려난다.
        # 위(블록)와 아래(땅/블록) 양쪽에 동시에 닿아 끼였을 때만 피해를 입는다.
        for rect, _old_rect in falling_rects:
            self.resolve_block_contact(rect, landed=False)
        for rect in landed_rects:
            self.resolve_block_contact(rect, landed=True)
        if self.ball.solid_cells(self.grid):         # 그래도 고체 안에 박혀 있으면 위로 밀어내 빼냄(피해 없음)
            self.ball.unstuck(self.grid)

        # 투명 블록은 타일 하나가 아니라 해당 테트로미노 전체(group_id)에 타이머를 건다.
        c0, c1, r0, r1 = span(self.ball.x - 2, self.ball.y - 2, BALL + 4, BALL + 4)
        touched_glass_groups = set()
        for r in range(max(0, r0), min(ROWS - 1, r1) + 1):
            for c in range(max(0, c0), min(COLS - 1, c1) + 1):
                cell = self.grid[r][c]
                tile_rect = pygame.Rect(c * T, r * T, T, T)
                if (cell and hasattr(cell, "group_id") and cell_has_effect(cell, "glass")
                        and self.ball.rect.inflate(3, 3).colliderect(tile_rect)):
                    touched_glass_groups.add(cell.group_id)
        for group_id in touched_glass_groups:
            self.glass_timers.setdefault(group_id, 0.0)

        # 타이머가 끝난 유리 구조물은 같은 group_id를 가진 모든 타일을 한꺼번에 제거
        for group_id in list(self.glass_timers):
            self.glass_timers[group_id] += dt
            if self.glass_timers[group_id] >= GLASS_BREAK_TIME:
                for r in range(ROWS):
                    for c in range(COLS):
                        cell = self.grid[r][c]
                        if cell and hasattr(cell, "group_id") and cell.group_id == group_id:
                            self.grid[r][c] = None
                del self.glass_timers[group_id]

        if self.ball.dead:
            self.phase = "dead"
        elif self.ball.x + BALL / 2 >= GOAL_COL * T:
            self.phase = "win"

    # --- 그리기
    # 검정 그림자(1px 오프셋)를 깔아 읽기 쉽게 만든 텍스트 출력
    def text(self, s, font, pos, color=(255, 255, 255)):
        self.screen.blit(font.render(s, True, (0, 0, 0)), (pos[0] + 1, pos[1] + 1))
        self.screen.blit(font.render(s, True, color), pos)

    # 스킬 선택 화면: 카드 3장 + 선택 요약
    def draw_select(self):
        s = self.screen
        s.fill(BG)
        title = self.big.render("스킬 선택", True, (255, 255, 255))
        s.blit(title, title.get_rect(center=(W // 2, 70)))
        sub = self.font.render(f"1 · 2 · 3 키 또는 클릭으로 선택 (최대 {SKILL_SLOTS}개)", True, (200, 205, 225))
        s.blit(sub, sub.get_rect(center=(W // 2, 120)))
        for i, (sid, rect) in enumerate(self.card_rects().items()):
            sk = SKILLS[sid]
            col = sk["color"]
            sel = sid in self.selected
            fill = tuple(int(22 + v * 0.16) for v in col) if sel else (34, 38, 60)
            pygame.draw.rect(s, fill, rect, border_radius=14)
            pygame.draw.rect(s, col if sel else (70, 76, 104), rect, 4 if sel else 2, border_radius=14)
            self.text(str(i + 1), self.font, (rect.x + 16, rect.y + 12), col)
            draw_skill_icon(s, sid, rect.centerx, rect.y + 90, 34)
            name = self.mid.render(sk["name"], True, (255, 255, 255))
            s.blit(name, name.get_rect(center=(rect.centerx, rect.y + 170)))
            tag = "패시브" if not sk["active"] else f"{sk['key']} 키 · 사용 {SKILL_USES}회"
            tg = self.small.render(tag, True, col)
            s.blit(tg, tg.get_rect(center=(rect.centerx, rect.y + 204)))
            for j, line in enumerate(sk["desc"]):
                d = self.small.render(line, True, (215, 220, 235))
                s.blit(d, d.get_rect(center=(rect.centerx, rect.y + 238 + j * 22)))
            if sel:
                m = self.font.render("선택됨", True, col)
                s.blit(m, m.get_rect(center=(rect.centerx, rect.bottom - 20)))
        names = ", ".join(SKILLS[k]["name"] for k in self.selected) or "없음"
        f1 = self.font.render(f"선택한 스킬: {names}", True, (255, 255, 255))
        s.blit(f1, f1.get_rect(center=(W // 2, 530)))
        f2 = self.font.render("Enter 키로 시작", True, (255, 220, 120))
        s.blit(f2, f2.get_rect(center=(W // 2, 566)))

    # 배경, 땅/가시/설치된 블록, START·GOAL 표시 그리기
    def draw_world(self):
        s = self.screen
        s.fill(BG)
        s.blit(self.goal_zone, (GOAL_COL * T, 0))
        for r in range(ROWS):
            for c in range(COLS):
                cell = self.grid[r][c]
                if not cell:
                    continue
                x, y = c * T, r * T
                kind = cell_kind(cell)
                if kind == "ground":
                    pygame.draw.rect(s, cell[1], (x, y, T, T))
                    pygame.draw.rect(s, GROUND_BORDER, (x, y, T, T), 1)
                    if cell_at(self.grid, r - 1, c) is None:
                        pygame.draw.rect(s, (80, 170, 80), (x, y, T, 6))
                elif kind == "spike":
                    pygame.draw.polygon(s, cell[1], [(x + 2, y + T), (x + T // 2, y + 6), (x + T - 2, y + T)])
                else:
                    group_id = cell.group_id
                    if cell_has_effect(cell, "glass") and group_id in self.glass_timers:
                        elapsed = self.glass_timers[group_id]
                        if int(elapsed / GLASS_BLINK_INTERVAL) % 2 == 0:
                            continue
                    if cell_has_effect(cell, "glass"):
                        glass_surface = pygame.Surface((T, T), pygame.SRCALPHA)
                        glass_surface.fill(cell.color)
                        s.blit(glass_surface, (x, y))
                        pygame.draw.rect(s, GLASS_BORDER, (x, y, T, T), 1)
                    else:
                        draw_cell(s, x, y, cell.color, cell.border_color, cell_has_effect(cell, "climb"))
        # 아이템
        t = pygame.time.get_ticks() / 1000.0
        for it in self.items:
            draw_item(s, it, t)
        # 시작 / 골 표시
        self.text("START", self.small, (T, (GROUND_TOP - 3) * T))
        px = (COLS - 2) * T + 12
        pygame.draw.rect(s, (230, 230, 230), (px, (GROUND_TOP - 4) * T, 4, 4 * T))
        pygame.draw.polygon(s, (255, 90, 90), [(px + 4, (GROUND_TOP - 4) * T), (px + 4 + 30, (GROUND_TOP - 4) * T + 12),
                                               (px + 4, (GROUND_TOP - 4) * T + 24)])
        self.text("GOAL", self.small, (px - 12, (GROUND_TOP - 5) * T - 6), (255, 230, 120))

    # 설치 불가 영역·미리보기(고스트)·조작 중 구조물·낙하 중 구조물·낙하 경고 표시 그리기
    def draw_pieces(self):
        if self.phase == "build":
            for c in list(range(0, BUILD_MIN_COL)) + list(range(GOAL_COL, COLS)):
                self.screen.blit(self.nobuild, (c * T, 0))
            if self.cur:
                row = self.drop_row(self.cur, self.cur_col)
                if row is not None:
                    for dx, dy in self.cur.cells:
                        x, y = (self.cur_col + dx) * T, (row + dy) * T
                        self.screen.blit(self.ghost_tile, (x, y))
                        merged = is_wall(self.grid[row + dy][self.cur_col + dx])   # 벽과 겹쳐 사라질 칸은 빨간 테두리
                        pygame.draw.rect(self.screen, (255, 90, 90) if merged else (255, 255, 255), (x, y, T, T), 1)
                for dx, dy in self.cur.cells:
                    draw_piece_cell(self.screen, (self.cur_col + dx) * T, dy * T, self.cur.tile_at(dx, dy))
        for fp in self.falling:
            for dx, dy in fp.piece.cells:
                draw_piece_cell(self.screen, (fp.col + dx) * T, fp.y + dy * T, fp.piece.tile_at(dx, dy))
        # 다음 낙하 경고
        if self.phase == "play" and self.pending and self.pending_pos and self.spawn_timer < WARN_TIME:
            if int(self.spawn_timer * 6) % 2 == 0:
                p = self.pending
                col, spawn_y = self.pending_pos
                wy = max(0, int(spawn_y))                  # 확정된 생성 위치에 경고 표시
                for cx in sorted({col + dx for dx, _ in p.cells}):
                    self.screen.blit(self.warn_tile, (cx * T, wy))
                    self.text("!", self.font, (cx * T + T // 2 - 3, wy + 8), (255, 255, 255))

    # 사용 가능한 액티브 스킬의 대상 미리보기 (파괴 대상 테두리 / 생성될 위치)
    def draw_skill_preview(self):
        if self.phase != "play":
            return
        pulse = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() / 1000.0 * 6)
        if "destroy" in self.selected and self.skill_uses.get("destroy", 0) > 0:
            tgt, why = self.target_block()
            if tgt:
                r, c = tgt
                rect = pygame.Rect(c * T, r * T, T, T)
                bx, by = self.ball.center
                if why == "near":
                    pygame.draw.line(self.screen, (255, 110, 100), (int(bx), int(by)), rect.center, 1)
                pygame.draw.rect(self.screen, (255, int(70 + 90 * pulse), 70), rect, 3)
                tag = {"head": "머리", "wall": "옆", "near": ""}[why]
                if tag:
                    self.text(tag, self.small, (rect.x, rect.y - 18), (255, 150, 130))
        if "create" in self.selected and self.skill_uses.get("create", 0) > 0:
            tgt = self.create_target()
            if tgt:
                r, c = tgt
                self.screen.blit(self.ghost_tile, (c * T, r * T))
                col = tuple(int(v * (0.65 + 0.35 * pulse)) for v in CREATE_COLOR[:3])
                pygame.draw.rect(self.screen, col, (c * T, r * T, T, T), 2)

    # HUD 오른쪽: 선택한 스킬과 남은 사용 횟수
    def draw_skill_hud(self, x, y):
        if not self.selected:
            self.text("선택한 스킬 없음", self.small, (x, y + 3), (110, 110, 125))
            return
        for i, sid in enumerate(self.selected):
            sk = SKILLS[sid]
            ry = y + i * 26
            draw_skill_icon(self.screen, sid, x + 12, ry + 11, 8)
            if sk["active"]:
                n = self.skill_uses.get(sid, 0)
                col = sk["color"] if n > 0 else (110, 110, 125)
                self.text(f"{sk['short']} [{sk['key']}]", self.small, (x + 32, ry + 3), col)
                for k in range(SKILL_USES):
                    c = sk["color"] if k < n else (60, 62, 78)
                    pygame.draw.circle(self.screen, c, (x + 150 + k * 18, ry + 11), 6)
            else:
                self.text(f"{sk['short']} (패시브)", self.small, (x + 32, ry + 3), sk["color"])

    # 하단 HUD: 배치 단계는 남은 구조물/조작법/다음 구조물, 플레이 단계는 HP/생존 시간/조작법/스킬
    def draw_hud(self):
        y0 = ROWS * T
        pygame.draw.rect(self.screen, (16, 18, 28), (0, y0, W, HUD_H))
        pygame.draw.line(self.screen, (60, 64, 90), (0, y0), (W, y0), 2)
        x, y = 14, y0 + 8
        if self.phase == "build":
            remain = len(self.queue) + (1 if self.cur else 0)
            self.text(f"[배치 단계] 남은 구조물 {remain}개", self.font, (x, y), (255, 220, 120))
            names = ", ".join(SKILLS[k]["short"] for k in self.selected) or "없음"
            self.text(f"선택 스킬: {names}", self.small, (420, y + 3), (200, 205, 225))
            self.text("A/D 좌우 이동 · W 회전 · Space 낙하(설치) · Enter 배치 종료하고 출발", self.small, (x, y + 28))
            self.text("초록 블록 = 벽타기 가능 / 회색 블록 = 벽타기 불가 · 보라색 벽은 낙하 블록이 통과 · 오른쪽 깃발이 목표",
                      self.small, (x, y + 52))
            self.text("다음 구조물", self.small, (W - 330, y))
            for i, p in enumerate(self.queue):
                for dx, dy in p.cells:
                    draw_piece_cell(self.screen, W - 330 + i * 64 + dx * 12, y + 26 + dy * 12, p.tile_at(dx, dy), 12)
        else:
            self.text("HP", self.font, (x, y))
            for i in range(MAX_HP):
                col = (235, 60, 80) if i < self.ball.hp else (70, 70, 80)
                pygame.draw.circle(self.screen, col, (x + 44 + i * 26, y + 12), 9)
            self.text(f"생존 시간 {self.time:5.1f}초", self.font, (x + 150, y))
            self.draw_skill_hud(W - 250, y)
            held = [k for k, has in (("djump", self.ball.has_djump), ("shield", self.ball.has_shield)) if has]
            for i, kind in enumerate(held):            # 보유 중인 아이템만 표시
                cx = x + 340 + i * 150
                draw_item_icon(self.screen, kind, cx, y + 11, 9)
                self.text(f"{ITEM_NAMES[kind]} READY", self.small, (cx + 16, y + 3), ITEM_COLORS[kind])
            self.text("A/D 이동 · Space 점프 · 벽타기: 벽 옆에서 방향키 1회 / 반대 방향키 해제 · Space 상승 / Ctrl 하강",
                      self.small, (x, y + 28))
            self.text("노란 블록 = 반사 · 투명 블록 = 접촉 후 소멸 · 낙하 블록은 발판(위아래로 끼이면 피해) · R 재시작", self.small, (x, y + 52))

    # 게임 종료(dead/win) 시 화면을 어둡게 하고 결과 문구와 재시작 안내 표시
    def draw_banner(self):
        if self.phase not in ("dead", "win"):
            return
        self.screen.blit(self.dim, (0, 0))
        msg = "클리어!" if self.phase == "win" else "게임 오버"
        color = (255, 230, 120) if self.phase == "win" else (255, 110, 110)
        surf = self.big.render(msg, True, color)
        self.screen.blit(surf, surf.get_rect(center=(W // 2, ROWS * T // 2 - 20)))
        sub = self.font.render("R 키로 다시 시작", True, (255, 255, 255))
        self.screen.blit(sub, sub.get_rect(center=(W // 2, ROWS * T // 2 + 36)))

    # --- 메인 루프
    # 메인 루프: 이벤트(종료·재시작·스킬 선택/배치/점프/스킬 키) 처리 → 단계별 갱신 → 그리기 → 화면 갱신
    def run(self):
        while True:
            dt = min(self.clock.tick(FPS) / 1000.0, 1 / 30)
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and self.phase == "select":
                    for sid, rect in self.card_rects().items():
                        if rect.collidepoint(e.pos):
                            self.toggle_skill(sid)
                if e.type == pygame.KEYDOWN:
                    if e.key == pygame.K_ESCAPE:
                        pygame.quit()
                        sys.exit()
                    if e.key == pygame.K_r:
                        self.reset()
                        continue
                    if self.phase == "select":
                        if e.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                            self.toggle_skill(SKILL_ORDER[e.key - pygame.K_1])
                        elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                            self.confirm_skills()
                    elif self.phase == "build" and self.cur:
                        if e.key in (pygame.K_w, pygame.K_UP):
                            self.cur.rotate()
                            self.clamp_col()
                        elif e.key == pygame.K_SPACE:
                            self.drop_current()
                        elif e.key == pygame.K_RETURN:
                            self.start_play()
                    elif self.phase == "play":
                        if e.key in (pygame.K_a, pygame.K_LEFT):
                            self.ball.toggle_wall_climb(self.grid, -1)
                        elif e.key in (pygame.K_d, pygame.K_RIGHT):
                            self.ball.toggle_wall_climb(self.grid, 1)
                        elif e.key == pygame.K_SPACE:
                            self.ball.jump(self.grid, pygame.key.get_pressed())
                        elif e.key == pygame.K_q:
                            self.use_destroy()
                        elif e.key == pygame.K_e:
                            self.use_create()

            if self.phase == "build":
                self.build_input(dt)
            elif self.phase == "play":
                self.update_play(dt)
            update_fx(dt)

            if self.phase == "select":
                self.draw_select()
            else:
                self.draw_world()
                self.draw_pieces()
                self.draw_skill_preview()
                self.ball.draw(self.screen)
                draw_fx(self.screen, self.small)
                self.draw_banner()
                self.draw_hud()
            pygame.display.flip()


# 이 파일을 직접 실행했을 때만 게임 시작
if __name__ == "__main__":
    Game().run()
#// [AI-assisted code] 끝