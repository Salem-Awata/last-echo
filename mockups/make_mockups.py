import os, math, pygame
os.environ["SDL_VIDEODRIVER"] = "dummy"
pygame.init()
W, H = 1280, 720
scr = pygame.display.set_mode((W, H))
FONT = {}
def f(sz):
    if sz not in FONT: FONT[sz] = pygame.font.Font(None, sz)
    return FONT[sz]

def backdrop(bg, grid, dim=0):
    scr.fill(bg)
    for x in range(0, W, 64):
        pygame.draw.line(scr, grid, (x, 90), (x + 40, H))
    for y in range(90, H, 56):
        pygame.draw.line(scr, grid, (0, y), (W, y))
    pygame.draw.rect(scr, tuple(min(255, c + 10) for c in grid), (0, 70, W, 20), 2)
    # faux actors
    glow((1020, 470), 26, (60, 220, 255))          # player
    glow((300, 260), 18, (255, 70, 90))            # enemy
    glow((520, 560), 16, (255, 90, 200))
    glow((760, 220), 14, (255, 160, 60))
    for bx, by in ((880, 430), (940, 400), (860, 500)):
        pygame.draw.circle(scr, (255, 230, 120), (bx, by), 4)
    if dim:
        ov = pygame.Surface((W, H), pygame.SRCALPHA)
        ov.fill((0, 0, 0, dim))
        scr.blit(ov, (0, 0))

def glow(pos, r, col):
    for i in range(3, 0, -1):
        s = pygame.Surface((r * i * 2, r * i * 2), pygame.SRCALPHA)
        pygame.draw.circle(s, (*col, 40), (r * i, r * i), r * i)
        scr.blit(s, (pos[0] - r * i, pos[1] - r * i))
    pygame.draw.circle(scr, col, pos, r)

def txt(s, sz, col, pos, anchor="topleft"):
    img = f(sz).render(s, True, col)
    r = img.get_rect(**{anchor: pos})
    scr.blit(img, r)
    return r

def health_a(x, y, hp=84, mx=100, trail=91):
    txt("INTEGRITY", 20, (150, 170, 195), (x, y))
    bar = pygame.Rect(x, y + 26, 330, 22)
    pygame.draw.rect(scr, (16, 26, 42), bar.inflate(8, 8), border_radius=3)
    tw = int(bar.w * trail / mx)
    pygame.draw.rect(scr, (140, 40, 55), (bar.x, bar.y, tw, bar.h), border_radius=3)
    hw = int(bar.w * hp / mx)
    pygame.draw.rect(scr, (70, 230, 140), (bar.x, bar.y, hw, bar.h), border_radius=3)
    for i in range(1, 10):
        px = bar.x + int(bar.w * i / 10)
        pygame.draw.line(scr, (10, 16, 26), (px, bar.y), (px, bar.y + bar.h))
    pygame.draw.rect(scr, (90, 200, 255), bar.inflate(8, 8), 2, border_radius=3)
    txt(f"{hp}", 24, (220, 240, 255), (bar.right + 14, bar.y - 4))

def health_b(x, y, hp=84, mx=100, trail=91):
    txt("HULL", 20, (200, 160, 90), (x, y))
    bar = pygame.Rect(x, y + 26, 330, 22)
    pts_off = [(bar.x, bar.y), (bar.right + 8, bar.y), (bar.right, bar.bottom), (bar.x, bar.bottom)]
    pygame.draw.polygon(scr, (24, 20, 14), pts_off)
    tw = int(bar.w * trail / mx)
    pygame.draw.polygon(scr, (150, 45, 25), [(bar.x, bar.y), (bar.x + tw, bar.y), (bar.x + tw, bar.bottom), (bar.x, bar.bottom)])
    hw = int(bar.w * hp / mx)
    pygame.draw.polygon(scr, (255, 176, 46), [(bar.x, bar.y), (bar.x + hw, bar.y), (bar.x + hw, bar.bottom), (bar.x, bar.bottom)])
    for i in range(1, 10):
        px = bar.x + int(bar.w * i / 10)
        pygame.draw.line(scr, (12, 10, 8), (px, bar.y), (px, bar.y + bar.h), 2)
    pygame.draw.polygon(scr, (255, 179, 71), pts_off, 2)
    txt(f"{hp}", 24, (255, 220, 170), (bar.right + 14, bar.y - 4))

