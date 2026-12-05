"""
공 플랫포머 + 테트로미노 사전 설치 데모 (pygame / pygame-ce)

[배치 단계]  A/D 이동 · W 회전 · Space 낙하(설치) · Enter 배치 종료(출발)
[플레이 단계] A/D 이동 · Space 점프(더블 점프) · 벽타기: 벽 옆에서 방향키 1회로 고정 / 반대 방향키로 해제 · Space 상승 / Ctrl 하강
R: 재시작 · Esc: 종료
"""
#// [AI-assisted code] 시작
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
PITS = [(10, 13), (19, 23), (29, 32)]   # 구덩이 열 범위(양끝 포함) - 바닥에 가시
BUILD_MIN_COL = 4            # 설치 가능한 열 범위 (왼쪽 시작 지점 / 오른쪽 골 지역 제외)
GOAL_COL = 76                # 골(깃발) 지점 열 번호
BUILD_MAX_COL = GOAL_COL - 1 # 설치 가능한 가장 오른쪽 열 (골 바로 앞까지)
PIECE_COUNT = 5              # 시작 시 주어지는 구조물 개수

BALL = 12                    # 공 판정 크기
SPEED = 150                  # 좌우 최대 이동 속도(px/초)
ACCELERATION = SPEED / 0.2   # 초 동안 최대 속도에 도달하는 가속도(px/초²)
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

SPAWN_INTERVAL = 5.0         # 하늘에서 구조물이 떨어지는 주기(초)
FALL_SPEED = 220             # 구조물 낙하 속도(px/초)
WARN_TIME = 1.2              # 낙하 직전 경고 표시 시간

BG = (24, 28, 44)                     # 배경색
CLIMB_COLOR = (70, 190, 110, 255)     # 벽타기 가능한 초록 블록
PLAIN_COLOR = (120, 130, 165, 255)    # 벽타기 불가한 회색 블록
BOUNCE_COLOR = (240, 210, 90, 255)    # 닿으면 튕기는 노란 블록
GLASS_COLOR = (220, 220, 220, 120)    # 닿으면 사라지는 투명 블록
GROUND_COLOR = (96, 72, 52, 255)      # 땅 색(갈색)
CEILING_COLOR = (135, 206, 235, 120)  # 천장 색(하늘색)
JUMP_COLOR = (110, 216, 230, 120)     # 밟으면 점프하는 블록
CLIMB_BORDER = (0, 120, 40, 185)
PLAIN_BORDER = (50, 60, 95, 185)
BOUNCE_BORDER = (170, 140, 20, 185)
GLASS_BORDER = (190, 160, 230, 185)
GROUND_BORDER = (70, 50, 36, 185)
CEILING_BORDER = (135, 206, 235, 120)
JUMP_BORDER = (20, 20, 20, 255)
GROUND = ("ground", GROUND_COLOR, False, "normal")  # 타일 튜플: (종류, 색, 벽타기 가능 여부, 특수 효과)
SPIKE = ("spike", (225, 60, 60), False)  # 가시 타일(닿으면 즉사), 같은 형식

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


# ------------------------------------------------------------------ 타일 및 구조물
# 타일 종류별 기본 외형과 특성
TILE_TYPES = {
    "normal": {"color": PLAIN_COLOR, "border": PLAIN_BORDER, "effects": ()},
    "climb": {"color": CLIMB_COLOR, "border": CLIMB_BORDER, "effects": ("climb",)},
    "bounce": {"color": BOUNCE_COLOR, "border": BOUNCE_BORDER, "effects": ("bounce",)},
    "glass": {"color": GLASS_COLOR, "border": GLASS_BORDER, "effects": ("glass",)},
    "jump": {"color": JUMP_COLOR, "border": JUMP_BORDER, "effects": ("jump",)},
}


