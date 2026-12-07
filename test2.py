"""
테트리스 클라이머 (pygame)
- 실행: pip install pygame  ->  python tetris_climber.py
- 조작: ←/→ (A/D) 이동, Space/↑/W 점프, R 재시작, ESC 종료
"""
import math
import random
import sys

import pygame

# =====================================================================
# 1. 조절 가능한 파라미터 (여기만 바꾸면 난이도/규칙 조절 가능)
# =====================================================================
SEED = 12345               # 고정 시드 (재도전 시에도 동일하게 반복)
BOARD_W = 10               # 보드 가로 칸 수
VIEW_H = 20                # 화면에 보이는 세로 칸 수
CELL = 32                  # 한 칸의 픽셀 크기

FALL_SPEED = 6.0           # [변수] 블록 낙하 속도 (칸/초)
SPAWN_INTERVAL = 1.5       # [변수] 블록 생성 주기 (초)

PATTERN_SWITCH_TIME = 10.0 # 이 시간부터 '플레이어 주변 패턴'으로 전환
CLEAR_TIME = 20.0          # 이 시간에 초록색 클리어 블록 1회 소환

MOVE_SPEED = 6.0           # 플레이어 좌우 속도 (칸/초)
JUMP_HEIGHT = 2.5          # 최대 점프 높이 (칸)
GRAVITY = 45.0             # 중력 (칸/초^2)
JUMP_V = math.sqrt(2 * GRAVITY * JUMP_HEIGHT)

CAM_OFFSET = 6.0           # 카메라 하단 = 플레이어 높이 - CAM_OFFSET
CAM_LERP = 8.0             # 카메라 부드러움 정도
EPS = 1e-4

# =====================================================================
# 2. 블록 정의 (새 모양은 SHAPES 에 한 줄만 추가하면 됨)
#    좌표는 (x, y), y는 위쪽이 +
# =====================================================================
SHAPES = {
    "T": {"cells": [(0, 0), (1, 0), (2, 0), (1, 1)], "color": (170, 90, 210)},
    "L": {"cells": [(0, 0), (1, 0), (2, 0), (2, 1)], "color": (240, 160, 50)},
    "O": {"cells": [(0, 0), (1, 0), (0, 1), (1, 1)], "color": (240, 220, 70)},
    # 예) "I": {"cells": [(0, 0), (1, 0), (2, 0), (3, 0)], "color": (80, 200, 230)},
}
CLEAR_COLOR = (60, 200, 90)


def rotate(cells, n):
    """시계 방향 90도 회전 n번 후 좌하단을 (0,0)으로 정규화"""
    for _ in range(n % 4):
        cells = [(y, -x) for x, y in cells]
        mx = min(x for x, _ in cells)
        my = min(y for _, y in cells)
        cells = [(x - mx, y - my) for x, y in cells]
    return cells


# =====================================================================
# 3. 낙하 패턴 (독립 클래스 -> 교체/추가 쉬움)
#    pick_left(game, width) -> 블록 왼쪽 끝 열 번호 반환
# =====================================================================
def clamp(v, lo, hi):
    return max(lo, min(hi, v))


class Pattern:
    name_ko = "기본"
    name_en = "Base"

    def reset(self, seed):
        pass

    def pick_left(self, game, width):
        raise NotImplementedError


class FixedPattern(Pattern):
    """0~10초: 시드로 미리 정해진 위치에 낙하"""
    name_ko = "고정 위치"
    name_en = "Fixed"

    def reset(self, seed):
        rng = random.Random(seed * 1000 + 7)
        self.cols = [rng.randrange(BOARD_W) for _ in range(128)]
        self.i = 0

    def pick_left(self, game, width):
        c = self.cols[self.i % len(self.cols)]
        self.i += 1
        return clamp(c, 0, BOARD_W - width)  # 경계 클램핑


