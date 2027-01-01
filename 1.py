"""Happy New Year 2027: a fireworks show in pygame.

Install:  pip install pygame
Run:      python new_year_show.py                 (landscape 1280x720)
          python new_year_show.py --vertical      (1080x1920, for Shorts/Reels)
          python new_year_show.py --name "Your Name" --year 2027

Controls: SPACE = big bomb   |   click = launch a rocket there
          F = fullscreen     |   ESC or Q = quit
Tip: start your screen recorder, press F, and let the show run.
"""
import argparse
import math
import os
import random
import sys

try:
    import pygame
except ImportError:
    sys.exit("pygame is not installed. Run:  pip install pygame")

FPS = 60
GOLD_TOP, GOLD_BOTTOM = (255, 236, 160), (232, 160, 52)
PALETTE = [(255, 89, 94), (255, 202, 58), (138, 201, 38), (25, 130, 196),
           (160, 110, 230), (255, 159, 28), (76, 201, 240), (247, 37, 133),
           (255, 255, 255)]
KINDS = ["peony", "ring", "willow", "heart", "bomb"]
WEIGHTS = [38, 22, 16, 10, 14]


class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max", "color", "grav",
                 "drag", "size", "flicker", "child")

    def __init__(self, x, y, vx, vy, life, color, grav=0.05, drag=0.98,
                 size=2.5, flicker=False, child=False):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.life = self.max = life
        self.color, self.grav, self.drag = color, grav, drag
        self.size, self.flicker, self.child = size, flicker, child


class Rocket:
    def __init__(self, x, y0, ty, color, kind, sc):
        self.x, self.y, self.ty = x, y0, ty
        self.color, self.kind = color, kind
        self.g = 0.11 * sc
        self.vy = -math.sqrt(2 * self.g * max(40.0, y0 - ty))
        self.vx = random.uniform(-0.5, 0.5) * sc


def make_sky(w, h):
    surf = pygame.Surface((w, h))
    top, mid, low = (3, 5, 18), (14, 10, 44), (40, 16, 58)
    for y in range(h):
        t = y / (h - 1)
        a, b, k = (top, mid, t / 0.65) if t < 0.65 else (mid, low, (t - 0.65) / 0.35)
        surf.fill(tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3)), (0, y, w, 1))
    return surf


def make_skyline(w, h, sc):
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    rnd = random.Random(7)
    x = -10
    while x < w:
        bw = rnd.randint(int(45 * sc), int(115 * sc))
        bh = rnd.randint(int(h * 0.05), int(h * 0.2))
        top = h - bh
        pygame.draw.rect(surf, (5, 6, 16, 255), (x, top, bw, bh))
        for wy in range(top + 10, h - 8, int(16 * sc) + 4):
            for wx in range(x + 8, x + bw - 8, int(14 * sc) + 4):
                if rnd.random() < 0.22:
                    pygame.draw.rect(surf, (255, 214, 128, 170),
                                     (wx, wy, int(4 * sc) + 1, int(6 * sc) + 1))
        x += bw + rnd.randint(0, 10)
    strip = int(h * 0.02)
    pygame.draw.rect(surf, (4, 5, 12, 255), (0, h - strip, w, strip))
    return surf


