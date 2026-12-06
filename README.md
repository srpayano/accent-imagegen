# accent-imagegen

Generador de plantillas de marca **accent-tech** para posts de Instagram.
Paleta v2: azul tecnológico + gris. Sin Canva en el pipeline automático —
Canva queda solo para reels manuales / piezas editoriales.

## Templates
| Template | Tamaño | Uso |
|---|---|---|
| `feed` | 1080x1350 (4:5) | post de feed por categoría (ciber/ia/tech) |
| `reel_cover` | 1080x1920 (9:16) | carátula de reel |

## API (puerto 8787)

GET /health
POST /render → PNG (image/png)
POST /render.json → {"ok": true, "png_base64": "..."}

Payload:
```json
{
  "template": "feed",
  "category": "ciber",
  "title": "Nueva campaña de phishing...",
  "date": "06 DIC 2026",
  "source": "The Hacker News"
}
```

## CLI
```bash
python accent_imagegen.py render --template feed --category ciber \
  --title "..." --date "06 DIC 2026" --source "The Hacker News" --out post.png
python accent_imagegen.py serve --port 8787
```

## Docker
```bash
docker build -t accent-imagegen .
docker run -d --restart unless-stopped -p 8787:8787 --name accent-imagegen accent-imagegen
```

Uso desde n8n: nodo HTTP Request → POST http://172.16.0.156:8787/render.json
→ el `png_base64` se convierte a binario y se adjunta al post de Postiz.

Fuentes: Space Grotesk + Inter (Google Fonts, OFL) incluidas en `fonts/`.
