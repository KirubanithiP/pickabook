import os
import time
import base64
import tempfile
from pathlib import Path

import cv2
import numpy as np
import requests
from PIL import Image

from django.conf import settings

HAAR_PATH = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"

REPLICATE_API_URL = "https://api.replicate.com/v1/predictions"
REPLICATE_API_TOKEN = os.environ.get("REPLICATE_API_TOKEN")
REPLICATE_MODEL_VERSION = os.environ.get("REPLICATE_MODEL_VERSION")
REPLICATE_POLL_INTERVAL = float(os.environ.get("REPLICATE_POLL_INTERVAL", "2.0"))

def detect_face_bbox(image_path):
    img = cv2.imread(image_path)
    if img is None:
        raise ValueError("Cannot open image for face detection.")
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    face_cascade = cv2.CascadeClassifier(HAAR_PATH)
    faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5)
    if len(faces) == 0:
        h, w = img.shape[:2]
        return (0, 0, w, h)
    x, y, w, h = faces[0]
    return (x, y, x + w, y + h)

def cartoonify_image(face_img_bgr):
    img_color = face_img_bgr.copy()
    for _ in range(3):
        img_color = cv2.bilateralFilter(img_color, d=9, sigmaColor=75, sigmaSpace=75)
    img_gray = cv2.cvtColor(face_img_bgr, cv2.COLOR_BGR2GRAY)
    img_blur = cv2.medianBlur(img_gray, 7)
    img_edge = cv2.adaptiveThreshold(img_blur, 255,
                                     cv2.ADAPTIVE_THRESH_MEAN_C,
                                     cv2.THRESH_BINARY,
                                     blockSize=9, C=2)
    img_edge = cv2.cvtColor(img_edge, cv2.COLOR_GRAY2BGR)
    cartoon = cv2.bitwise_and(img_color, img_edge)
    data = np.float32(cartoon).reshape((-1, 3))
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 10, 1.0)
    K = 8
    try:
        _, label, center = cv2.kmeans(data, K, None, criteria, 10, cv2.KMEANS_RANDOM_CENTERS)
        center = np.uint8(center)
        result = center[label.flatten()]
        result = result.reshape(cartoon.shape)
    except Exception:
        result = cartoon
    return result

def call_replicate_image2image(init_image_path, prompt, mask_path=None, width=768, height=768):
    if not REPLICATE_API_TOKEN or not REPLICATE_MODEL_VERSION:
        raise RuntimeError("Replicate not configured. Set REPLICATE_API_TOKEN and REPLICATE_MODEL_VERSION.")

    def encode_file_to_datauri(path):
        with open(path, "rb") as f:
            b = f.read()
        b64 = base64.b64encode(b).decode()
        ext = Path(path).suffix.lower()
        mime = "image/png"
        if ext in [".jpg", ".jpeg"]:
            mime = "image/jpeg"
        return f"data:{mime};base64,{b64}"

    init_datauri = encode_file_to_datauri(init_image_path)
    payload_input = {
        "image": init_datauri,
        "prompt": prompt,
        "width": width,
        "height": height,
    }
    if mask_path:
        payload_input["mask"] = encode_file_to_datauri(mask_path)

    payload = {
        "version": REPLICATE_MODEL_VERSION,
        "input": payload_input
    }

    headers = {
        "Authorization": f"Token {REPLICATE_API_TOKEN}",
        "Content-Type": "application/json",
    }

    resp = requests.post(REPLICATE_API_URL, json=payload, headers=headers, timeout=30)
    resp.raise_for_status()
    pred = resp.json()
    pred_id = pred.get("id")
    if not pred_id:
        raise RuntimeError("Replicate prediction failed to start: no id returned.")

    poll_url = f"{REPLICATE_API_URL}/{pred_id}"
    while True:
        r = requests.get(poll_url, headers=headers, timeout=30)
        r.raise_for_status()
        job = r.json()
        status = job.get("status")
        if status in ("starting", "processing"):
            time.sleep(REPLICATE_POLL_INTERVAL)
            continue
        if status == "succeeded":
            outputs = job.get("output") or []
            if len(outputs) == 0:
                raise RuntimeError("Replicate prediction succeeded but no output found.")
            out0 = outputs[0]
            if isinstance(out0, str) and out0.startswith("data:"):
                header, b64data = out0.split(",", 1)
                data = base64.b64decode(b64data)
                tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
                tmp.write(data)
                tmp.close()
                return tmp.name
            elif isinstance(out0, str) and out0.startswith("http"):
                dl = requests.get(out0, stream=True, timeout=60)
                dl.raise_for_status()
                tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
                for chunk in dl.iter_content(chunk_size=8192):
                    if chunk:
                        tmp.write(chunk)
                tmp.close()
                return tmp.name
            else:
                if isinstance(outputs, list) and len(outputs) > 0 and isinstance(outputs[0], str):
                    url = outputs[0]
                    dl = requests.get(url, stream=True, timeout=60)
                    dl.raise_for_status()
                    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
                    for chunk in dl.iter_content(chunk_size=8192):
                        if chunk:
                            tmp.write(chunk)
                    tmp.close()
                    return tmp.name
                raise RuntimeError("Unexpected Replicate output structure.")
        else:
            raise RuntimeError(f"Replicate prediction failed with status: {status}. Response: {job}")

