from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

out_dir = Path("templates")
out_dir.mkdir(parents=True, exist_ok=True)
out_path = out_dir / "template.png"
W, H = 1200, 1600
face_box = (380, 220, 820, 760)

img = Image.new("RGBA", (W, H), (255, 250, 240, 255))
draw = ImageDraw.Draw(img)
draw.rectangle([10, 10, W-10, H-10], outline=(200, 160, 120), width=8)
draw.rectangle(face_box, outline=(255, 0, 0), width=6)
try:
    fnt = ImageFont.load_default()
    draw.text((40, H-60), "Placeholder template — replace with backend/templates/template.png", fill=(80,80,80), font=fnt)
except Exception:
    draw.text((40, H-60), "Placeholder template — replace with backend/templates/template.png", fill=(80,80,80))

img.save(out_path)
print("Created placeholder template at:", out_path)