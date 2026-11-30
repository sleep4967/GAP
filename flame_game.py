"""
GAP - 화염의 성채
Pygame 횡스크롤 프로토타입

배치 단계:
  A/D 또는 방향키 : 현재 테트로미노 좌우 이동
  W 또는 ↑        : 회전
  Space            : 현재 위치에 블록 설치
  Enter             : 블록 배치를 마치고 플레이 시작

플레이 단계:
  A/D 또는 방향키 : 이동
  Space            : 점프 / 더블 점프
  초록 블록 옆에서 방향키 + Space : 벽타기 상승
  Ctrl              : 벽타기 하강
  R                 : 처음부터 다시
  Esc               : 종료
"""
import math
import random
import sys
import pygame

from flame_stages import TILE, COLS, ROWS, GROUND_ROW, PLATFORMS, LAVA_PITS, SECTIONS, START_X, EXIT_X, EXIT_Y, build_grid

# ------------------------------ 화면 / 물리 설정
SCREEN_W, SCREEN_H = 1280, 760
HUD_H = 100
VIEW_H = SCREEN_H - HUD_H
FPS = 60

BALL_SIZE = 24
MOVE_SPEED = 260
GRAVITY = 1700
JUMP_SPEED = -610
MAX_FALL = 900
CLIMB_SPEED = 190
PIECE_COUNT = 7
MAX_HP = 1

WORLD_W = COLS * TILE
WORLD_H = ROWS * TILE

SHAPES = {
    "I": [(0, 0), (1, 0), (2, 0), (3, 0)],
    "O": [(0, 0), (1, 0), (0, 1), (1, 1)],
    "T": [(0, 0), (1, 0), (2, 0), (1, 1)],
    "S": [(1, 0), (2, 0), (0, 1), (1, 1)],
    "Z": [(0, 0), (1, 0), (1, 1), (2, 1)],
    "J": [(0, 0), (0, 1), (1, 1), (2, 1)],
    "L": [(2, 0), (0, 1), (1, 1), (2, 1)],
}

COLORS = {
    "normal": (135, 145, 165),
    "climb": (65, 190, 115),
    "bounce": (245, 195, 65),
    "glass": (175, 220, 235),
}
DARK = (24, 18, 28)
LAVA = (245, 82, 24)

def font(size, bold=False):
    return pygame.font.SysFont("malgungothic,nanumgothic,arial", size, bold=bold)

def rotate_cells(cells):
    rotated = [(-y, x) for x, y in cells]
    min_x = min(x for x, _ in rotated)
    min_y = min(y for _, y in rotated)
    return [(x - min_x, y - min_y) for x, y in rotated]

class Piece:
    def __init__(self):
        self.name = random.choice(list(SHAPES))
        self.cells = list(SHAPES[self.name])
        for _ in range(random.randrange(4)):
            self.rotate()
        self.kind = random.choices(
            ["normal", "climb", "bounce", "glass"],
            weights=[48, 27, 13, 12], k=1
        )[0]

    def rotate(self):
        self.cells = rotate_cells(self.cells)

    @property
    def width(self):
        return max(x for x, _ in self.cells) + 1

    @property
    def height(self):
        return max(y for _, y in self.cells) + 1