# 맵의 한 칸을 구성하는 독립적인 1x1 타일 객체
class Tile:
    def __init__(self, tile_type="normal", group_id=None):
        config = TILE_TYPES[tile_type]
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
    def __init__(self, piece, col):
        self.piece = piece
        self.col = col
        self.y = -piece.height * T      # 화면 위에서 시작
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
        self.on_ground = False
        self.jumps_left_max = 1
        self.jumps_left = self.jumps_left_max
        self.cling_dir = 0
        self.hp = MAX_HP
        self.invuln = 0.0
        self.bounce_x_timer = 0.0
        self.dead = False

    # 현재 위치의 판정용 사각형
    @property
    def rect(self):
        return pygame.Rect(int(self.x), int(self.y), BALL, BALL)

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
                self.y = (max(r for r, _ in hits) + 1) * T
                self.vy = BOUNCE_SPEED if bounce_hit else 0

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
    def jump(self, grid, keys):
        if self.cling_dir:
            return
        if self.jumps_left > 0:
            self.vy = JUMP_V
            self.jumps_left -= 1
            self.on_ground = False

    # 매 프레임 갱신: 고정된 벽타기 모드/이동/중력/충돌/가시 판정
    def update(self, dt, keys, grid, platforms=None):
        ax = self._axis(keys)
        space = keys[pygame.K_SPACE]
        ctrl = keys[pygame.K_LCTRL] or keys[pygame.K_RCTRL]
        self.invuln = max(0.0, self.invuln - dt)
        self.bounce_x_timer = max(0.0, self.bounce_x_timer - dt)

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
            self.jumps_left = 1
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

        # 가시: 닿으면 즉사
        c0, c1, r0, r1 = span(self.x + 4, self.y + 4, BALL - 8, BALL - 8)
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                cell = cell_at(grid, r, c)
                if cell and cell_kind(cell) == "spike":
                    self.dead = True

    # 공 그리기. 무적 중에는 깜빡이고, 벽에 붙어 있으면 붙은 쪽에 흰 선 표시
    def draw(self, surf):
        if self.invuln > 0 and int(self.invuln * 10) % 2 == 0:
            return
        cx, cy = int(self.x + BALL / 2), int(self.y + BALL / 2)
        pygame.draw.circle(surf, (255, 170, 40), (cx, cy), BALL // 2)
        pygame.draw.circle(surf, (255, 235, 160), (cx - 4, cy - 4), 4)
        pygame.draw.circle(surf, (150, 80, 10), (cx, cy), BALL // 2, 2)
        if self.cling_dir:
            xx = cx + self.cling_dir * (BALL // 2 + 1)
            pygame.draw.line(surf, (255, 255, 255), (xx, cy - 8), (xx, cy + 8), 3)


# ------------------------------------------------------------------ 게임
# 게임 전체 관리: 단계(build → play → dead/win) 전환, 입력, 갱신, 그리기, 메인 루프
class Game:
    # pygame 초기화, 창·폰트·반투명 표면(고스트/설치불가/골 지역/경고/암전) 준비 후 reset
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((W, H))
        pygame.display.set_caption("공 플랫포머 + 테트로미노 데모")
        self.clock = pygame.time.Clock()
        self.font = load_font(20)
        self.small = load_font(16)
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
        self.reset()

    # 게임 상태를 처음(배치 단계)으로 되돌림: 맵 재생성, 구조물 큐 생성 등
    def reset(self):
        self.grid = make_grid()
        self.ball = Ball()
        self.phase = "build"          # build / play / dead / win
        self.queue = [Piece() for _ in range(PIECE_COUNT)]
        self.cur = self.queue.pop(0)
        self.cur_col = BUILD_MIN_COL + 4
        self.clamp_col()
        self.hold_dir = 0
        self.hold_t = 0.0
        self.falling = []
        self.pending = None
        self.spawn_timer = 0.0
        self.time = 0.0
        self.glass_timers = {}          # 구조물 group_id: 접촉 후 경과 시간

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
            if r >= 0 and self.grid[r][c] is not None:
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
            self.grid[row + dy][self.cur_col + dx] = self.cur.tile_at(dx, dy)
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
        p = Piece()
        col = random.randint(BUILD_MIN_COL, BUILD_MAX_COL - p.width + 1)
        self.pending = (p, col)
    
    #낙하 갱신. 착지하면 격자에 고정하고 True 반환
    def step_falling(self, fp, dt):
        fp.prev_y = fp.y
        new_y = fp.y + FALL_SPEED * dt
        land_y = None
        for dx, dy in fp.piece.cells:
            c = fp.col + dx
            r = int((new_y + (dy + 1) * T) // T)
            if 0 <= r < ROWS and self.grid[r][c] is not None:
                y_c = r * T - (dy + 1) * T
                land_y = y_c if land_y is None else min(land_y, y_c)
        if land_y is None:
            fp.y = new_y
            return False
        fp.y = land_y
        for dx, dy in fp.piece.cells:
            r = int(round((land_y + dy * T) / T))
            c = fp.col + dx
            if 0 <= r < ROWS:
                self.grid[r][c] = fp.piece.tile_at(dx, dy)
        return True

    # 플레이 단계 매 프레임 갱신: 낙하 구조물, 플레이어, 특수 블록 처리
    def update_play(self, dt):
        self.time += dt

        self.spawn_timer -= dt
        if self.spawn_timer <= 0 and self.pending:
            p, col = self.pending
            self.falling.append(Falling(p, col))
            self.make_pending()
            self.spawn_timer = SPAWN_INTERVAL

        # 이번 프레임의 플레이어 이전 위치를 보관(낙하 구조물 충돌 판정용)
        old_ball_rect = self.ball.rect.copy()

        # 낙하 구조물을 이동시킨다. 이번 프레임에 바닥에 고정된 구조물은 별도 기록한다.
        landed_rects = []
        for fp in self.falling[:]:
            if self.step_falling(fp, dt):
                for dx, dy in fp.piece.cells:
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
        new_ball_rect = self.ball.rect

        # 낙하 중인 블록과의 충돌: 윗면에 정확히 착지한 경우만 안전,
        # 측면/아랫면/몸통에 부딪히거나 블록이 위에서 떨어져 덮친 경우에는 피해.
        for rect, old_rect in falling_rects:
            horizontal_overlap = new_ball_rect.right > rect.left and new_ball_rect.left < rect.right
            standing_on_top = (
                horizontal_overlap
                and abs((new_ball_rect.bottom) - rect.top) <= 1
                and self.ball.on_ground
                and self.ball.vy >= 0
            )
            swept_block = rect.union(old_rect)
            if not standing_on_top and swept_block.colliderect(new_ball_rect):
                self.ball.hurt()

        # 이번 프레임에 바닥에 고정된 블록도 충돌 판정.
        # 위에서 내려와 윗면에 착지한 경우는 안전하고, 그 외에 끼이거나 맞으면 피해.
        for rect in landed_rects:
            horizontal_overlap = new_ball_rect.right > rect.left and new_ball_rect.left < rect.right
            standing_on_top = (
                horizontal_overlap
                and abs(new_ball_rect.bottom - rect.top) <= 1
                and self.ball.on_ground
            )
            swept_ball = old_ball_rect.union(new_ball_rect)
            if not standing_on_top and swept_ball.colliderect(rect):
                self.ball.hurt()
                break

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
                        pygame.draw.rect(self.screen, (255, 255, 255), (x, y, T, T), 1)
                for dx, dy in self.cur.cells:
                    draw_piece_cell(self.screen, (self.cur_col + dx) * T, dy * T, self.cur.tile_at(dx, dy))
        for fp in self.falling:
            for dx, dy in fp.piece.cells:
                draw_piece_cell(self.screen, (fp.col + dx) * T, fp.y + dy * T, fp.piece.tile_at(dx, dy))
        # 다음 낙하 경고
        if self.phase == "play" and self.pending and self.spawn_timer < WARN_TIME:
            if int(self.spawn_timer * 6) % 2 == 0:
                p, col = self.pending
                for cx in sorted({col + dx for dx, _ in p.cells}):
                    self.screen.blit(self.warn_tile, (cx * T, 0))
                    self.text("!", self.font, (cx * T + T // 2 - 3, 8), (255, 255, 255))

    # 하단 HUD: 배치 단계는 남은 구조물/조작법/다음 구조물, 플레이 단계는 HP/생존 시간/조작법
    def draw_hud(self):
        y0 = ROWS * T
        pygame.draw.rect(self.screen, (16, 18, 28), (0, y0, W, HUD_H))
        pygame.draw.line(self.screen, (60, 64, 90), (0, y0), (W, y0), 2)
        x, y = 14, y0 + 8
        if self.phase == "build":
            remain = len(self.queue) + (1 if self.cur else 0)
            self.text(f"[배치 단계] 남은 구조물 {remain}개", self.font, (x, y), (255, 220, 120))
            self.text("A/D 좌우 이동 · W 회전 · Space 낙하(설치) · Enter 배치 종료하고 출발", self.small, (x, y + 28))
            self.text("초록 블록 = 벽타기 가능 / 회색 블록 = 벽타기 불가 · 구덩이 바닥의 가시는 즉사 · 오른쪽 깃발이 목표",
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
            self.text("A/D 이동 · Space 점프(더블 점프) · 벽타기: 벽 옆에서 방향키 1회 / 반대 방향키 해제 · Space 상승 / Ctrl 하강",
                      self.small, (x, y + 28))
            self.text("노란 블록 = 반사 · 투명 블록 = 접촉 후 소멸 · 낙하 블록은 발판 · 가시는 즉사 · R 재시작", self.small, (x, y + 52))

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
    # 메인 루프: 이벤트(종료·재시작·배치/점프 키) 처리 → 단계별 갱신 → 그리기 → 화면 갱신
    def run(self):
        while True:
            dt = min(self.clock.tick(FPS) / 1000.0, 1 / 30)
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if e.type == pygame.KEYDOWN:
                    if e.key == pygame.K_ESCAPE:
                        pygame.quit()
                        sys.exit()
                    if e.key == pygame.K_r:
                        self.reset()
                        continue
                    if self.phase == "build" and self.cur:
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

            if self.phase == "build":
                self.build_input(dt)
            elif self.phase == "play":
                self.update_play(dt)

            self.draw_world()
            self.draw_pieces()
            self.ball.draw(self.screen)
            self.draw_banner()
            self.draw_hud()
            pygame.display.flip()


# 이 파일을 직접 실행했을 때만 게임 시작
if __name__ == "__main__":
    Game().run()
#// [AI-assisted code] 끝