def process_photo_sync(original_path, job_id):
    media_root = Path(settings.MEDIA_ROOT)
    results_dir = media_root / "results"
    results_dir.mkdir(parents=True, exist_ok=True)

    img = cv2.imread(str(original_path))
    if img is None:
        raise ValueError("Uploaded image could not be read.")

    x1, y1, x2, y2 = detect_face_bbox(str(original_path))
    h, w = img.shape[:2]
    dx = int((x2 - x1) * 0.15)
    dy = int((y2 - y1) * 0.20)
    x1 = max(0, x1 - dx)
    y1 = max(0, y1 - dy)
    x2 = min(w, x2 + dx)
    y2 = min(h, y2 + dy)

    face = img[y1:y2, x1:x2]
    model_size = 768
    face_small = cv2.resize(face, (model_size, model_size), interpolation=cv2.INTER_AREA)

    stylised_path = None
    prompt = (
        "High quality 3D stylized portrait of a child, Pixar/animated feature film style, "
        "large expressive eyes, soft subsurface scattering, detailed hair strands, warm rim lighting, "
        "clean shapes, pastel color palette, cinematic, ultra-detailed"
    )
    try:
        if REPLICATE_API_TOKEN and REPLICATE_MODEL_VERSION:
            tmp_face = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
            pil_tmp = Image.fromarray(cv2.cvtColor(face_small, cv2.COLOR_BGR2RGB))
            pil_tmp.save(tmp_face.name, format="PNG")
            tmp_face.close()
            stylised_tmp = call_replicate_image2image(tmp_face.name, prompt=prompt, mask_path=None, width=model_size, height=model_size)
            stylised_path = stylised_tmp
    except Exception as e:
        stylised_path = None
        print("Replicate call failed, falling back to local stylise. Error:", str(e))

    if not stylised_path:
        stylised = cartoonify_image(face_small)
        stylised_rgb = cv2.cvtColor(stylised, cv2.COLOR_BGR2RGB)
        pil_face = Image.fromarray(stylised_rgb).convert("RGBA")
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
        pil_face.save(tmp.name, format="PNG")
        tmp.close()
        stylised_path = tmp.name

    # Attempt to composite into template. If template missing, fallback to saving stylised face alone.
    BASE_DIR = Path(settings.BASE_DIR)
    template_path = BASE_DIR / "templates" / "template.png"

    # If template doesn't exist, save the stylised face resized to a reasonable size and return it.
    if not template_path.exists():
        # Save the stylised face resized to 512x512 (or template-free size)
        save_path = results_dir / f"result_{job_id}.png"
        styl = cv2.imread(str(stylised_path), cv2.IMREAD_UNCHANGED)
        if styl is None:
            raise ValueError("Stylised image could not be read.")
        styl_resized = cv2.resize(styl, (512, 512), interpolation=cv2.INTER_AREA)
        # If RGBA, convert to RGB background white
        if styl_resized.shape[2] == 4:
            b,g,r,a = cv2.split(styl_resized)
            alpha = a.astype(float)/255.0
            background = np.ones_like(b).astype(np.uint8) * 255
            b = (b.astype(float)*alpha + background.astype(float)*(1-alpha)).astype(np.uint8)
            g = (g.astype(float)*alpha + background.astype(float)*(1-alpha)).astype(np.uint8)
            r = (r.astype(float)*alpha + background.astype(float)*(1-alpha)).astype(np.uint8)
            styl_resized = cv2.merge([b,g,r])
        cv2.imwrite(str(save_path), styl_resized)
        # cleanup temp stylised file
        try:
            os.remove(stylised_path)
        except Exception:
            pass
        return str(save_path)

    # Template present: original compositing flow
    template = cv2.imread(str(template_path), cv2.IMREAD_COLOR)
    if template is None:
        raise ValueError("Template image could not be read.")

    stylised_bgr = cv2.imread(str(stylised_path), cv2.IMREAD_UNCHANGED)
    if stylised_bgr is None:
        raise ValueError("Stylised image could not be read.")

    if stylised_bgr.shape[2] == 4:
        b,g,r,a = cv2.split(stylised_bgr)
        alpha = a.astype(float)/255.0
        background = np.ones_like(b).astype(np.uint8) * 255
        b = (b.astype(float)*alpha + background.astype(float)*(1-alpha)).astype(np.uint8)
        g = (g.astype(float)*alpha + background.astype(float)*(1-alpha)).astype(np.uint8)
        r = (r.astype(float)*alpha + background.astype(float)*(1-alpha)).astype(np.uint8)
        stylised_bgr = cv2.merge([b,g,r])

    paste_w = x2 - x1
    paste_h = y2 - y1
    stylised_resized = cv2.resize(stylised_bgr, (paste_w, paste_h), interpolation=cv2.INTER_AREA)

    gray = cv2.cvtColor(stylised_resized, cv2.COLOR_BGR2GRAY)
    _, mask = cv2.threshold(gray, 250, 255, cv2.THRESH_BINARY_INV)
    mask = cv2.GaussianBlur(mask, (7,7), 0)
    center = (x1 + paste_w // 2, y1 + paste_h // 2)

    try:
        output = cv2.seamlessClone(stylised_resized, template, mask, center, cv2.NORMAL_CLONE)
    except Exception as e:
        output = template.copy()
        alpha_mask = (mask.astype(float)/255.0)[:,:,None]
        roi = output[y1:y2, x1:x2].astype(float)
        blended = (stylised_resized.astype(float)*alpha_mask + roi*(1-alpha_mask)).astype(np.uint8)
        output[y1:y2, x1:x2] = blended

    out_path = results_dir / f"result_{job_id}.png"
    cv2.imwrite(str(out_path), output)
    try:
        os.remove(stylised_path)
    except Exception:
        pass
    return str(out_path)