class Ball:
    def __init__(self):
        self.reset()

    def reset(self):
        self.x = float(START_X)
        self.y = float(GROUND_ROW * TILE - BALL_SIZE)
        self.vx = 0.0
        self.vy = 0.0
        self.on_ground = False
        self.jumps = 2
        self.cling = 0
        self.dead = False

    @property
    def rect(self):
        return pygame.Rect(round(self.x), round(self.y), BALL_SIZE, BALL_SIZE)

    def solid_at(self, grid, px, py):
        c = int(px // TILE)
        r = int(py // TILE)
        if c < 0 or c >= COLS or r >= ROWS:
            return True
        if r < 0:
            return False
        return grid[r][c] is not None

    def colliding_cells(self, grid):
        rect = self.rect
        left = rect.left // TILE
        right = (rect.right - 1) // TILE
        top = rect.top // TILE
        bottom = (rect.bottom - 1) // TILE
        hits = []
        for row in range(top, bottom + 1):
            for col in range(left, right + 1):
                if 0 <= row < ROWS and 0 <= col < COLS and grid[row][col] is not None:
                    hits.append((row, col, grid[row][col]))
                elif col < 0 or col >= COLS or row >= ROWS:
                    hits.append((row, col, ("wall",)))
        return hits

    def wall_climbable(self, grid, direction):
        px = self.x - 2 if direction < 0 else self.x + BALL_SIZE + 2
        col = int(px // TILE)
        r0 = int(self.y // TILE)
        r1 = int((self.y + BALL_SIZE - 1) // TILE)
        for row in range(r0, r1 + 1):
            if 0 <= row < ROWS and 0 <= col < COLS:
                cell = grid[row][col]
                if cell and len(cell) > 1 and cell[0] == "block" and cell[1] == "climb":
                    return True
        return False

    def update(self, dt, keys, grid):
        left = keys[pygame.K_a] or keys[pygame.K_LEFT]
        right = keys[pygame.K_d] or keys[pygame.K_RIGHT]
        axis = int(right) - int(left)
        ctrl = keys[pygame.K_LCTRL] or keys[pygame.K_RCTRL]
        space = keys[pygame.K_SPACE]

        self.cling = axis if axis and self.wall_climbable(grid, axis) else 0
        if self.cling:
            self.vx = 0
            self.vy = -CLIMB_SPEED if space and not ctrl else (CLIMB_SPEED if ctrl else 0)
            self.jumps = 1
        else:
            self.vx = axis * MOVE_SPEED
            self.vy = min(self.vy + GRAVITY * dt, MAX_FALL)

        # X축 충돌
        self.x += self.vx * dt
        hits = self.colliding_cells(grid)
        if hits:
            if self.vx > 0:
                self.x = min(c for _, c, _ in hits) * TILE - BALL_SIZE
            elif self.vx < 0:
                self.x = (max(c for _, c, _ in hits) + 1) * TILE
            self.vx = 0

        # Y축 충돌
        was_ground = self.on_ground
        self.on_ground = False
        self.y += self.vy * dt
        hits = self.colliding_cells(grid)
        if hits:
            if self.vy > 0:
                self.y = min(r for r, _, _ in hits) * TILE - BALL_SIZE
                self.on_ground = True
                self.jumps = 2
            elif self.vy < 0:
                self.y = (max(r for r, _, _ in hits) + 1) * TILE
            self.vy = 0

        # 낙하 후 바닥을 벗어나면 더블 점프 횟수는 1회 남긴다.
        if was_ground and not self.on_ground:
            self.jumps = min(self.jumps, 1)

        # 용암에 닿으면 즉사
        if lava_collision(self.rect):
            self.dead = True
        if self.y > WORLD_H + 100:
            self.dead = True

    def jump(self):
        if self.cling:
            return
        if self.jumps > 0:
            self.vy = JUMP_SPEED
            self.jumps -= 1
            self.on_ground = False

def lava_collision(rect):
    for a, b in LAVA_PITS:
        lava_rect = pygame.Rect(a * TILE, GROUND_ROW * TILE + 20, (b - a) * TILE, WORLD_H)
        if rect.colliderect(lava_rect):
            return True
    return False

class Game:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("GAP - 화염의 성채")
        self.screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
        self.clock = pygame.time.Clock()
        self.f_small = font(16)
        self.f_mid = font(21, True)
        self.f_big = font(56, True)
        self.reset()

    def reset(self):
        self.grid = build_grid()
        self.ball = Ball()
        self.phase = "build"
        self.pieces = [Piece() for _ in range(PIECE_COUNT)]
        self.current = self.pieces.pop(0)
        self.current_col = 5
        self.build_move_accum = 0.0
        self.camera_x = 0.0
        self.elapsed = 0.0
        self.message = ""

    def clamp_piece(self):
        self.current_col = max(0, min(COLS - self.current.width, self.current_col))

    def fits(self, piece, col, row):
        for dx, dy in piece.cells:
            c, r = col + dx, row + dy
            if c < 0 or c >= COLS or r >= ROWS:
                return False
            if r >= 0 and self.grid[r][c] is not None:
                return False
        return True

    def landing_row(self, piece, col):
        if not self.fits(piece, col, 0):
            return None
        row = 0
        while self.fits(piece, col, row + 1):
            row += 1
        return row

    def install_piece(self):
        if not self.current:
            return
        row = self.landing_row(self.current, self.current_col)
        if row is None:
            return
        for dx, dy in self.current.cells:
            self.grid[row + dy][self.current_col + dx] = ("block", self.current.kind)
        if self.pieces:
            self.current = self.pieces.pop(0)
            self.clamp_piece()
        else:
            self.current = None
            self.phase = "play"
            self.ball.reset()
            self.elapsed = 0.0

    def start_play(self):
        self.current = None
        self.pieces.clear()
        self.phase = "play"
        self.ball.reset()
        self.elapsed = 0.0

    def update_build(self, dt):
        keys = pygame.key.get_pressed()
        direction = int(keys[pygame.K_d] or keys[pygame.K_RIGHT]) - int(
            keys[pygame.K_a] or keys[pygame.K_LEFT]
        )
        if direction:
            self.build_move_accum += dt * 12  # 초당 약 12칸 이동
            while self.build_move_accum >= 1:
                self.current_col += direction
                self.build_move_accum -= 1
        else:
            self.build_move_accum = 0.0

        if self.current:
            self.clamp_piece()
            target = max(0, min(WORLD_W - SCREEN_W, self.current_col * TILE - SCREEN_W * 0.42))
        else:
            target = self.camera_x
        self.camera_x += (target - self.camera_x) * min(1, 10 * dt)

    def update_play(self, dt):
        self.elapsed += dt
        keys = pygame.key.get_pressed()
        self.ball.update(dt, keys, self.grid)
        if self.ball.dead:
            self.phase = "dead"
        elif self.ball.x >= EXIT_X:
            self.phase = "win"
        target = max(0, min(WORLD_W - SCREEN_W, self.ball.x - SCREEN_W * 0.42))
        self.camera_x += (target - self.camera_x) * min(1, 8 * dt)

    def draw_background(self):
        # 화면 고정 그라데이션
        for y in range(0, VIEW_H, 4):
            k = y / VIEW_H
            color = (int(27 + 42*k), int(23 + 15*k), int(48 + 5*k))
            pygame.draw.rect(self.screen, color, (0, y, SCREEN_W, 4))

        # 멀리 있는 화산 실루엣 (천천히 움직이는 패럴랙스)
        offset = self.camera_x * 0.18
        for i in range(-2, 9):
            x = int(i * 230 - (offset % 230))
            pygame.draw.polygon(self.screen, (55, 34, 48),
                [(x, 420), (x+90, 205 + (i%3)*35), (x+190, 420)])
            pygame.draw.polygon(self.screen, (105, 42, 35),
                [(x+65, 270+(i%3)*35), (x+90, 205+(i%3)*35), (x+115, 270+(i%3)*35)])

        # 성채 탑 실루엣
        offset2 = self.camera_x * 0.32
        for i in range(-2, 10):
            x = int(i * 310 - (offset2 % 310))
            base = 390 + (i % 2) * 28
            pygame.draw.rect(self.screen, (43, 34, 48), (x+45, base-155, 72, 170))
            pygame.draw.polygon(self.screen, (67, 39, 47),
                [(x+35, base-155), (x+81, base-220), (x+127, base-155)])
            pygame.draw.rect(self.screen, (255, 105, 35), (x+75, base-105, 10, 20))

        # 연기/불씨 파티클 장식
        for i in range(22):
            x = (i * 67 - int(self.camera_x * 0.55)) % SCREEN_W
            y = 120 + (i * 47) % 300
            pygame.draw.circle(self.screen, (255, 112, 48), (x, y), 2 + i % 3)

    def draw_terrain(self):
        cam = int(self.camera_x)
        left_col = max(0, cam // TILE)
        right_col = min(COLS, (cam + SCREEN_W) // TILE + 2)

        # 용암 구역
        for a, b in LAVA_PITS:
            rect = pygame.Rect(a*TILE-cam, GROUND_ROW*TILE, (b-a)*TILE, VIEW_H)
            if rect.right > 0 and rect.left < SCREEN_W:
                pygame.draw.rect(self.screen, (125, 35, 20), rect)
                pygame.draw.rect(self.screen, LAVA, (rect.x, rect.y, rect.width, 14))
                for i in range(0, rect.width, 42):
                    px = rect.x + i + int((pygame.time.get_ticks()/90) % 20)
                    pygame.draw.circle(self.screen, (255, 190, 65), (px, rect.y+5), 3)

        # 지형 타일
        for c in range(left_col, right_col):
            for r in range(ROWS):
                if self.grid[r][c] is None:
                    continue
                x, y = c*TILE-cam, r*TILE
                cell = self.grid[r][c]
                if cell[0] == "lava_floor":
                    continue  # 블록 낙하를 멈추는 가상 바닥이며 화면에는 용암으로 표현
                if cell[0] == "block":
                    kind = cell[1]
                    color = COLORS.get(kind, COLORS["normal"])
                    pygame.draw.rect(self.screen, color, (x, y, TILE, TILE), border_radius=3)
                    pygame.draw.rect(self.screen, (35, 30, 42), (x, y, TILE, TILE), 2, border_radius=3)
                    if kind == "climb":
                        for yy in (y+8, y+16, y+24):
                            pygame.draw.line(self.screen, (225,255,225), (x+4,yy), (x+26,yy), 2)
                    elif kind == "bounce":
                        pygame.draw.line(self.screen, (255,245,180), (x+5,y+8), (x+25,y+8), 3)
                    elif kind == "glass":
                        pygame.draw.line(self.screen, (245,255,255), (x+5,y+5), (x+24,y+24), 2)
                else:
                    pygame.draw.rect(self.screen, (74, 66, 70), (x, y, TILE, TILE))
                    pygame.draw.rect(self.screen, (39, 32, 43), (x, y, TILE, TILE), 1)
                    if r == GROUND_ROW or (r > 0 and self.grid[r-1][c] is None):
                        pygame.draw.rect(self.screen, (112, 91, 69), (x, y, TILE, 5))
                        pygame.draw.line(self.screen, (255, 105, 38), (x, y+5), (x+TILE, y+5), 1)

        # 시작/출구 표식
        sx = START_X - cam
        if -80 < sx < SCREEN_W + 80:
            self.label("START", (sx, GROUND_ROW*TILE-42), (255, 220, 170))
        ex = EXIT_X - cam
        if -100 < ex < SCREEN_W + 100:
            self.draw_portal(ex, EXIT_Y)

    def draw_portal(self, x, y):
        rect = pygame.Rect(int(x), int(y), 48, 78)
        pygame.draw.ellipse(self.screen, (130, 55, 210), rect, 5)
        pygame.draw.ellipse(self.screen, (245, 180, 255), rect.inflate(-12,-12), 3)
        pygame.draw.rect(self.screen, (255, 210, 150), (rect.centerx-2, rect.bottom-8, 4, 8))
        self.label("EXIT", (x+2, y-26), (255, 230, 180))

    def label(self, text, pos, color=(255,255,255)):
        surf = self.f_small.render(text, True, color)
        self.screen.blit(surf, pos)

    def draw_piece(self, piece, col, row, ghost=False):
        cam = int(self.camera_x)
        color = COLORS[piece.kind]
        for dx, dy in piece.cells:
            x = (col+dx)*TILE-cam
            y = (row+dy)*TILE
            rect = pygame.Rect(x, y, TILE, TILE)
            if ghost:
                overlay = pygame.Surface((TILE,TILE), pygame.SRCALPHA)
                overlay.fill((*color, 75))
                self.screen.blit(overlay, rect)
                pygame.draw.rect(self.screen, (255,255,255), rect, 1)
            else:
                pygame.draw.rect(self.screen, color, rect, border_radius=3)
                pygame.draw.rect(self.screen, (35,30,42), rect, 2, border_radius=3)

    def draw_ball(self):
        rect = self.ball.rect.move(-int(self.camera_x), 0)
        pygame.draw.circle(self.screen, (255, 145, 35), rect.center, BALL_SIZE//2)
        pygame.draw.circle(self.screen, (255, 235, 165), (rect.centerx-4, rect.centery-5), 5)
        pygame.draw.circle(self.screen, (110, 48, 18), rect.center, BALL_SIZE//2, 2)

    def draw_hud(self):
        y = VIEW_H
        pygame.draw.rect(self.screen, (17, 16, 25), (0, y, SCREEN_W, HUD_H))
        pygame.draw.line(self.screen, (115, 65, 48), (0,y), (SCREEN_W,y), 2)

        if self.phase == "build":
            remain = len(self.pieces) + (1 if self.current else 0)
            title = f"화염의 성채  |  블록 배치 단계  |  남은 블록 {remain}개"
            hint = "A/D 이동   W 회전   SPACE 설치   ENTER 출발   R 재시작   ESC 종료"
            kind_hint = "회색: 기본  초록: 벽타기  노랑: 튕김  하늘색: 밟으면 사라지는 블록"
        else:
            title = f"화염의 성채  |  생존 시간 {self.elapsed:0.1f}초"
            hint = "A/D 이동   SPACE 점프(더블 점프)   초록 블록 옆 + SPACE 상승   CTRL 하강"
            kind_hint = "용암에 닿으면 실패합니다. 블록을 활용해 오른쪽 EXIT까지 이동하세요."

        self.screen.blit(self.f_mid.render(title, True, (255, 220, 165)), (22, y+12))
        self.screen.blit(self.f_small.render(hint, True, (235,235,240)), (22, y+45))
        self.screen.blit(self.f_small.render(kind_hint, True, (180,180,195)), (22, y+69))

    def draw_overlay(self):
        if self.phase not in ("dead", "win"):
            return
        shade = pygame.Surface((SCREEN_W, VIEW_H), pygame.SRCALPHA)
        shade.fill((0,0,0,165))
        self.screen.blit(shade, (0,0))
        msg = "성채 탈출 성공!" if self.phase == "win" else "용암에 휩쓸렸습니다"
        color = (255,220,140) if self.phase == "win" else (255,120,100)
        surf = self.f_big.render(msg, True, color)
        self.screen.blit(surf, surf.get_rect(center=(SCREEN_W//2, VIEW_H//2-20)))
        sub = self.f_mid.render("R 키를 눌러 다시 도전", True, (255,255,255))
        self.screen.blit(sub, sub.get_rect(center=(SCREEN_W//2, VIEW_H//2+42)))

    def draw(self):
        self.draw_background()
        self.draw_terrain()

        if self.phase == "build" and self.current:
            row = self.landing_row(self.current, self.current_col)
            if row is not None:
                self.draw_piece(self.current, self.current_col, row, ghost=True)
            self.draw_piece(self.current, self.current_col, 0, ghost=False)

        self.draw_ball()
        self.draw_hud()
        self.draw_overlay()
        pygame.display.flip()

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    pygame.quit()
                    sys.exit()
                if event.key == pygame.K_r:
                    self.reset()
                elif self.phase == "build":
                    if event.key in (pygame.K_w, pygame.K_UP) and self.current:
                        self.current.rotate()
                        self.clamp_piece()
                    elif event.key == pygame.K_SPACE:
                        self.install_piece()
                    elif event.key == pygame.K_RETURN:
                        self.start_play()
                elif self.phase == "play" and event.key == pygame.K_SPACE:
                    self.ball.jump()

    def run(self):
        running = True
        while running:
            dt = min(self.clock.tick(FPS)/1000.0, 1/30)
            self.handle_events()

            if self.phase == "build":
                self.update_build(dt)
            elif self.phase == "play":
                self.update_play(dt)

            self.draw()

if __name__ == "__main__":
    Game().run()