def wave_a(cx, y):
    txt("WAVE 7", 34, (120, 220, 255), (cx, y), "midtop")
    txt("ENEMIES 12", 19, (160, 180, 205), (cx, y + 40), "midtop")
    for i in range(14):
        c = (120, 220, 255) if i < 8 else (50, 70, 95)
        pygame.draw.rect(scr, c, (cx - 120 + i * 18, y + 64, 12, 6))

def wave_b(cx, y):
    txt("WAVE 7", 34, (255, 179, 71), (cx, y), "midtop")
    txt("HOSTILES 12", 19, (200, 180, 150), (cx, y + 40), "midtop")
    for i in range(14):
        c = (255, 179, 71) if i < 8 else (60, 55, 45)
        pygame.draw.rect(scr, c, (cx - 120 + i * 18, y + 64, 12, 6))

def coins_a(x, y):
    pygame.draw.polygon(scr, (255, 214, 80), [(x + 12, y), (x + 24, y + 12), (x + 12, y + 24), (x, y + 12)])
    pygame.draw.polygon(scr, (255, 240, 170), [(x + 12, y + 5), (x + 19, y + 12), (x + 12, y + 19), (x + 5, y + 12)])
    txt("126", 28, (255, 230, 140), (x + 36, y - 4))

def coins_b(x, y):
    pygame.draw.polygon(scr, (46, 196, 182), [(x + 12, y), (x + 24, y + 12), (x + 12, y + 24), (x, y + 12)])
    pygame.draw.line(scr, (180, 240, 235), (x + 12, y + 6), (x + 12, y + 18), 2)
    txt("126", 28, (46, 196, 182), (x + 36, y - 4))

def weapon_a(x, y):
    w, h = 330, 96
    r = pygame.Rect(x - w, y - h, w, h)
    pygame.draw.rect(scr, (14, 24, 40), r, border_radius=4)
    pygame.draw.rect(scr, (70, 200, 255), r, 2, border_radius=4)
    txt("SCATTER  MK2", 26, (225, 240, 255), (r.x + 14, r.y + 8))
    txt("AMMO  ∞", 20, (140, 190, 230), (r.x + 14, r.y + 40))
    pygame.draw.circle(scr, (70, 230, 140), (r.right - 26, r.y + 26), 14, 3)
    pygame.draw.line(scr, (70, 230, 140), (r.right - 26, r.y + 26), (r.right - 26, r.y + 16), 3)
    for i in range(3):
        c = (70, 200, 255) if i == 1 else (45, 65, 90)
        pygame.draw.rect(scr, c, (r.x + 14 + i * 100, r.bottom - 16, 92, 8), border_radius=2)

def weapon_b(x, y):
    w, h = 330, 96
    r = pygame.Rect(x - w, y - h, w, h)
    off = [(r.x + 12, r.y), (r.right, r.y), (r.right - 12, r.bottom), (r.x, r.bottom)]
    pygame.draw.polygon(scr, (22, 20, 16), off)
    pygame.draw.polygon(scr, (255, 179, 71), off, 2)
    txt("SCATTER  MK2", 26, (255, 226, 180), (r.x + 16, r.y + 8))
    txt("AMMO  --", 20, (200, 170, 120), (r.x + 16, r.y + 40))
    pygame.draw.circle(scr, (46, 196, 182), (r.right - 26, r.y + 26), 14, 2)
    pygame.draw.line(scr, (46, 196, 182), (r.right - 26, r.y + 26), (r.right - 26, r.y + 14), 2)
    for i in range(3):
        c = (255, 179, 71) if i == 1 else (70, 62, 50)
        pygame.draw.polygon(scr, c, [(r.x + 14 + i * 100, r.bottom - 16), (r.x + 106 + i * 100, r.bottom - 16), (r.x + 100 + i * 100, r.bottom - 8), (r.x + 8 + i * 100, r.bottom - 8)])

