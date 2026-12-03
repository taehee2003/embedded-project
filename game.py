import time, random
import board, digitalio
from PIL import Image, ImageDraw, ImageOps
from adafruit_rgb_display import st7789

W = H = 240
FPS = 20

cs  = digitalio.DigitalInOut(board.CE0)
dc  = digitalio.DigitalInOut(board.D25)
rst = digitalio.DigitalInOut(board.D24)

bl = digitalio.DigitalInOut(board.D26)
bl.switch_to_output()
bl.value = True

spi = board.SPI()
disp = st7789.ST7789(spi, width=W, height=H, rotation=180, y_offset=80,
                     cs=cs, dc=dc, rst=rst, baudrate=24000000)

def btn(pin):
    d = digitalio.DigitalInOut(pin)
    d.direction = digitalio.Direction.INPUT
    d.pull = digitalio.Pull.UP
    return d

LEFT, RIGHT = btn(board.D27), btn(board.D23)
JUMP = btn(board.D6)
DOWN = btn(board.D5)

# 시작화면
mode = "title"
title_pressed = False

def any_button():
    return (not JUMP.value) or (not DOWN.value)

#플레이어
player_image = Image.open("assets/knight_small.png").convert("RGBA")
player_image.thumbnail((35, 35))
player_image_right = ImageOps.mirror(player_image) 
player_width = player_image.width // 2
player_height = player_image.height // 2

img = Image.new("RGB", (W, H))
draw = ImageDraw.Draw(img)

player = [225, 200 - player_height]
speed = 2

#설정값
Gravity = 0.4
Velocity = 0.0
On_ground = True

prev = time.monotonic()
acc = 0.0
STEP = 1 / 60
stage = 1
facing = 1

# 문
door = Image.open("assets/door.png").convert("RGBA")
door.thumbnail((30, 30))

# 용암
lava = Image.open("assets/lava.png").convert("RGBA")
lava = lava.resize((240, 15))

#괴물
monster = Image.open("assets/monster.png").convert("RGBA")
monster.thumbnail((30, 30))
monster_width = monster.width // 2
monster_height = monster.height // 2

#보스
boss = Image.open("assets/boss.png").convert("RGBA")
boss_width = boss.width // 2
boss_height = boss.height // 2

# 스테이지 별 배경
STAGE_PILLARS = [
    [(210, 200, W),
    (170, 165, 185),
    (130, 130, 145),
    (90, 95, 105),
    (50, 60, 65),
    (0, 30, 30)],

    [(0,160, W)],

    [(0, 180, W)]
]
STAGE_START = [(225, 200 - player_height), (W - player_width, 160 -player_height), (20, 180 - player_height)]
STAGE_DOOR = [(2, 3), (5, 160 - 30), (W - 25, 180 - 30)]
BLOCK= [(60, 140, 75, 155)]

def game_stage(n):
    global stage, PILLARS, player, door_x, door_y, Velocity, On_ground, stand, timer, trap, monster_x, monster_x2, monster_dx, monster_dx2, monster_y, monster_y2, monster_dy, monster_dy2, monster_alive, monster2_alive
    stage = n
    PILLARS = STAGE_PILLARS[n-1]
    door_x, door_y = STAGE_DOOR[n-1] 
    player_x, player_y = STAGE_START[n-1]
    player = [player_x, player_y]
    Velocity = 0.0
    On_ground = True
    stand = 0
    timer = 0.0
    trap = False
    monster_x = random.randint(30, 90)
    monster_x2 = random.randint(110, 170)
    monster_dx = random.choice([1, -1])
    monster_dx2 = random.choice([1, -1])
    monster_y = 160 - monster.height
    monster_y2 = 160 - monster.height
    monster_dy = 0
    monster_dy2 = 0
    monster_alive = True
    monster2_alive = True



# 리셋 값
def reset_game():
    global player, Velocity, On_ground, stand, Pillar_on, timer, trap, stage
    Velocity = 0.0
    On_ground = True
    stand = 0
    Pillar_on = [True, True, True, True, True, True]
    timer = 0.0
    dead_timer = 0.0
    trap = False
    game_stage(1)