def left_near_player(game, offset, width):
    """플레이어 열 + offset 을 중심으로 배치. 경계를 넘으면 가능한 한계까지만 이동"""
    center = clamp(int(math.floor(game.px + 0.5)), 0, BOARD_W - 1)
    left = center + offset - (width - 1) // 2
    return clamp(left, 0, BOARD_W - width)


class ChasePattern(Pattern):
    """10초 이후: 플레이어 위치 -> 왼쪽 2칸 -> 오른쪽 2칸 반복"""
    name_ko = "플레이어 추적"
    name_en = "Chase"
    OFFSETS = [0, -2, 2]

    def reset(self, seed):
        self.i = 0

    def pick_left(self, game, width):
        off = self.OFFSETS[self.i % len(self.OFFSETS)]
        self.i += 1
        return left_near_player(game, off, width)


# 패턴 스케줄: (시작 시간, 패턴). 새 패턴은 여기에 추가.
def build_schedule():
    return [(0.0, FixedPattern()), (PATTERN_SWITCH_TIME, ChasePattern())]


# =====================================================================
# 4. 낙하 블록
# =====================================================================
class Piece:
    def __init__(self, kind, rot, x, y, is_clear=False):
        self.kind = kind
        self.cells = rotate(SHAPES[kind]["cells"], rot)
        self.w = max(c[0] for c in self.cells) + 1
        self.x = x
        self.y = float(y)
        self.prev_y = float(y)
        self.is_clear = is_clear
        self.color = CLEAR_COLOR if is_clear else SHAPES[kind]["color"]
        self.landed = False


# =====================================================================
# 5. 폰트 (한글 폰트 자동 탐색)
# =====================================================================
def make_font(size):
    names = ["malgungothic", "applegothic", "nanumgothic", "nanumbarungothic",
             "notosanscjkkr", "notosanskr", "notosanscjk", "notosansmonocjkkr",
             "droidsansfallback"]
    for n in names:
        path = pygame.font.match_font(n)
        if path:
            return pygame.font.Font(path, size), True
    return pygame.font.Font(None, size), False


BOARD_X = 20
SIDE_X = BOARD_X + BOARD_W * CELL + 20
SCREEN_W = SIDE_X + 230
SCREEN_H = VIEW_H * CELL


