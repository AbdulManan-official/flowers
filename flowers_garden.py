import math
import random
import sys
import pygame

WIDTH, HEIGHT = 1120, 760
FPS = 60


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_color(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def ease_out_cubic(t):
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def cubic_bezier(p0, p1, p2, p3, t):
    u = 1.0 - t
    tt = t * t
    uu = u * u
    uuu = uu * u
    ttt = tt * t
    return (
        uuu * p0[0] + 3 * uu * t * p1[0] + 3 * u * tt * p2[0] + ttt * p3[0],
        uuu * p0[1] + 3 * uu * t * p1[1] + 3 * u * tt * p2[1] + ttt * p3[1],
    )


def make_glow_surface(radius, color, max_alpha=95):
    size = radius * 2
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    for r in range(radius, 0, -3):
        alpha = int(max_alpha * ((1.0 - r / radius) ** 2.2))
        if alpha > 0:
            pygame.draw.circle(surf, (*color, alpha), (radius, radius), r)
    return surf


def make_sky_background():
    bg = pygame.Surface((WIDTH, HEIGHT))
    top_col = (6, 7, 18)
    bot_col = (16, 12, 32)
    for y in range(HEIGHT):
        c = lerp_color(top_col, bot_col, y / HEIGHT)
        pygame.draw.line(bg, c, (0, y), (WIDTH, y))
    return bg


def draw_silk_petal(surface, center, angle, length, width, c_outer, c_mid, c_inner):
    """Draws a soft, translucent, multi-layered silk petal with a glowing rim."""
    if length < 4 or width < 2:
        return
    pad = int(length + 12)
    tmp = pygame.Surface((pad * 2, pad * 2), pygame.SRCALPHA)
    oc = (pad, pad)

    ca, sa = math.cos(angle), math.sin(angle)
    px, py = -sa, ca

    def poly_pts(l_sc, w_sc):
        ln = length * l_sc
        wd = width * w_sc
        tip = (oc[0] + ca * ln, oc[1] + sa * ln)
        c1_l = (oc[0] + ca * ln * 0.34 + px * wd, oc[1] + sa * ln * 0.34 + py * wd)
        c2_l = (oc[0] + ca * ln * 0.78 + px * wd * 0.68, oc[1] + sa * ln * 0.78 + py * wd * 0.68)
        c1_r = (oc[0] + ca * ln * 0.34 - px * wd, oc[1] + sa * ln * 0.34 - py * wd)
        c2_r = (oc[0] + ca * ln * 0.78 - px * wd * 0.68, oc[1] + sa * ln * 0.78 - py * wd * 0.68)
        l_pts = [cubic_bezier(oc, c1_l, c2_l, tip, i / 12) for i in range(13)]
        r_pts = [cubic_bezier(oc, c1_r, c2_r, tip, i / 12) for i in range(12, -1, -1)]
        return l_pts + r_pts

    outer_pts = poly_pts(1.0, 1.0)
    pygame.draw.polygon(tmp, (*c_outer, 205), outer_pts)
    pygame.draw.polygon(tmp, (*c_mid, 215), poly_pts(0.84, 0.76))
    pygame.draw.polygon(tmp, (*c_inner, 225), poly_pts(0.56, 0.48))
    # Soft luminous rim
    pygame.draw.aalines(tmp, (*c_inner, 140), True, outer_pts)
    surface.blit(tmp, (center[0] - pad, center[1] - pad))


def draw_leaf(surface, base, angle, length, width, c_dark, c_light, c_vein):
    if length < 4 or width < 2:
        return
    ca, sa = math.cos(angle), math.sin(angle)
    px, py = -sa, ca
    tip = (base[0] + ca * length, base[1] + sa * length)
    c1_l = (base[0] + ca * length * 0.30 + px * width, base[1] + sa * length * 0.30 + py * width)
    c2_l = (base[0] + ca * length * 0.72 + px * width * 0.55, base[1] + sa * length * 0.72 + py * width * 0.55)
    c1_r = (base[0] + ca * length * 0.30 - px * width, base[1] + sa * length * 0.30 - py * width)
    c2_r = (base[0] + ca * length * 0.72 - px * width * 0.55, base[1] + sa * length * 0.72 - py * width * 0.55)

    l_pts = [cubic_bezier(base, c1_l, c2_l, tip, i / 12) for i in range(13)]
    r_pts = [cubic_bezier(base, c1_r, c2_r, tip, i / 12) for i in range(12, -1, -1)]
    pygame.draw.polygon(surface, c_dark, l_pts + r_pts)

    c1_m = (base[0] + ca * length * 0.30 + px * width * 0.42, base[1] + sa * length * 0.30 + py * width * 0.42)
    c2_m = (base[0] + ca * length * 0.72 + px * width * 0.22, base[1] + sa * length * 0.72 + py * width * 0.22)
    m_pts = [cubic_bezier(base, c1_m, c2_m, tip, i / 12) for i in range(12, -1, -1)]
    pygame.draw.polygon(surface, c_light, l_pts + m_pts)
    pygame.draw.aaline(surface, c_vein, base, (base[0] + ca * length * 0.90, base[1] + sa * length * 0.90))


class GrassBlade:
    def __init__(self, x, base_y, height, lean, color_base, color_tip, phase):
        self.x = x
        self.base_y = base_y
        self.height = height
        self.lean = lean
        self.color_base = color_base
        self.color_tip = color_tip
        self.phase = phase

    def draw(self, surface, t, growth, mouse_x):
        if growth <= 0.01:
            return
        h = self.height * ease_out_cubic(growth)
        dist = abs(mouse_x - self.x)
        mouse_push = max(0.0, 1.0 - dist / 240.0) * (1 if self.x >= mouse_x else -1) * 24.0
        sway = math.sin(t * 1.2 + self.phase) * 11.0 + mouse_push

        p0 = (self.x, self.base_y)
        p1 = (self.x + self.lean * 0.3 + sway * 0.2, self.base_y - h * 0.35)
        p2 = (self.x + self.lean * 0.75 + sway * 0.65, self.base_y - h * 0.72)
        p3 = (self.x + self.lean + sway, self.base_y - h)

        pts_l, pts_r = [], []
        for i in range(13):
            u = i / 12
            pt = cubic_bezier(p0, p1, p2, p3, u)
            w = (1.0 - u) * 5.5
            pts_l.append((pt[0] - w, pt[1]))
            pts_r.append((pt[0] + w, pt[1]))
        col = lerp_color(self.color_base, self.color_tip, 0.55)
        pygame.draw.polygon(surface, col, pts_l + list(reversed(pts_r)))


class Particle:
    def __init__(self, x=None, y=None, is_heart=False):
        self.x = x if x is not None else random.uniform(60, WIDTH - 60)
        self.y = y if y is not None else random.uniform(70, HEIGHT - 100)
        self.vx = random.uniform(-10, 10)
        self.vy = random.uniform(-24, -9)
        self.phase = random.uniform(0, math.pi * 2)
        self.size = random.uniform(2.2, 4.2)
        self.is_heart = is_heart
        self.color = random.choice([(255, 215, 145), (255, 160, 210), (195, 175, 255), (150, 245, 225)])

    def update(self, dt):
        self.x += self.vx * dt + math.sin(self.y * 0.02 + self.phase) * 8 * dt
        self.y += self.vy * dt
        if self.y < -20:
            self.y = HEIGHT - 95
            self.x = random.uniform(60, WIDTH - 60)

    def draw(self, surface, t):
        tw = 0.45 + 0.55 * math.sin(t * 3.0 + self.phase)
        alpha = int(200 * tw)
        if self.is_heart:
            s = self.size * 1.4
            pts = [
                (self.x, self.y + s),
                (self.x - s * 1.2, self.y - s * 0.2),
                (self.x - s * 0.6, self.y - s * 0.9),
                (self.x, self.y - s * 0.35),
                (self.x + s * 0.6, self.y - s * 0.9),
                (self.x + s * 1.2, self.y - s * 0.2),
            ]
            tmp = pygame.Surface((30, 30), pygame.SRCALPHA)
            shifted = [(p[0] - self.x + 15, p[1] - self.y + 15) for p in pts]
            pygame.draw.polygon(tmp, (*self.color, alpha), shifted)
            surface.blit(tmp, (self.x - 15, self.y - 15))
        else:
            r = max(1, int(self.size * tw))
            tmp = pygame.Surface((r * 6, r * 6), pygame.SRCALPHA)
            pygame.draw.circle(tmp, (*self.color, alpha // 3), (r * 3, r * 3), r * 3)
            pygame.draw.circle(tmp, (*self.color, alpha), (r * 3, r * 3), r)
            surface.blit(tmp, (self.x - r * 3, self.y - r * 3))


BOUQUETS = [
    {
        "name": "1 / 5  —  Crimson Velvet Roses",
        "kind": "rose",
        "glow": (255, 70, 120),
        "c_outer": (155, 18, 52),
        "c_mid": (225, 55, 100),
        "c_inner": (255, 175, 200),
        "center": (255, 220, 115),
    },
    {
        "name": "2 / 5  —  Midnight Violet Lilies",
        "kind": "lily",
        "glow": (180, 105, 255),
        "c_outer": (120, 45, 215),
        "c_mid": (190, 125, 255),
        "c_inner": (240, 215, 255),
        "center": (255, 225, 120),
    },
    {
        "name": "3 / 5  —  Champagne & Peach Peonies",
        "kind": "dahlia",
        "glow": (255, 155, 95),
        "c_outer": (225, 75, 65),
        "c_mid": (255, 155, 105),
        "c_inner": (255, 225, 185),
        "center": (255, 235, 135),
    },
    {
        "name": "4 / 5  —  Royal Blush Tulips",
        "kind": "tulip",
        "glow": (255, 120, 180),
        "c_outer": (210, 50, 115),
        "c_mid": (255, 125, 175),
        "c_inner": (255, 215, 232),
        "center": (255, 230, 125),
    },
    {
        "name": "5 / 5  —  Moonlight Pearl Lotuses",
        "kind": "lotus",
        "glow": (110, 215, 255),
        "c_outer": (65, 145, 235),
        "c_mid": (150, 220, 255),
        "c_inner": (235, 252, 255),
        "center": (255, 235, 140),
    },
]


def draw_flower_in_bouquet(surface, glow_layer, b_def, t, mouse_x, glow_surf, cx_offset, stem_h, lean, scale):
    cx = WIDTH // 2 + cx_offset
    base_y = HEIGHT - 95

    stem_grow = ease_out_cubic(min(1.0, t / 0.95))
    bloom_grow = ease_out_cubic(min(1.0, max(0.0, (t - 0.50) / 0.95))) * scale

    dist = abs(mouse_x - cx)
    mouse_push = max(0.0, 1.0 - dist / 260.0) * (1 if cx >= mouse_x else -1) * 22.0
    sway = math.sin(t * 1.1 + cx_offset * 0.02) * 9.0 + mouse_push

    h = stem_h * stem_grow
    p0 = (cx, base_y)
    p1 = (cx + lean * 0.25 + sway * 0.2, base_y - h * 0.33)
    p2 = (cx + lean * 0.70 + sway * 0.6, base_y - h * 0.68)
    p3 = (cx + lean + sway, base_y - h)

    pts_l, pts_r = [], []
    for i in range(17):
        u = i / 16
        pt = cubic_bezier(p0, p1, p2, p3, u)
        w = lerp(6.0, 3.0, u)
        pts_l.append((pt[0] - w, pt[1]))
        pts_r.append((pt[0] + w, pt[1]))
    pygame.draw.polygon(surface, (22, 82, 58), pts_l + list(reversed(pts_r)))

    if stem_grow > 0.28:
        for idx, (u_pos, side, l_len, l_wid) in enumerate([(0.30, -1, 78, 20), (0.55, 1, 70, 18)]):
            lg = ease_out_cubic(min(1.0, max(0.0, (stem_grow - 0.25 - idx * 0.12) / 0.45)))
            if lg > 0.05:
                pt = cubic_bezier(p0, p1, p2, p3, u_pos)
                ang = -math.pi / 2 + side * (0.80 + math.sin(t * 1.2 + idx) * 0.04)
                draw_leaf(surface, pt, ang, l_len * lg, l_wid * lg, (14, 72, 55), (30, 125, 92), (75, 200, 155))

    if bloom_grow <= 0.02:
        return

    g_scale = 0.45 + 0.55 * bloom_grow
    gw = int(glow_surf.get_width() * g_scale)
    gh = int(glow_surf.get_height() * g_scale)
    if gw > 4 and gh > 4:
        glow_layer.blit(pygame.transform.smoothscale(glow_surf, (gw, gh)), (p3[0] - gw // 2, p3[1] - gh // 2))

    kind = b_def["kind"]
    rot = math.sin(t * 0.7 + cx_offset * 0.01) * 0.03

    if kind == "rose":
        for n, rad, wid, off in [(9, 145, 64, 0.0), (7, 115, 54, 0.35), (5, 82, 42, 0.75)]:
            for i in range(n):
                ang = (i / n) * math.pi * 2 + off + rot
                draw_silk_petal(surface, p3, ang, rad * bloom_grow, wid * bloom_grow, b_def["c_outer"], b_def["c_mid"], b_def["c_inner"])
    elif kind == "lily":
        for i in range(6):
            ang = (i / 6) * math.pi * 2 + rot - math.pi / 2
            draw_silk_petal(surface, p3, ang, 160 * bloom_grow, 48 * bloom_grow, b_def["c_outer"], b_def["c_mid"], b_def["c_inner"])
        for i in range(6):
            ang = (i / 6) * math.pi * 2 + 0.3 + rot
            sx = p3[0] + math.cos(ang) * 68 * bloom_grow
            sy = p3[1] + math.sin(ang) * 68 * bloom_grow
            pygame.draw.aaline(surface, (215, 245, 210), p3, (sx, sy))
            pygame.draw.circle(surface, b_def["center"], (int(sx), int(sy)), max(2, int(5 * bloom_grow)))
    elif kind == "dahlia":
        for n, rad, wid, off in [(14, 155, 34, 0.0), (12, 120, 28, 0.25), (8, 84, 24, 0.5)]:
            for i in range(n):
                ang = (i / n) * math.pi * 2 + off + rot
                draw_silk_petal(surface, p3, ang, rad * bloom_grow, wid * bloom_grow, b_def["c_outer"], b_def["c_mid"], b_def["c_inner"])
    elif kind == "tulip":
        for idx, ang in enumerate([-math.pi / 2 - 0.52, -math.pi / 2 + 0.52, -math.pi / 2 - 0.24, -math.pi / 2 + 0.24, -math.pi / 2]):
            draw_silk_petal(surface, p3, ang + rot, (165 - idx * 4) * bloom_grow, 58 * bloom_grow, b_def["c_outer"], b_def["c_mid"], b_def["c_inner"])
    elif kind == "lotus":
        for n, rad, wid, off in [(10, 155, 48, 0.0), (8, 120, 42, 0.39), (6, 84, 34, 0.78)]:
            for i in range(n):
                ang = (i / n) * math.pi * 2 + off + rot - math.pi / 2
                draw_silk_petal(surface, p3, ang, rad * bloom_grow, wid * bloom_grow, b_def["c_outer"], b_def["c_mid"], b_def["c_inner"])

    c_rad = max(3, int(13 * bloom_grow))
    pygame.draw.circle(surface, b_def["center"], (int(p3[0]), int(p3[1])), c_rad)
    pygame.draw.circle(surface, (255, 252, 230), (int(p3[0]), int(p3[1])), max(1, c_rad // 2))


def build_scene(index):
    b_def = BOUQUETS[index]
    cx = WIDTH // 2
    base_y = HEIGHT - 95

    grass = []
    for i in range(26):
        side = -1 if i % 2 == 0 else 1
        gx = cx + side * random.uniform(110, 390)
        gh = random.uniform(120, 290)
        glean = side * random.uniform(20, 80)
        col_b = (14, 42, 42) if i % 3 else (42, 18, 62)
        col_t = (38, 160, 130) if i % 3 else (150, 68, 185)
        grass.append(GrassBlade(gx, base_y + 10, gh, glean, col_b, col_t, random.uniform(0, 6.28)))

    particles = [Particle(is_heart=(i % 4 == 0)) for i in range(42)]
    stars = [(random.randint(20, WIDTH - 20), random.randint(20, HEIGHT - 160), random.uniform(0, 6.28)) for _ in range(55)]
    glow_surf = make_glow_surface(190, b_def["glow"], max_alpha=85)
    ambient_glow = make_glow_surface(360, b_def["glow"], max_alpha=38)
    return grass, particles, stars, glow_surf, ambient_glow, b_def


def draw_button(surface, rect, text, font, hovered):
    bg = (52, 60, 95) if hovered else (24, 28, 46)
    border = (180, 195, 255) if hovered else (85, 98, 145)
    pygame.draw.rect(surface, bg, rect, border_radius=14)
    pygame.draw.rect(surface, border, rect, width=2, border_radius=14)
    txt_surf = font.render(text, True, (245, 248, 255))
    surface.blit(txt_surf, txt_surf.get_rect(center=rect.center))


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("For Someone Special — Glowing Flower Bouquets")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("segoeui", 20, bold=True)
    title_font = pygame.font.SysFont("segoeui", 24, bold=True)
    sub_font = pygame.font.SysFont("georgia", 17, italic=True)

    sky_bg = make_sky_background()
    glow_layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)

    idx = 0
    grass, particles, stars, glow_surf, ambient_glow, b_def = build_scene(idx)
    start_ticks = pygame.time.get_ticks()

    prev_rect = pygame.Rect(WIDTH // 2 - 220, HEIGHT - 66, 150, 44)
    next_rect = pygame.Rect(WIDTH // 2 + 70, HEIGHT - 66, 150, 44)

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0
        t = (pygame.time.get_ticks() - start_ticks) / 1000.0
        mouse_x, mouse_y = pygame.mouse.get_pos()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_r:
                    grass, particles, stars, glow_surf, ambient_glow, b_def = build_scene(idx)
                    start_ticks = pygame.time.get_ticks()
                elif event.key == pygame.K_RIGHT:
                    idx = (idx + 1) % len(BOUQUETS)
                    grass, particles, stars, glow_surf, ambient_glow, b_def = build_scene(idx)
                    start_ticks = pygame.time.get_ticks()
                elif event.key == pygame.K_LEFT:
                    idx = (idx - 1) % len(BOUQUETS)
                    grass, particles, stars, glow_surf, ambient_glow, b_def = build_scene(idx)
                    start_ticks = pygame.time.get_ticks()
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if prev_rect.collidepoint(mouse_x, mouse_y):
                    idx = (idx - 1) % len(BOUQUETS)
                    grass, particles, stars, glow_surf, ambient_glow, b_def = build_scene(idx)
                    start_ticks = pygame.time.get_ticks()
                elif next_rect.collidepoint(mouse_x, mouse_y):
                    idx = (idx + 1) % len(BOUQUETS)
                    grass, particles, stars, glow_surf, ambient_glow, b_def = build_scene(idx)
                    start_ticks = pygame.time.get_ticks()
                else:
                    for i in range(10):
                        particles.append(Particle(mouse_x + random.uniform(-25, 25), mouse_y + random.uniform(-25, 25), is_heart=(i % 2 == 0)))

        screen.blit(sky_bg, (0, 0))
        glow_layer.fill((0, 0, 0, 0))

        # Twinkling stars
        for sx, sy, sph in stars:
            br = int(90 + 130 * (0.5 + 0.5 * math.sin(t * 2.0 + sph)))
            pygame.draw.circle(screen, (br, br, min(255, br + 25)), (sx, sy), 1)

        screen.blit(ambient_glow, (WIDTH // 2 - 360, HEIGHT - 560))

        grass_growth = min(1.0, t / 1.2)
        for g in grass:
            g.draw(screen, t, grass_growth, mouse_x)

        # 5 big flowers in the bouquet growing 1-by-1
        offsets = [(-185, 290, -58, 0.1), (185, 300, 58, 0.75), (-90, 385, -26, 1.4), (90, 380, 26, 2.05), (0, 450, 0, 2.7)]
        for ox, h_val, lean_val, delay in offsets:
            if t > delay:
                draw_flower_in_bouquet(screen, glow_layer, b_def, t - delay, mouse_x, glow_surf, ox, h_val, lean_val, 0.65)

        screen.blit(glow_layer, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)

        for p in particles:
            p.update(dt)
            p.draw(screen, t)

        # Header
        sub_surf = sub_font.render("For Someone Special", True, (220, 190, 225))
        screen.blit(sub_surf, sub_surf.get_rect(center=(WIDTH // 2, 22)))
        title_surf = title_font.render(b_def["name"], True, (245, 248, 255))
        screen.blit(title_surf, title_surf.get_rect(center=(WIDTH // 2, 50)))

        # Bottom UI Bar
        pygame.draw.rect(screen, (10, 12, 24), (0, HEIGHT - 84, WIDTH, 84))
        pygame.draw.line(screen, (45, 52, 82), (0, HEIGHT - 84), (WIDTH, HEIGHT - 84), 2)
        draw_button(screen, prev_rect, "< Previous", font, prev_rect.collidepoint(mouse_x, mouse_y))
        draw_button(screen, next_rect, "Next >", font, next_rect.collidepoint(mouse_x, mouse_y))

        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
