import base64
import io
from PIL import Image


def encode_screenshot(image_bytes: bytes, max_size: int = 800) -> str:
    """Resize and base64-encode a screenshot for Claude API."""
    img = Image.open(io.BytesIO(image_bytes))
    if img.mode in ("RGBA", "P"):
        img = img.convert("RGB")
    w, h = img.size
    if max(w, h) > max_size:
        ratio = max_size / max(w, h)
        img = img.resize((int(w * ratio), int(h * ratio)), Image.LANCZOS)

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=75)
    return base64.b64encode(buf.getvalue()).decode()


def save_screenshot(image_bytes: bytes, path: str) -> None:
    with open(path, "wb") as f:
        f.write(image_bytes)
