
import pygame
import sys

pygame.init()

# 화면 설정
SCREEN_WIDTH = 800
SCREEN_HEIGHT = 600

screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
pygame.display.set_caption("Block Escape")

clock = pygame.time.Clock()

# 색상
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
BLUE = (50, 100, 180)
GRAY = (100, 100, 100)

# 폰트
font = pygame.font.SysFont("malgungothic", 40)
button_font = pygame.font.SysFont("malgungothic", 28)

# 화면 상태
MENU = "menu"
STAGE_SELECT = "stage_select"
PLAYING = "playing"

current_screen = MENU
selected_stage = 0


# 텍스트 출력 함수
def draw_text(text, font, color, x, y):
    image = font.render(text, True, color)
    rect = image.get_rect(center=(x, y))
    screen.blit(image, rect)


# 버튼 출력 함수
def draw_button(text, rect, color):
    pygame.draw.rect(screen, color, rect, border_radius=10)
    draw_text(
        text,
        button_font,
        WHITE,
        rect.centerx,
        rect.centery
    )


# 초기 화면
def draw_menu():
    screen.fill(BLACK)

    draw_text("BLOCK ESCAPE", font, WHITE, 400, 180)

    start_button = pygame.Rect(300, 300, 200, 60)
    exit_button = pygame.Rect(300, 390, 200, 60)

    draw_button("START", start_button, BLUE)
    draw_button("EXIT", exit_button, GRAY)

    return start_button, exit_button


# 스테이지 선택 화면
def draw_stage_select():
    screen.fill(BLACK)

    draw_text("SELECT STAGE", font, WHITE, 400, 120)

    stage_buttons = []

    for i in range(3):
        x = 150 + i * 180
        rect = pygame.Rect(x, 250, 140, 100)

        draw_button(f"STAGE {i + 1}", rect, BLUE)
        stage_buttons.append(rect)

    back_button = pygame.Rect(300, 450, 200, 60)
    draw_button("BACK", back_button, GRAY)

    return stage_buttons, back_button


# 게임 화면
def draw_game():
    screen.fill((30, 30, 30))

    draw_text(
        f"STAGE {selected_stage}",
        font,
        WHITE,
        400,
        200
    )

    draw_text(
        "GAME START!",
        button_font,
        WHITE,
        400,
        300
    )


# 게임 반복문
running = True

while running:

    screen.fill(BLACK)

    for event in pygame.event.get():

        if event.type == pygame.QUIT:
            running = False

        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:

                mouse_pos = event.pos

                # 초기 화면
                if current_screen == MENU:
                    start_button = pygame.Rect(
                        300, 300, 200, 60
                    )

                    exit_button = pygame.Rect(
                        300, 390, 200, 60
                    )

                    if start_button.collidepoint(mouse_pos):
                        current_screen = STAGE_SELECT

                    elif exit_button.collidepoint(mouse_pos):
                        running = False

                # 스테이지 선택 화면
                elif current_screen == STAGE_SELECT:

                    for i in range(3):
                        rect = pygame.Rect(
                            150 + i * 180,
                            250,
                            140,
                            100
                        )

                        if rect.collidepoint(mouse_pos):
                            selected_stage = i + 1
                            current_screen = PLAYING

                    back_button = pygame.Rect(
                        300, 450, 200, 60
                    )

                    if back_button.collidepoint(mouse_pos):
                        current_screen = MENU

    # 현재 화면 그리기
    if current_screen == MENU:
        draw_menu()

    elif current_screen == STAGE_SELECT:
        draw_stage_select()

    elif current_screen == PLAYING:
        draw_game()

    pygame.display.update()
    clock.tick(60)

pygame.quit()
sys.exit()