def make_text(font, text, top, bottom, spacing=0):
    """Text with a vertical colour gradient. spacing > 0 adds letter spacing."""
    white = (255, 255, 255)
    if spacing:
        glyphs = [font.render(c, True, white) for c in text]
        width = sum(g.get_width() for g in glyphs) + spacing * (len(text) - 1)
        surf = pygame.Surface((width, font.get_height()), pygame.SRCALPHA)
        x = 0
        for g in glyphs:
            surf.blit(g, (x, 0))
            x += g.get_width() + spacing
    else:
        surf = font.render(text, True, white).convert_alpha()
    w, h = surf.get_size()
    grad = pygame.Surface((w, h), pygame.SRCALPHA)
    for y in range(h):
        t = y / max(1, h - 1)
        col = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)) + (255,)
        grad.fill(col, (0, y, w, 1))
    surf.blit(grad, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return surf.subsurface(surf.get_bounding_rect()).copy()


def ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


class Show:
    def __init__(self, w, h, name, year, vertical):
        self.w, self.h = w, h
        self.sc = (w / 1280.0) * (1.25 if vertical else 1.0)
        self.t = 0
        self.rockets, self.parts, self.fresh = [], [], []
        self.fountains, self.crackers, self.shooters = [], [], []
        self.flash = 0.0
        self.shake = 0.0
        self.next_crackers = 60 * 7
        self.next_fountain = 60 * 11

        self.sky = make_sky(w, h)
        self.skyline = make_skyline(w, h, self.sc)
        self.trail = pygame.Surface((w, h)).convert()
        self.canvas = pygame.Surface((w, h)).convert()
        self.stars = [[random.uniform(0, w), random.uniform(0, h * 0.85),
                       random.choice([1, 1, 1, 2, 2, 3]) * max(0.7, self.sc * 0.8),
                       random.uniform(0, 6.28), random.uniform(0.02, 0.08),
                       random.uniform(0.04, 0.35)] for _ in range(170)]

        names = "poppins,montserrat,segoeui,helveticaneue,arial"

        def font(size, bold=True):
            return pygame.font.SysFont(names, max(10, int(size)), bold=bold)

        self.title = make_text(font(w * 0.062 * (1.15 if vertical else 1)),
                               "HAPPY NEW YEAR", (255, 255, 255), (200, 210, 255),
                               spacing=int(w * 0.012))
        self.year = make_text(font(w * 0.2 * (0.95 if vertical else 1)),
                              str(year), GOLD_TOP, GOLD_BOTTOM)
        self.sub = make_text(font(w * 0.02 * (1.25 if vertical else 1), False),
                             "Wishing you joy, health and success", (190, 198, 235),
                             (190, 198, 235))
        self.sig = make_text(font(w * 0.03 * (1.2 if vertical else 1)),
                             "From " + name, GOLD_TOP, GOLD_BOTTOM)

        # Lay the greeting out as one centred stack, gaps measured from real heights.
        gap = int(h * 0.03)
        blocks = [self.title, self.year, None, self.sub, self.sig]
        heights = [b.get_height() if b else 2 for b in blocks]
        gaps = [gap, gap, int(gap * 0.8), gap]
        y = int(h * 0.50 - (sum(heights) + sum(gaps)) / 2)  # dead centre of the screen
        self.layout, self.line_y = [], 0
        for i, b in enumerate(blocks):
            if b is None:
                self.line_y = y + 1
            else:
                self.layout.append((b, y + heights[i] // 2, (70, 95, 125, 150)[len(self.layout)]))
            y += heights[i] + (gaps[i] if i < len(gaps) else 0)
        self.bloom_div = 8 if vertical else 4

    # ---------- spawning ----------
    def emit(self, p):
        self.fresh.append(p)

    def launch(self, x=None, ty=None, kind=None):
        x = x if x is not None else random.randint(int(self.w * 0.1), int(self.w * 0.9))
        ty = ty if ty is not None else random.randint(int(self.h * 0.12), int(self.h * 0.5))
        kind = kind or random.choices(KINDS, WEIGHTS)[0]
        self.rockets.append(Rocket(x, self.h * 0.98, ty, random.choice(PALETTE), kind, self.sc))

    def burst(self, x, y, color, kind):
        sc, e = self.sc, self.emit
        c2 = random.choice(PALETTE)
        if kind == "peony":
            for _ in range(110):
                a, s = random.uniform(0, math.tau), random.uniform(1.2, 6.4) * sc
                col = color if random.random() < 0.7 else c2
                e(Particle(x, y, math.cos(a) * s, math.sin(a) * s, random.randint(55, 85),
                           col, 0.05 * sc, 0.975, 2.6 * sc, random.random() < 0.2))
        elif kind == "ring":
            tilt, rot = random.uniform(0.35, 1.0), random.uniform(0, math.tau)
            for i in range(80):
                a = math.tau * i / 80
                vx, vy = math.cos(a) * 5.2 * sc, math.sin(a) * 5.2 * sc * tilt
                rx = vx * math.cos(rot) - vy * math.sin(rot)
                ry = vx * math.sin(rot) + vy * math.cos(rot)
                e(Particle(x, y, rx, ry, random.randint(55, 75), color, 0.03 * sc, 0.97, 2.8 * sc))
        elif kind == "willow":
            for _ in range(85):
                a, s = random.uniform(0, math.tau), random.uniform(1.0, 4.6) * sc
                e(Particle(x, y, math.cos(a) * s, math.sin(a) * s, random.randint(110, 165),
                           (255, 196, 90), 0.045 * sc, 0.985, 2.2 * sc, True))
        elif kind == "heart":
            for i in range(96):
                t = math.tau * i / 96
                hx = 16 * math.sin(t) ** 3
                hy = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
                k = 0.33 * sc
                e(Particle(x, y, hx * k, hy * k, random.randint(60, 80), (255, 90, 150),
                           0.02 * sc, 0.975, 2.8 * sc))
        else:  # bomb
            self.flash, self.shake = 1.0, 9.0 * sc
            for i in range(180):
                a, s = random.uniform(0, math.tau), random.uniform(1.5, 8.5) * sc
                e(Particle(x, y, math.cos(a) * s, math.sin(a) * s, random.randint(60, 95),
                           color if i % 3 else c2, 0.05 * sc, 0.972, 3.0 * sc,
                           random.random() < 0.25, child=(i % 12 == 0)))
            for i in range(70):
                a = math.tau * i / 70
                e(Particle(x, y, math.cos(a) * 7 * sc, math.sin(a) * 7 * sc,
                           random.randint(30, 45), (255, 255, 255), 0.02 * sc, 0.96, 2.4 * sc, True))

    def mini(self, x, y, color):
        for _ in range(18):
            a, s = random.uniform(0, math.tau), random.uniform(1.0, 3.2) * self.sc
            self.emit(Particle(x, y, math.cos(a) * s, math.sin(a) * s, random.randint(22, 34),
                               (255, 240, 200) if random.random() < 0.5 else color,
                               0.04 * self.sc, 0.96, 2.0 * self.sc, True))

    def cracker_run(self, n):
        t = self.t
        for i in range(n):
            t += random.randint(2, 8)
            self.crackers.append((t, random.randint(int(self.w * 0.05), int(self.w * 0.95))))

    # ---------- programme ----------
    def schedule(self):
        cycle = (self.t / FPS) % 42
        if cycle > 37:        # finale
            rate = 0.30
        else:
            rate = 0.028 + 0.02 * min(1.0, cycle / 20.0)
        if self.t > 30 and random.random() < rate:
            self.launch()
        if self.t == 20:
            self.launch(self.w // 2, int(self.h * 0.3), "peony")
        if self.t >= self.next_crackers:
            self.cracker_run(random.randint(10, 18))
            self.next_crackers = self.t + FPS * random.randint(8, 13)
        if self.t >= self.next_fountain:
            for fx in (0.2, 0.5, 0.8):
                self.fountains.append([int(self.w * fx), 150, random.choice(PALETTE)])
            self.next_fountain = self.t + FPS * random.randint(14, 20)
        if random.random() < 0.006:
            self.shooters.append([random.uniform(self.w * 0.4, self.w), random.uniform(0, self.h * 0.3),
                                  -random.uniform(9, 14) * self.sc, random.uniform(3, 6) * self.sc, 40])

    # ---------- update ----------
    def update(self):
        self.t += 1
        self.schedule()
        crowded = len(self.parts) > 6000

        for r in self.rockets[:]:
            r.vy += r.g
            r.y += r.vy
            r.x += r.vx
            if not crowded:
                for _ in range(2):
                    self.emit(Particle(r.x, r.y, random.uniform(-0.3, 0.3), random.uniform(0.2, 1.0),
                                       random.randint(10, 20), (255, 200, 120), 0.0, 0.95, 1.8 * self.sc))
            if r.vy >= -0.4:
                self.rockets.remove(r)
                self.burst(r.x, r.y, r.color, r.kind)

        for c in self.crackers[:]:
            if self.t >= c[0]:
                self.crackers.remove(c)
                cy = self.h * random.uniform(0.76, 0.86)
                for _ in range(22):
                    a, s = random.uniform(0, math.tau), random.uniform(1.5, 4.0) * self.sc
                    self.emit(Particle(c[1], cy, math.cos(a) * s, math.sin(a) * s - 1,
                                       random.randint(14, 24), (255, 236, 160), 0.1 * self.sc,
                                       0.94, 1.8 * self.sc, True))

        for f in self.fountains[:]:
            f[1] -= 1
            if f[1] <= 0:
                self.fountains.remove(f)
                continue
            for _ in range(5):
                a = math.radians(-90 + random.uniform(-22, 22))
                s = random.uniform(5, 9) * self.sc
                col = f[2] if random.random() < 0.5 else (255, 230, 170)
                self.emit(Particle(f[0], self.h * 0.93, math.cos(a) * s, math.sin(a) * s,
                                   random.randint(40, 60), col, 0.09 * self.sc, 0.99, 2.0 * self.sc, True))

        alive = []
        for p in self.parts:
            p.vx *= p.drag
            p.vy = p.vy * p.drag + p.grav
            p.x += p.vx
            p.y += p.vy
            p.life -= 1
            if p.life > 0 and -60 < p.x < self.w + 60 and p.y < self.h + 60:
                alive.append(p)
            elif p.life <= 0 and p.child:
                self.mini(p.x, p.y, p.color)
        self.parts = alive + self.fresh
        self.fresh = []

        for s in self.shooters[:]:
            s[0] += s[2]
            s[1] += s[3]
            s[4] -= 1
            if s[4] <= 0:
                self.shooters.remove(s)

        self.flash = max(0.0, self.flash - 0.06)
        self.shake = max(0.0, self.shake - 0.7)

    # ---------- draw ----------
    def draw(self, target):
        w, h, t = self.w, self.h, self.t
        cv = self.canvas
        cv.blit(self.sky, (0, 0))

        for s in self.stars:
            s[0] -= s[5]
            if s[0] < -4:
                s[0] += w + 8
            b = int(110 + 145 * (0.5 + 0.5 * math.sin(t * s[4] + s[3])))
            col = (b, b, min(255, b + 25))
            if s[2] <= 1.2:
                cv.set_at((int(s[0]) % w, int(s[1]) % h), col)
            else:
                pygame.draw.circle(cv, col, (int(s[0]), int(s[1])), int(s[2] / 1.4))

        for s in self.shooters:
            a = max(0, s[4]) / 40.0
            col = (int(255 * a), int(255 * a), int(255 * a))
            pygame.draw.line(cv, col, (s[0], s[1]), (s[0] - s[2] * 7, s[1] - s[3] * 7), 2)

        # Light trails: fade a little each frame, then draw this frame's sparks.
        tr = self.trail
        tr.fill((16, 16, 16), special_flags=pygame.BLEND_RGB_SUB)
        for p in self.parts:
            if p.flicker and random.random() < 0.25:
                continue
            f = p.life / p.max
            k = 0.25 + 0.75 * f
            col = (int(p.color[0] * k), int(p.color[1] * k), int(p.color[2] * k))
            pygame.draw.circle(tr, col, (int(p.x), int(p.y)), max(1, int(p.size * (0.55 + 0.45 * f))))
        for r in self.rockets:
            pygame.draw.circle(tr, (255, 255, 255), (int(r.x), int(r.y)), max(2, int(3 * self.sc)))

        cv.blit(tr, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        small = pygame.transform.smoothscale(tr, (max(1, w // self.bloom_div), max(1, h // self.bloom_div)))
        bloom = pygame.transform.smoothscale(small, (w, h))
        cv.blit(bloom, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        cv.blit(bloom, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        if self.flash > 0:
            v = int(55 * self.flash)
            cv.fill((v, v, int(v * 1.15)), special_flags=pygame.BLEND_RGB_ADD)

        cv.blit(self.skyline, (0, 0))
        self.draw_text(cv)

        ox = oy = 0
        if self.shake > 0.5:
            ox = random.randint(-int(self.shake), int(self.shake))
            oy = random.randint(-int(self.shake), int(self.shake))
        target.fill((0, 0, 0))
        target.blit(cv, (ox, oy))

    def draw_text(self, cv):
        w, h = self.w, self.h
        for surf, cy, start in self.layout:
            e = ease((self.t - start) / 70.0)
            if e <= 0:
                continue
            surf.set_alpha(int(255 * e))
            cv.blit(surf, surf.get_rect(center=(w // 2, int(cy + (1 - e) * 28))))
        e = ease((self.t - 110) / 60.0)
        if e > 0:
            half = int(w * 0.09 * e)
            pygame.draw.line(cv, (232, 160, 52), (w // 2 - half, self.line_y),
                             (w // 2 + half, self.line_y), 2)


def main():
    ap = argparse.ArgumentParser(description="Happy New Year fireworks show")
    ap.add_argument("--vertical", action="store_true", help="1080x1920 for Shorts/Reels")
    ap.add_argument("--name", default="Dhruvi Patel")
    ap.add_argument("--year", default="2027")
    args = ap.parse_args()

    os.environ.setdefault("SDL_VIDEO_CENTERED", "1")  # open the window mid-desktop
    pygame.init()
    w, h = (1080, 1920) if args.vertical else (1280, 720)
    screen = pygame.display.set_mode((w, h), pygame.SCALED | pygame.RESIZABLE)
    pygame.display.set_caption("Happy New Year " + args.year)
    show = Show(w, h, args.name, args.year, args.vertical)
    clock = pygame.time.Clock()
    print("SPACE = bomb | click = rocket | F = fullscreen | ESC/Q = quit")

    running = True
    while running:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.KEYDOWN:
                if ev.key in (pygame.K_ESCAPE, pygame.K_q):
                    running = False
                elif ev.key == pygame.K_f:
                    pygame.display.toggle_fullscreen()
                elif ev.key == pygame.K_SPACE:
                    show.launch(kind="bomb")
            elif ev.type == pygame.MOUSEBUTTONDOWN:
                show.launch(ev.pos[0], ev.pos[1])
        show.update()
        show.draw(screen)
        pygame.display.flip()
        clock.tick(FPS)
    pygame.quit()


if __name__ == "__main__":
    main()