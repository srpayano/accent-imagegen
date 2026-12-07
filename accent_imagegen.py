#!/usr/bin/env python3
"""
accent-tech imagegen — generador de plantillas de marca para posts de Instagram.

Microservicio HTTP (puerto 8787) + CLI. Renderiza las plantillas accent-tech
(paleta v2: azul tecnologico + gris) con Pillow, sin dependencias externas
de diseno (Canva no es necesario para el pipeline automatico).

Uso como servicio:
    python accent_imagegen.py --serve --port 8787

Endpoints:
    GET  /health          -> {"ok": true}
    POST /render          -> PNG (image/png)
         JSON: {"template": "feed"|"reel_cover",
                "category": "ciber"|"ia"|"tech",   (feed)
                "title": "...", "date": "...", "source": "..."}
    POST /render.json     -> {"ok": true, "png_base64": "..."} (comodo para n8n)

Uso como CLI:
    python accent_imagegen.py render --template feed --category ciber \
        --title "..." --date "06 DIC 2026" --source "The Hacker News" --out post.png
"""
import argparse
import base64
import io
import json
import os
import random
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ----------------------------------------------------------------------------
# Paleta de marca accent-tech (v2 — azul tecnologico con gris)
NAVY   = (7, 26, 48)      # #071A30 fondo profundo
NAVY2  = (13, 46, 88)     # #0D2E58 fondo degradado
BRAND  = (37, 99, 235)    # #2563EB azul marca / categoria ciber
CYAN   = (34, 211, 238)   # #22D3EE categoria tech + acentos
VIOLET = (139, 92, 246)   # #8B5CF6  categoria IA
STEEL  = (148, 163, 184)  # #94A3B8 gris acero (secundarios)
WHITE  = (255, 255, 255)

CATS = {
    "ciber": ("CIBERSEGURIDAD", BRAND),
    "ia":    ("INTELIGENCIA ARTIFICIAL", VIOLET),
    "tech":  ("TECNOLOGIA", CYAN),
}

FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
SG = os.path.join(FONT_DIR, "SpaceGrotesk.ttf")   # variable font (wght)
IN = os.path.join(FONT_DIR, "Inter.ttf")          # variable font (wght)


def _font(path, size, wght=400):
    f = ImageFont.truetype(path, size)
    try:
        f.set_variation_by_axes([wght])
    except Exception:
        pass
    return f


def _lerp(c1, c2, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


def _wrap(d, text, f, max_w, max_lines):
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if d.textlength(trial, font=f) <= max_w:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        last = lines[-1]
        while d.textlength(last + "...", font=f) > max_w and len(last) > 4:
            last = last[:-1]
        lines[-1] = last.rstrip(" ,.:;-") + "..."
    return lines


def _tech_bg(W, H, color, seed=42):
    """Fondo azul degradado + rejilla + trazas de circuito + glow."""
    img = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        c = _lerp(NAVY, NAVY2, t)
        if t > 0.75:
            c = _lerp(c, color, (t - 0.75) / 0.25 * 0.35)
        d.line([(0, y), (W, y)], fill=c)
    grid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid)
    for x in range(0, W, 90):
        gd.line([(x, 0), (x, H)], fill=(120, 160, 255, 14), width=1)
    for y in range(0, H, 90):
        gd.line([(0, y), (W, y)], fill=(120, 160, 255, 14), width=1)
    img = Image.alpha_composite(img.convert("RGBA"), grid).convert("RGB")
    cir = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cd = ImageDraw.Draw(cir)
    rnd = random.Random(seed)
    for _ in range(9):
        x, y = rnd.randint(0, W), rnd.randint(0, H)
        pts = [(x, y)]
        for _ in range(3):
            if rnd.random() < 0.5:
                x = max(0, min(W, x + rnd.choice([-160, 160])))
            else:
                y = max(0, min(H, y + rnd.choice([-160, 160])))
            pts.append((x, y))
        cd.line(pts, fill=(148, 163, 184, 38), width=2)
        for (px, py) in pts:
            cd.ellipse([px - 5, py - 5, px + 5, py + 5], fill=(148, 163, 184, 55))
    img = Image.alpha_composite(img.convert("RGBA"), cir).convert("RGB")
    glow = Image.new("L", (900, 900), 0)
    gdw = ImageDraw.Draw(glow)
    gdw.ellipse([0, 0, 900, 900], fill=90)
    glow = glow.filter(ImageFilter.GaussianBlur(220))
    img.paste(Image.new("RGB", (900, 900), color), (W - 500, -350), glow)
    return img


def _wordmark(d, x, y, size=54):
    f = _font(SG, size, 700)
    w1 = d.textlength("accent", font=f)
    d.text((x, y), "accent", font=f, fill=WHITE)
    d.text((x + w1, y), ".tech", font=f, fill=CYAN)