while True:
    now = time.monotonic()
    acc += now - prev
    prev = now
    if acc > 0.25:
        acc = 0.0

    while acc >= STEP:

        # 시작 화면
        if mode == "title":
            if any_button():
                title_pressed = True
            elif title_pressed:
                title_pressed = False
                reset_game()
                mode = "play"
            acc -= STEP
            continue
        
        # 사망 화면
        if mode == "dead":
            if dead_timer > 0:
                dead_timer -= STEP
            elif any_button():
                title_pressed = True
            elif title_pressed:
                title_pressed = False
                mode = "title"
            acc -= STEP
            continue
            
        # 기둥 타이머
        if timer > 0:
            timer -= STEP
            if timer <= 0:
                Pillar_on[3] = True
                

        # 좌우이동
        dx = 0
        if not LEFT.value:
            dx -= speed
        if not RIGHT.value:
            dx += speed
        player[0] += dx
        player[0] = max(player_width, min(W - player_width, player[0]))
        if dx > 0:
            facing = -1
        elif dx < 0:
            facing = 1


        # 기둥 옆면 충돌 판정
        feet = player[1] + player_height
        i = 0
        for x1, y1, x2 in PILLARS:
            if Pillar_on[i]:
                crash_x = player[0] + player_width > x1 and player[0] - player_width < x2
                if crash_x and feet > y1 + 1:
                    if dx > 0:
                        player[0] = x1 - player_width
                    elif dx < 0:
                        player[0] = x2 + player_width
            i += 1


        # 점프
        if not JUMP.value and On_ground:
            Velocity = - 6.5
            On_ground = False
            if stage == 2:
                if monster_y + monster.height >= 160:
                    monster_dy = -4.0
                if monster_y2 + monster.height >= 160:
                    monster_dy2 = -4.0

        # 밟기
        if not DOWN.value and not On_ground:
            Velocity += Gravity * 3

        # 기둥함정
        if stand == 2 and On_ground == False and trap == False:
            Pillar_on[3] = False
            timer = 0.8
            trap = True

        # 중력
        before_feet = player[1] + player_height
        Velocity += Gravity
        player[1] += Velocity
        after_feet = player[1] + player_height

        # 기둥 위 착지
        On_ground = False
        i = 0
        for x1, y1, x2 in PILLARS:
            if Pillar_on[i]:
                crash_x = player[0] + player_width > x1 and player[0] - player_width < x2
                if crash_x and Velocity >= 0 and before_feet <= y1 and after_feet >= y1:
                    player[1] = y1 - player_height
                    Velocity = 0.0
                    On_ground = True
                    stand = i
                    break
            i += 1

        # 블럭 밟는 판정
        if stage == 3:
            for bx1, by1, bx2, by2 in BLOCK:
                on_block = player[0] + player_width > bx1 and player[0] - player_width < bx2
                if on_block and Velocity >= 0 and before_feet <= by1 and after_feet >= by1:
                    player[1] = by1 - player_height
                    Velocity = -10.0
                    On_ground = False
                elif on_block and Velocity < 0 and by1 < player[1] - player_height < by2:
                    player[1] = by2 + player_height
                    Velocity = 0.0
    
        

        if player[0] + player_width > door_x and player[0] - player_width < door_x:
            if stage < len(STAGE_PILLARS):
                game_stage(stage + 1)

        if stage == 2:
            if monster_alive:
                monster_x += monster_dx * 0.5
                if monster_x - monster_width > 180:
                    monster_dx = -1
                if monster_x - monster_width < 20:
                    monster_dx = 1

                monster_dy += Gravity
                monster_y += monster_dy
                if monster_y + monster.height >= 160:
                    monster_y = 160 - monster.height
                    monster_dy = 0

            if monster2_alive:
                monster_x2 += monster_dx2 * 0.3
                if monster_x2 - monster_width > 180:
                    monster_dx2 = -1
                if monster_x2 - monster_width < 20:
                    monster_dx2 = 1
        
                monster_dy2 += Gravity
                monster_y2 += monster_dy2
                if monster_y2 + monster.height >= 160:
                    monster_y2 = 160 - monster.height
                    monster_dy2 = 0

            player_left = player[0] - player_width
            player_right = player[0] + player_width
            player_top = player[1] - player_height
            player_bottom = player[1] + player_height

            monster_left = monster_x + 3
            monster_right = monster_x + monster.width - 3
            monster_top = monster_y + 3
            monster_bottom = monster_y + monster.height - 3

            monster2_left = monster_x2 + 3
            monster2_right = monster_x2 + monster.width - 3
            monster2_top = monster_y2 + 3
            monster2_bottom = monster_y2 + monster.height - 3

            hit1 = (player_right > monster_left and player_left < monster_right and player_bottom > monster_top and player_top < monster_bottom)
            hit2 = (player_right > monster2_left and player_left < monster2_right and player_bottom > monster2_top and player_top < monster2_bottom)

            if hit1 and monster_alive:
                if Velocity > 0 and before_feet <= monster_top + 6:
                    monster_alive = False
                    Velocity = -2.0
                else:
                    mode = "dead"
                    dead_timer = 1.0
                    title_pressed = False

            if hit2 and monster2_alive:
                if Velocity > 0 and before_feet <= monster2_top + 6:
                    monster2_alive = False
                    Velocity = -2.0
                else:
                    mode = "dead"
                    dead_timer = 1.0
                    title_pressed = False


        # 떨어졌을 때
        if after_feet >= 230:
            mode = "dead"
            dead_timer = 1.0
            title_pressed = False

        acc -= STEP


    # 시작 화면 및 배경 그리기
    if mode == "title":
        draw.rectangle((0, 0, W, H), fill=(30, 30, 40))
        draw.text((25, 60), "REGRET TOWER", fill=(230, 70, 50), font_size = 26)
        draw.text((60, 175), "PRESS ANY BUTTON", fill=(255, 255, 255), font_size = 13)

    elif mode == "dead" and dead_timer <= 0:
        draw.rectangle((0, 0, W, H), fill = (60, 10, 5))
        draw.text((45, 60), "GAME OVER", fill = (255, 140, 30), font_size = 26)
        draw.text((60, 175), "PRESS ANY BUTTON", fill=(255, 255, 255), font_size = 13)

    else:
        if stage == 3:
            draw.rectangle((0, 0, W, H), fill=(120, 20, 25))
            for bx1, by1, bx2, by2 in BLOCK:
                draw.rectangle((bx1, by1, bx2, by2), fill=(230, 190, 40), outline=(90, 60, 10))
            img.paste(boss, (int(W/2 - boss_width), int(160 - boss_height)), boss)
        else:
            draw.rectangle((0, 0, W, H), fill=(100, 100, 100))
        j = 0
        for x1, y1, x2 in PILLARS:
            if Pillar_on[j]:
                if stage == 3:
                    draw.rectangle((x1, y1, x2, H), fill=(60, 15, 20))
                else:
                     draw.rectangle((x1, y1, x2, H), fill=(150, 150, 150))
            j += 1
            img.paste(door, (door_x, door_y), door)
            if stage == 1:
                img.paste(lava, (0, 240 - 15), lava)
            if stage == 2:
                if monster_alive:
                    img.paste(monster, (int(monster_x), int(monster_y)), monster)
                if monster2_alive:
                    img.paste(monster, (int(monster_x2), int(monster_y2)), monster)
    
              
        

        # 기사
        if facing < 0:
            knight = player_image_right
        
        else:
            knight = player_image
        if mode != "dead" or dead_timer > 0.5:
            img.paste(knight, (int(player[0] - player_width), int(player[1] - player_height)), knight)
    
    disp.image(img)

    time.sleep(max(0, 1 / FPS - (time.monotonic() - now)))