def dash_a(x, y):
    txt("DASH", 18, (150, 170, 195), (x, y))
    for i in range(2):
        c = (90, 200, 255) if i == 0 else (40, 60, 85)
        pygame.draw.rect(scr, c, (x + 62 + i * 26, y + 2, 18, 14), border_radius=7)

def dash_b(x, y):
    txt("DASH", 18, (200, 170, 120), (x, y))
    for i in range(2):
        c = (255, 179, 71) if i == 0 else (66, 58, 46)
        pygame.draw.polygon(scr, c, [(x + 62 + i * 26, y + 2), (x + 80 + i * 26, y + 2), (x + 74 + i * 26, y + 16), (x + 56 + i * 26, y + 16)])

def caption(s, col):
    ov = pygame.Surface((W, 30), pygame.SRCALPHA); ov.fill((0, 0, 0, 170))
    scr.blit(ov, (0, H - 30))
    txt(s, 18, col, (W // 2, H - 15), "center")

# ---------------- OPTION A : STEEL GRID ----------------
A_BG, A_GRID, A_PANEL, A_LINE, A_ACC, A_TXT, A_DNG = (11,18,32),(24,36,58),(14,24,40),(42,63,95),(53,224,255),(223,233,245),(255,71,87)
def corner_a():
    txt("LAST ECHO", 22, (90, 130, 170), (20, 16))

# HUD A
backdrop(A_BG, A_GRID); corner_a()
health_a(24, 18); wave_a(W // 2, 14); coins_a(W - 150, 20)
weapon_a(W - 24, H - 24); dash_a(24, H - 46)
caption("OPTION A - STEEL GRID | HUD: health top-left, wave top-center, credits top-right, weapon+cooldown bottom-right", (140, 190, 230))
pygame.image.save(scr, "mockups/A1_hud.png")

# PAUSE A
backdrop(A_BG, A_GRID, dim=170); corner_a()
p = pygame.Rect(W//2 - 280, 130, 560, 430)
pygame.draw.rect(scr, A_PANEL, p, border_radius=6)
pygame.draw.rect(scr, A_ACC, p, 2, border_radius=6)
txt("PAUSED", 44, A_TXT, (p.centerx, p.y + 36), "center")
labels = ["RESUME", "RESTART", "SOUND: ON", "SETTINGS", "QUIT TO TITLE"]
for i, lb in enumerate(labels):
    br = pygame.Rect(p.x + 60, p.y + 100 + i * 62, 440, 48)
    hov = (i == 0)
    pygame.draw.rect(scr, (20, 40, 62) if hov else (16, 28, 46), br, border_radius=4)
    pygame.draw.rect(scr, A_ACC if hov else A_LINE, br, 2, border_radius=4)
    if hov:
        pygame.draw.polygon(scr, A_ACC, [(br.x + 18, br.centery - 7), (br.x + 30, br.centery), (br.x + 18, br.centery + 7)])
    txt(lb, 26, A_TXT if hov else (170, 190, 215), (br.centerx + (8 if hov else 0), br.centery), "center")
caption("OPTION A - STEEL GRID | PAUSE: arrow + bright border = hover, all 5 buttons visible", (140, 190, 230))
pygame.image.save(scr, "mockups/A2_pause.png")

# SHOP A
backdrop(A_BG, A_GRID, dim=170); corner_a()
txt("ARMORY", 42, A_TXT, (W // 2, 52), "center")
coins_a(W // 2 - 60, 100)
txt("AUTO-SKIP 3.2s", 20, (150, 170, 195), (W // 2, 148), "center")
cards = [("OVERCLOCK", "+18% fire rate", 60, "affordable"),
         ("PLATING", "+25 max integrity", 90, "hover"),
         ("ECHO CELL", "dash charge +1", 140, "too expensive")]
for i, (nm, eff, price, st) in enumerate(cards):
    cw, ch = 340, 330
    cx = W // 2 + (i - 1) * 372
    cr = pygame.Rect(cx - cw // 2, 190, cw, ch)
    lift = -10 if st == "hover" else 0
    cr.y += lift
    pygame.draw.rect(scr, (20, 40, 62) if st == "hover" else A_PANEL, cr, border_radius=6)
    pygame.draw.rect(scr, A_ACC if st == "hover" else A_LINE, cr, 2 if st != "hover" else 3, border_radius=6)
    pygame.draw.rect(scr, (53, 224, 255) if i == 0 else ((160, 120, 255) if i == 1 else (255, 170, 60)), (cr.x, cr.y, cw, 6), border_radius=2)
    txt(nm, 30, A_TXT, (cr.centerx, cr.y + 44), "center")
    txt(eff, 21, (165, 195, 225), (cr.centerx, cr.y + 92), "center")
    txt("stacks x2 max", 17, (110, 135, 165), (cr.centerx, cr.y + 126), "center")
    for k in range(3):
        pygame.draw.rect(scr, (30, 48, 74), (cr.x + 24, cr.y + 156 + k * 30, cw - 48, 18), border_radius=3)
    pr = pygame.Rect(cr.centerx - 70, cr.y + 262, 140, 40)
    afford = st != "too expensive"
    pygame.draw.rect(scr, (40, 60, 88) if afford else (50, 26, 30), pr, border_radius=20)
    pygame.draw.rect(scr, (255, 214, 80) if afford else A_DNG, pr, 2, border_radius=20)
    pygame.draw.polygon(scr, (255, 214, 80) if afford else A_DNG, [(pr.x + 18, pr.centery - 8), (pr.x + 28, pr.centery), (pr.x + 18, pr.centery + 8)])
    txt(str(price), 24, (255, 230, 140) if afford else A_DNG, (pr.centerx + 8, pr.centery), "center")
    if st == "hover":
        txt("1  BUY", 20, A_ACC, (cr.centerx, cr.y + 310), "center")
caption("OPTION A - STEEL GRID | SHOP: middle = hover (lifted, BUY shown), right = unaffordable (red price)", (140, 190, 230))
pygame.image.save(scr, "mockups/A3_shop.png")

# ---------------- OPTION B : EMBER SIGNAL ----------------
B_BG, B_GRID, B_PANEL, B_LINE, B_ACC, B_ACC2, B_TXT, B_DNG = (10,10,12),(26,25,22),(20,19,17),(58,54,46),(255,179,71),(46,196,182),(240,232,220),(255,82,82)
def corner_b():
    txt("LAST ECHO", 22, (150, 120, 70), (20, 16))

# HUD B
backdrop(B_BG, B_GRID); corner_b()
health_b(24, 18); wave_b(W // 2, 14); coins_b(W - 150, 20)
weapon_b(W - 24, H - 24); dash_b(24, H - 46)
caption("OPTION B - EMBER SIGNAL | HUD: amber hull, teal credits, chamfered panels", (220, 180, 120))
pygame.image.save(scr, "mockups/B1_hud.png")

# PAUSE B
backdrop(B_BG, B_GRID, dim=175); corner_b()
p = pygame.Rect(W//2 - 280, 130, 560, 430)
pts = [(p.x + 16, p.y), (p.right, p.y), (p.right, p.bottom - 16), (p.right - 16, p.bottom), (p.x, p.bottom), (p.x, p.y + 16)]
pygame.draw.polygon(scr, B_PANEL, pts)
pygame.draw.polygon(scr, B_ACC, pts, 2)
txt("PAUSED", 44, B_TXT, (p.centerx, p.y + 36), "center")
for i, lb in enumerate(["RESUME", "RESTART", "SOUND: ON", "SETTINGS", "QUIT TO TITLE"]):
    br = pygame.Rect(p.x + 60, p.y + 100 + i * 62, 440, 48)
    hov = (i == 3)
    pts = [(br.x, br.y), (br.right - 10, br.y), (br.right, br.bottom), (br.x + 10, br.bottom)]
    pygame.draw.polygon(scr, (34, 30, 22) if hov else (24, 22, 19), pts)
    pygame.draw.polygon(scr, B_ACC if hov else B_LINE, pts, 2)
    if hov:
        pygame.draw.polygon(scr, B_ACC, [(br.x + 16, br.centery - 7), (br.x + 28, br.centery), (br.x + 16, br.centery + 7)])
    txt(lb, 26, B_ACC if hov else (185, 172, 150), (br.centerx + (8 if hov else 0), br.centery), "center")
caption("OPTION B - EMBER SIGNAL | PAUSE: SETTINGS shown hovered", (220, 180, 120))
pygame.image.save(scr, "mockups/B2_pause.png")

# SHOP B
backdrop(B_BG, B_GRID, dim=175); corner_b()
txt("ARMORY", 42, B_TXT, (W // 2, 52), "center")
coins_b(W // 2 - 60, 100)
txt("AUTO-SKIP 3.2s", 20, (200, 170, 120), (W // 2, 148), "center")
cards = [("OVERCLOCK", "+18% fire rate", 60, "affordable"),
         ("PLATING", "+25 hull", 90, "hover"),
         ("ECHO CELL", "dash charge +1", 140, "too expensive")]
for i, (nm, eff, price, st) in enumerate(cards):
    cw, ch = 340, 330
    cx = W // 2 + (i - 1) * 372
    cr = pygame.Rect(cx - cw // 2, 190, cw, ch)
    lift = -10 if st == "hover" else 0
    cr.y += lift
    pts = [(cr.x + 18, cr.y), (cr.right, cr.y), (cr.right, cr.bottom - 18), (cr.right - 18, cr.bottom), (cr.x, cr.bottom), (cr.x, cr.y + 18)]
    pygame.draw.polygon(scr, (34, 30, 22) if st == "hover" else B_PANEL, pts)
    pygame.draw.polygon(scr, B_ACC if st == "hover" else B_LINE, pts, 3 if st == "hover" else 2)
    pygame.draw.polygon(scr, B_ACC if i == 0 else (B_ACC2 if i == 1 else (200, 90, 40)), [(cr.x + 2, cr.y + 2), (cr.right - 2, cr.y + 2), (cr.right - 20, cr.y + 10), (cr.x + 20, cr.y + 10)])
    txt(nm, 30, B_TXT, (cr.centerx, cr.y + 44), "center")
    txt(eff, 21, (200, 178, 140), (cr.centerx, cr.y + 92), "center")
    txt("stacks x2 max", 17, (140, 124, 96), (cr.centerx, cr.y + 126), "center")
    for k in range(3):
        pygame.draw.line(scr, (44, 40, 32), (cr.x + 24, cr.y + 165 + k * 30), (cr.right - 24, cr.y + 165 + k * 30), 2)
    pr = pygame.Rect(cr.centerx - 70, cr.y + 262, 140, 40)
    afford = st != "too expensive"
    pygame.draw.polygon(scr, (40, 34, 22) if afford else (44, 20, 18), [(pr.x, pr.y + 20), (pr.x + 20, pr.y), (pr.right - 20, pr.y), (pr.right, pr.y + 20), (pr.right - 20, pr.bottom), (pr.x + 20, pr.bottom)])
    pygame.draw.polygon(scr, B_ACC if afford else B_DNG, [(pr.x, pr.y + 20), (pr.x + 20, pr.y), (pr.right - 20, pr.y), (pr.right, pr.y + 20), (pr.right - 20, pr.bottom), (pr.x + 20, pr.bottom)], 2)
    pygame.draw.polygon(scr, B_ACC2 if afford else B_DNG, [(pr.x + 18, pr.centery - 8), (pr.x + 28, pr.centery), (pr.x + 18, pr.centery + 8)])
    txt(str(price), 24, B_ACC2 if afford else B_DNG, (pr.centerx + 8, pr.centery), "center")
    if st == "hover":
        txt("1  BUY", 20, B_ACC, (cr.centerx, cr.y + 310), "center")
caption("OPTION B - EMBER SIGNAL | SHOP: middle = hover, right = unaffordable", (220, 180, 120))
pygame.image.save(scr, "mockups/B3_shop.png")

print("done")