def render_feed(title, category, date, source, seed=None):
    """Post de feed 1080x1350 (4:5) en JPEG (Meta rechaza PNG)."""
    if category not in CATS:
        raise ValueError(f"categoria invalida: {category} (usa {list(CATS)})")
    label, color = CATS[category]
    W, H = 1080, 1350
    img = _tech_bg(W, H, color, seed if seed is not None else abs(hash(title)) % 9999)
    d = ImageDraw.Draw(img)

    band_h = 14
    for i in range(band_h):
        d.line([(0, i), (W, i)], fill=_lerp(BRAND, color, i / band_h))

    _wordmark(d, 70, 64)
    fd = _font(IN, 30, 500)
    dw = d.textlength(date, font=fd)
    d.text((W - 70 - dw, 78), date, font=fd, fill=STEEL)

    fc = _font(SG, 34, 700)
    cw = d.textlength(label, font=fc)
    chip_x, chip_y, pad = 70, 260, 28
    d.rounded_rectangle([chip_x - 4, chip_y - 4, chip_x + cw + pad * 2 + 4, chip_y + 80],
                        radius=42, fill=_lerp(color, NAVY, 0.55))
    d.rounded_rectangle([chip_x, chip_y, chip_x + cw + pad * 2, chip_y + 76],
                        radius=38, fill=color)
    d.text((chip_x + pad, chip_y + 16), label, font=fc, fill=WHITE)

    ft = _font(SG, 88, 700)
    ty = chip_y + 170
    for ln in _wrap(d, title, ft, W - 140, 4):
        d.text((70, ty), ln, font=ft, fill=WHITE)
        ty += 108
    d.rounded_rectangle([70, ty + 30, 190, ty + 42], radius=6, fill=color)

    fy = H - 150
    fs = _font(IN, 30, 500)
    d.text((70, fy), source, font=fs, fill=STEEL)
    fh = _font(SG, 32, 700)
    hw = d.textlength("@accent_tech", font=fh)
    d.text((W - 70 - hw, fy), "@accent_tech", font=fh, fill=CYAN)
    return img


def render_reel_cover(title, date, seed=None):
    """Caratula de reel 1080x1920 (9:16)."""
    W, H = 1080, 1920
    img = _tech_bg(W, H, BRAND, seed if seed is not None else abs(hash(title)) % 9999)
    d = ImageDraw.Draw(img)

    _wordmark(d, 80, 300)
    fd = _font(IN, 34, 500)
    dw = d.textlength(date, font=fd)
    d.text((W - 80 - dw, 310), date, font=fd, fill=STEEL)

    fc = _font(SG, 36, 700)
    label = "NOTICIA DEL DIA"
    cw = d.textlength(label, font=fc)
    d.rounded_rectangle([80, 700, 80 + cw + 56, 700 + 84], radius=42, fill=CYAN)
    d.text((108, 718), label, font=fc, fill=NAVY)

    ft = _font(SG, 104, 700)
    ty = 850
    for ln in _wrap(d, title, ft, W - 160, 5):
        d.text((80, ty), ln, font=ft, fill=WHITE)
        ty += 122

    fh = _font(SG, 40, 700)
    d.text((80, H - 480), "@accent_tech", font=fh, fill=CYAN)
    fs = _font(IN, 30, 500)
    d.text((80, H - 420), "Noticias tech en 60 segundos", font=fs, fill=STEEL)
    return img


def render(payload):
    """payload: dict con template + campos. Devuelve PIL.Image."""
    template = payload.get("template", "feed")
    title = str(payload.get("title", "")).strip()
    if not title:
        raise ValueError("falta 'title'")
    date = str(payload.get("date", "")).strip() or ""
    seed = payload.get("seed")
    if template == "feed":
        return render_feed(title, payload.get("category", "tech"), date,
                           str(payload.get("source", "")), seed)
    elif template == "reel_cover":
        return render_reel_cover(title, date, seed)
    raise ValueError(f"template invalido: {template} (usa feed|reel_cover)")


# ----------------------------------------------------------------------------
# HTTP service
class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        sys.stderr.write("[%s] %s\n" % (self.log_date_time_string(), fmt % args))

    def _send_json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/health"):
            self._send_json(200, {"ok": True, "service": "accent-imagegen",
                                  "templates": ["feed", "reel_cover"],
                                  "categories": list(CATS)})
        else:
            self._send_json(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        if self.path not in ("/render", "/render.json"):
            return self._send_json(404, {"ok": False, "error": "not found"})
        try:
            length = int(self.headers.get("Content-Length", 0))
            payload = json.loads(self.rfile.read(length) or b"{}")
            img = render(payload)
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=92)
            jpg = buf.getvalue()
            if self.path == "/render":
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(jpg)))
                self.end_headers()
                self.wfile.write(jpg)
            else:
                self._send_json(200, {"ok": True,
                                      "jpeg_base64": base64.b64encode(jpg).decode(),
                                      "png_base64": base64.b64encode(jpg).decode()})
        except ValueError as e:
            self._send_json(400, {"ok": False, "error": str(e)})
        except Exception as e:
            self._send_json(500, {"ok": False, "error": f"{type(e).__name__}: {e}"})


def serve(port):
    srv = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print(f"accent-imagegen escuchando en :{port}", flush=True)
    srv.serve_forever()


# ----------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="accent-tech imagegen")
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("serve")
    s.add_argument("--port", type=int, default=8787)
    r = sub.add_parser("render")
    r.add_argument("--template", default="feed", choices=["feed", "reel_cover"])
    r.add_argument("--category", default="tech", choices=list(CATS))
    r.add_argument("--title", required=True)
    r.add_argument("--date", default="")
    r.add_argument("--source", default="")
    r.add_argument("--out", required=True)
    args = ap.parse_args()
    if args.cmd == "serve":
        serve(args.port)
    elif args.cmd == "render":
        img = render({"template": args.template, "category": args.category,
                      "title": args.title, "date": args.date, "source": args.source})
        img.save(args.out)
        print(f"OK {args.out} {img.size}")
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