# =====================================================================
# 6. 게임
# =====================================================================
class Game:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
        pygame.display.set_caption("Tetris Climber")
        self.clock = pygame.time.Clock()
        self.font, self.ko = make_font(22)
        self.big, _ = make_font(54)
        self.schedule = build_schedule()
        self.reset()

    # ---------- 초기화 ----------
    def reset(self):
        self.rng = random.Random(SEED)
        for _, p in self.schedule:
            p.reset(SEED)
        self.t = 0.0
        self.next_spawn = 0.0
        self.clear_spawned = False
        self.locked = {}          # (col,row) -> (color, is_clear)
        self.max_top = 0
        self.pieces = []
        self.px, self.py = 4.5, 0.0
        self.vx = self.vy = 0.0
        self.grounded = True      # 바닥/고정블록 위
        self.on_piece = False     # 낙하 블록 위(점프는 가능, 압사 판정은 X)
        self.cam_y = 0.0
        self.state = "play"
        self.reason = ""

    def current_pattern(self):
        cur = self.schedule[0][1]
        for start, p in self.schedule:
            if self.t >= start:
                cur = p
        return cur

    def end(self, state, reason=""):
        self.state = state
        self.reason = reason

    # ---------- 정적 충돌 ----------
    def static_hit(self, x, y):
        if y < -EPS or x < -EPS or x + 1 > BOARD_W + EPS:
            return True
        c0, c1 = math.floor(x + EPS), math.ceil(x + 1 - EPS) - 1
        r0, r1 = math.floor(y + EPS), math.ceil(y + 1 - EPS) - 1
        for c in range(c0, c1 + 1):
            for r in range(r0, r1 + 1):
                if (c, r) in self.locked:
                    return True
        return False

    def piece_hit(self, pc, y):
        for dx, dy in pc.cells:
            b = y + dy
            if b < -EPS:
                return True
            r0, r1 = math.floor(b + EPS), math.ceil(b + 1 - EPS) - 1
            for r in range(r0, r1 + 1):
                if (pc.x + dx, r) in self.locked:
                    return True
        return False

    # ---------- 스폰 ----------
    @property
    def cam_top(self):
        return self.cam_y + VIEW_H

    def spawn_normal(self):
        kind = self.rng.choice(list(SHAPES.keys()))
        rot = self.rng.randrange(4)
        w = max(c[0] for c in rotate(SHAPES[kind]["cells"], rot)) + 1
        left = self.current_pattern().pick_left(self, w)
        self.pieces.append(Piece(kind, rot, left, self.cam_top))

    def spawn_clear(self):
        left = left_near_player(self, 0, 2)
        self.pieces.append(Piece("O", 0, left, self.cam_top, is_clear=True))
        self.clear_spawned = True

    # ---------- 플레이어 ----------
    def move_player(self, dt, keys):
        d = (keys[pygame.K_RIGHT] or keys[pygame.K_d]) - (keys[pygame.K_LEFT] or keys[pygame.K_a])
        self.vx = d * MOVE_SPEED
        if (keys[pygame.K_SPACE] or keys[pygame.K_UP] or keys[pygame.K_w]) \
                and (self.grounded or self.on_piece):
            self.vy = JUMP_V
        self.vy -= GRAVITY * dt

        # X 이동
        nx = clamp(self.px + self.vx * dt, 0, BOARD_W - 1)
        if self.static_hit(nx, self.py):
            if self.vx > 0:
                nx = math.floor(nx + 1) - 1
            elif self.vx < 0:
                nx = math.floor(nx) + 1
            if self.static_hit(nx, self.py):
                nx = self.px
        self.px = nx

        # Y 이동
        ny = self.py + self.vy * dt
        if ny < 0:
            ny, self.vy = 0.0, 0.0
        elif self.static_hit(self.px, ny):
            if self.vy < 0:
                ny = math.floor(ny) + 1
            else:
                ny = math.floor(ny + 1) - 1
            self.vy = 0.0
        self.py = ny
        self.grounded = self.static_hit(self.px, self.py - 0.02)

    # ---------- 낙하 블록 ----------
    def move_pieces(self, dt):
        for pc in self.pieces:
            pc.prev_y = pc.y
            ny = pc.y - FALL_SPEED * dt
            if self.piece_hit(pc, ny):
                snap = math.ceil(ny - EPS)
                while self.piece_hit(pc, snap):
                    snap += 1
                pc.y = float(snap)
                pc.landed = True
            else:
                pc.y = ny

    def overlap(self, cx, cy):
        return (self.px < cx + 1 - EPS and self.px + 1 > cx + EPS and
                self.py < cy + 1 - EPS and self.py + 1 > cy + EPS)

    def resolve_pieces(self):
        """압사 / 밀려남 처리"""
        self.on_piece = False
        for _ in range(3):
            moved = False
            for pc in self.pieces:
                for dx, dy in pc.cells:
                    cx, cy = pc.x + dx, pc.y + dy
                    if not self.overlap(cx, cy):
                        continue
                    # 게임오버 1: 땅에 닿은 상태에서 위에서 내려온 블록과 충돌
                    if self.grounded and pc.prev_y + dy >= self.py + 1 - 0.1:
                        self.end("over", "crush")
                        return
                    # 일반 충돌: 가장 가까운 빈 위치로 밀려남
                    cands = []
                    for nx, ny, k in ((cx - 1, self.py, "l"), (cx + 1, self.py, "r"),
                                      (self.px, cy + 1, "u")):
                        if not self.static_hit(nx, ny):
                            cands.append((abs(nx - self.px) + abs(ny - self.py), nx, ny, k))
                    if not cands:
                        self.end("over", "squeeze")
                        return
                    _, nx, ny, k = min(cands)
                    self.px, self.py = nx, ny
                    if k == "u":
                        self.on_piece = True
                        if self.vy < 0:
                            self.vy = 0.0
                    moved = True
            if not moved:
                break

    def lock_landed(self):
        rest = []
        for pc in self.pieces:
            if pc.landed:
                base = int(round(pc.y))
                for dx, dy in pc.cells:
                    self.locked[(pc.x + dx, base + dy)] = (pc.color, pc.is_clear)
                    self.max_top = max(self.max_top, base + dy + 1)
            else:
                rest.append(pc)
        self.pieces = rest

    def standing_on_clear(self):
        def on(cx, cy):
            return (abs(self.py - (cy + 1)) < 0.06 and
                    self.px < cx + 1 - EPS and self.px + 1 > cx + EPS)
        for pc in self.pieces:
            if pc.is_clear and any(on(pc.x + dx, pc.y + dy) for dx, dy in pc.cells):
                return True
        for (c, r), (_, clr) in self.locked.items():
            if clr and on(c, r):
                return True
        return False

    # ---------- 업데이트 ----------
    def update(self, dt):
        if self.state != "play":
            return
        self.t += dt
        keys = pygame.key.get_pressed()

        while self.t >= self.next_spawn:
            self.spawn_normal()
            self.next_spawn += SPAWN_INTERVAL
        if self.t >= CLEAR_TIME and not self.clear_spawned:
            self.spawn_clear()

        self.move_player(dt, keys)
        self.move_pieces(dt)
        self.resolve_pieces()
        if self.state != "play":
            return
        self.lock_landed()
        self.grounded = self.static_hit(self.px, self.py - 0.02)

        # 카메라: 플레이어 높이 연동, 초기 바닥 아래로는 내려가지 않음
        target = max(0.0, self.py - CAM_OFFSET)
        self.cam_y += (target - self.cam_y) * min(1.0, CAM_LERP * dt)
        self.cam_y = max(0.0, self.cam_y)

        # 게임오버 2: 블록이 현재 카메라 화면 맨 위(천장)에 닿음
        if self.max_top >= self.cam_top - EPS:
            self.end("over", "ceiling")
            return

        # 클리어
        if self.standing_on_clear():
            self.end("clear")

    # ---------- 그리기 ----------
    def cell_rect(self, cx, cy):
        top = round(SCREEN_H - (cy + 1 - self.cam_y) * CELL)
        return pygame.Rect(BOARD_X + round(cx * CELL), top, CELL, CELL)

    def draw_cell(self, cx, cy, color):
        r = self.cell_rect(cx, cy)
        pygame.draw.rect(self.screen, color, r)
        pygame.draw.rect(self.screen, (20, 20, 25), r, 2)

    def text(self, s, x, y, color=(230, 230, 235), font=None):
        surf = (font or self.font).render(s, True, color)
        self.screen.blit(surf, (x, y))

    def L(self, ko, en):
        return ko if self.ko else en

    def draw(self):
        scr = self.screen
        scr.fill((18, 18, 24))
        board = pygame.Rect(BOARD_X, 0, BOARD_W * CELL, SCREEN_H)
        pygame.draw.rect(scr, (28, 28, 38), board)
        scr.set_clip(board)

        # 격자
        r0 = math.floor(self.cam_y)
        for r in range(r0, r0 + VIEW_H + 2):
            y = round(SCREEN_H - (r - self.cam_y) * CELL)
            pygame.draw.line(scr, (40, 40, 52), (BOARD_X, y), (BOARD_X + BOARD_W * CELL, y))
        for c in range(BOARD_W + 1):
            x = BOARD_X + c * CELL
            pygame.draw.line(scr, (40, 40, 52), (x, 0), (x, SCREEN_H))
        # 바닥선
        gy = round(SCREEN_H + self.cam_y * CELL)
        if gy <= SCREEN_H + 6:
            pygame.draw.rect(scr, (120, 120, 140), (BOARD_X, gy - 3, BOARD_W * CELL, 8))

        for (c, r), (color, _) in self.locked.items():
            if self.cam_y - 1 <= r <= self.cam_top + 1:
                self.draw_cell(c, r, color)
        for pc in self.pieces:
            for dx, dy in pc.cells:
                self.draw_cell(pc.x + dx, pc.y + dy, pc.color)

        # 플레이어
        pr = self.cell_rect(self.px, self.py)
        pygame.draw.rect(scr, (240, 90, 90), pr.inflate(-4, -4), border_radius=6)
        pygame.draw.rect(scr, (255, 255, 255), pr.inflate(-4, -4), 2, border_radius=6)

        # 천장선
        pygame.draw.line(scr, (255, 60, 60), (BOARD_X, 1), (BOARD_X + BOARD_W * CELL, 1), 3)
        scr.set_clip(None)
        pygame.draw.rect(scr, (90, 90, 110), board, 2)

        # HUD
        pat = self.current_pattern()
        pat_name = pat.name_ko if self.ko else pat.name_en
        x = SIDE_X
        self.text(self.L("시간", "Time") + f": {self.t:5.1f}s", x, 20)
        self.text(self.L("높이", "Height") + f": {self.py:4.1f}", x, 50)
        self.text(self.L("낙하속도", "Fall") + f": {FALL_SPEED:g}", x, 90)
        self.text(self.L("생성주기", "Spawn") + f": {SPAWN_INTERVAL:g}s", x, 120)
        self.text(self.L("패턴", "Pattern") + f": {pat_name}", x, 150)
        self.text(f"Seed: {SEED}", x, 180)
        #if not self.clear_spawned:
        #left = max(0.0, CLEAR_TIME - self.t)
        #self.text(self.L("클리어 블록까지", "Clear block in") + f" {left:4.1f}s", x, 230,
        #          (150, 230, 160))
        #else:
        #self.text(self.L("초록 블록을 밟아라!", "Stand on green!"), x, 230, (120, 255, 140))
        for i, s in enumerate([self.L("←/→ 이동", "Arrows: move"),
                               self.L("Space 점프", "Space: jump"),
                               self.L("R 재시작", "R: restart")]):
            self.text(s, x, 520 + i * 28, (160, 160, 175))

        # 결과 오버레이
        if self.state != "play":
            ov = pygame.Surface((BOARD_W * CELL, SCREEN_H), pygame.SRCALPHA)
            ov.fill((0, 0, 0, 150))
            scr.blit(ov, (BOARD_X, 0))
            if self.state == "clear":
                msg, col, sub = "CLEAR!", (90, 255, 130), ""
            else:
                msg, col = "GAME OVER", (255, 90, 90)
                sub = {"crush": self.L("압사!", "Crushed!"),
                       "ceiling": self.L("천장에 닿았다!", "Hit the ceiling!"),
                       "squeeze": self.L("끼임!", "Squeezed!")}[self.reason]
            s = self.big.render(msg, True, col)
            scr.blit(s, s.get_rect(center=(BOARD_X + BOARD_W * CELL // 2, SCREEN_H // 2 - 30)))
            if sub:
                s = self.font.render(sub, True, (240, 240, 240))
                scr.blit(s, s.get_rect(center=(BOARD_X + BOARD_W * CELL // 2, SCREEN_H // 2 + 15)))
            s = self.font.render(self.L("R 키로 재도전", "Press R to retry"), True, (220, 220, 230))
            scr.blit(s, s.get_rect(center=(BOARD_X + BOARD_W * CELL // 2, SCREEN_H // 2 + 50)))

        pygame.display.flip()

    # ---------- 메인 루프 ----------
    def run(self):
        while True:
            dt = min(self.clock.tick(60) / 1000.0, 1 / 30)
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
            self.update(dt)
            self.draw()


if __name__ == "__main__":
    Game().run()