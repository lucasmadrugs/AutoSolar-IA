"""Processo descartável. Só aceita bytes por stdin, nunca caminhos do usuário."""

import ctypes
import hashlib
import io
import json
import os
from pathlib import Path
import re
import resource
import subprocess
import sys

HASHES = {
    "det": "090f04abcd9d9a7498bc4ebf677e4cb9bdce1fe4197ddb7e529f1ef44e1ff94f",
    "rec": "6f327246b50388f3c176ae304bd95767ea6dc0c9ae92153ef8cbe210b3c14884",
    "cls": "e47acedf663230f8863ff1ab0e64dd2d82b838fceb5957146dab185a89d6215c",
}


def models():
    import rapidocr

    folder = Path(rapidocr.__file__).parent / "models"
    paths = {}
    for key, digest in HASHES.items():
        name = "ch_ppocr_mobile_v2.0_cls_mobile" if key == "cls" else f"PP-OCRv6_{key}_small"
        path = folder / (name + ".onnx")
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise RuntimeError("modelo inválido")
        paths[key.title() + ".model_path"] = str(path)
    return paths


def isolate():
    # Antes de importar os motores. Filtro herdado pelo Tesseract.
    if sys.platform.startswith("linux"):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        lib = ctypes.CDLL("libseccomp.so.2")
        lib.seccomp_init.restype = ctypes.c_void_p
        ctx = ctypes.c_void_p(lib.seccomp_init(0x7FFF0000))  # ALLOW
        if not ctx:
            raise RuntimeError
        for name in (b"socket", b"connect", b"io_uring_setup"):
            nr = lib.seccomp_syscall_resolve_name(name)
            if nr < 0 or lib.seccomp_rule_add(ctx, 0x50001, nr, 0):  # EPERM
                raise RuntimeError
        if lib.seccomp_load(ctx):
            raise RuntimeError
        lib.seccomp_release(ctx)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (768 << 20, 768 << 20))


def native(page):
    # PDFium: coordenadas em pontos, origem inferior esquerda.
    text = page.get_textpage()
    n = text.count_chars()
    if n > 30000:
        raise ValueError
    boxes = []
    word = ""
    for i in range(n + 1):
        c = text.get_text_range(i, 1) if i < n else " "
        if not c or c.isspace():
            if word:
                boxes.append([left, top, right, bottom, word, 1.0])
                word = ""
            continue
        x, y, r, b = text.get_charbox(i)
        if not word:
            left, top, right, bottom = x, -b, r, -y
        else:
            left, top, right, bottom = min(left, x), min(top, -b), max(right, r), max(bottom, -y)
        word += c
    return boxes


def prepare(img):
    import cv2
    import numpy as np

    cv2.setNumThreads(1)
    a = cv2.cvtColor(np.asarray(img), cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY)
    # Recorte apenas quando há contorno grande de papel, com margem.
    contours, _ = cv2.findContours(
        cv2.threshold(gray, 155, 255, cv2.THRESH_BINARY)[1], cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )
    if contours:
        paper = max(contours, key=cv2.contourArea)
        if 0.42 * gray.size < cv2.contourArea(paper) < 0.96 * gray.size:
            x, y, w, h = cv2.boundingRect(paper)
            a = a[max(y - 20, 0) : y + h + 20, max(x - 20, 0) : x + w + 20].copy()
            gray = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY)
    lines = cv2.HoughLinesP(
        cv2.Canny(gray, 70, 180), 1, np.pi / 360, 50, minLineLength=max(50, a.shape[1] // 10), maxLineGap=18
    )
    if lines is not None:
        angles = [np.degrees(np.arctan2(d - b, c - x)) for x, b, c, d in lines.reshape(-1, 4) if c > x]
        small = [v for v in angles if abs(v) < 8]
        if len(small) > 3 and abs(angle := float(np.median(small))) > 0.35:
            h, w = a.shape[:2]
            a = cv2.warpAffine(
                a, cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1), (w, h), borderValue=(255, 255, 255)
            )
    return a


def primary(a):
    import onnxruntime as ort

    ort.disable_telemetry_events()
    from rapidocr import RapidOCR

    reader = RapidOCR(
        params={
            **models(),
            "Global.log_level": "error",
            "Global.use_cls": False,
            "EngineConfig.onnxruntime.intra_op_num_threads": 1,
            "EngineConfig.onnxruntime.inter_op_num_threads": 1,
            "EngineConfig.onnxruntime.enable_cpu_mem_arena": False,
            "Det.limit_side_len": 960,
            "Det.limit_type": "max",
            "Rec.rec_batch_num": 1,
        }
    )
    result = reader(a)
    return (
        [
            [
                float(box[:, 0].min()),
                float(box[:, 1].min()),
                float(box[:, 0].max()),
                float(box[:, 1].max()),
                s,
                float(score),
            ]
            for box, s, score in zip(result.boxes, result.txts, result.scores)
        ]
        if result.txts
        else []
    )


def second(a):
    import cv2

    gray = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY)
    scale = min(2.5, 1600 / gray.shape[1], 2400 / max(gray.shape))
    gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    gray = cv2.copyMakeBorder(cv2.createCLAHE(2).apply(gray), 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
    result = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", "por+eng", "--psm", "6", "tsv"],
        input=cv2.imencode(".png", gray)[1].tobytes(),
        stdout=subprocess.PIPE,
        check=True,
    )
    boxes = []
    for row in result.stdout.decode().splitlines()[1:]:
        parts = row.split("\t", 11)
        if len(parts) == 12 and parts[-1].strip():
            x, y, w, h = map(int, parts[6:10])
            boxes.append([x, y, x + w, y + h, parts[-1], float(parts[10]) / 100])
    # Linha numérica de UC isolada abaixo do rótulo. Não substitua dígitos
    # conflitantes — o parser sinaliza duas UCs distintas.
    for i, (x, y, r, b, word, score) in enumerate(boxes):
        if word.rstrip(":").upper() not in {"CONSUMIDORA", "UC"} or i + 1 >= len(boxes):
            continue
        left, top, right, bottom, value, conf = boxes[i + 1]
        if conf >= 0.8 or not re.fullmatch(r"[0-9./-]{5,20}", value) or top <= b or top - b > 4 * (b - y):
            continue
        crop = gray[max(0, top - 8) : bottom + 8, max(0, left - 10) : right + 10]
        line = (
            subprocess.run(
                ["tesseract", "stdin", "stdout", "--psm", "7", "-c", "tessedit_char_whitelist=0123456789.-/"],
                input=cv2.imencode(".png", crop)[1].tobytes(),
                stdout=subprocess.PIPE,
                check=True,
            )
            .stdout.decode()
            .strip()
        )
        if line and line != value:
            boxes.append([0, gray.shape[0] + 1, 100, gray.shape[0] + 20, "UC: " + line, 0.5])
        break
    return boxes


def run(mode, index, data):
    if mode in ("art", "art_insert"):
        # -I exclui o diretório do projeto. Adicionar apenas a raiz conhecida do backend.
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from app.services import art_pdf_worker
        if mode == "art_insert":
            sys.stdout.buffer.write(art_pdf_worker.insert(data, index))
            raise SystemExit(0)
        return art_pdf_worker.inspect(data, native)
    from PIL import Image, ImageOps

    count = 1
    if data.startswith(b"%PDF-"):
        import pypdfium2 as pdf

        doc = pdf.PdfDocument(data)
        count = len(doc)
        if not 1 <= count <= 15:
            return {"error": "pdf_pages"}
        page = doc[index]
        w, h = page.get_size()
        if min(w, h) < 1 or max(w, h) > 5000 or w * h * 4 > 25000000:
            return {"error": "image_too_large"}
        if mode == "native":
            return dict(count=count, boxes=native(page))
        img = page.render(scale=min(3, 2100 / max(w, h))).to_pil()
    else:
        img = Image.open(io.BytesIO(data), formats=["JPEG", "PNG"])
        if img.width * img.height > 25000000 or max(img.size) > 16000:
            return {"error": "image_too_large"}
        img.draft("RGB", (1300, 1300))
        img.thumbnail((2100, 2100))
        img = ImageOps.exif_transpose(img)
    img.info.clear()
    a = prepare(img.convert("RGB"))
    boxes = primary(a) if mode == "pp" else second(a)
    return dict(count=count, boxes=boxes[:4000])


if __name__ == "__main__":
    if sys.argv[1] == "verify":
        models()
        sys.exit()
    try:
        isolate()
        result = run(sys.argv[1], int(sys.argv[2]), sys.stdin.buffer.read())
    except (ValueError, SyntaxError):
        result = {"error": "invalid_file"}
    except MemoryError:
        result = {"error": "memory_limit"}
    except Exception:
        result = {"error": "ocr_unavailable"}
    # ru_maxrss pode herdar o pico do processo pai antes do exec.
    result["peak"] = max(resource.getrusage(i).ru_maxrss for i in (0, -1))
    if sys.platform.startswith("linux"):
        status = Path("/proc/self/status").read_text()
        if peak := re.search(r"VmHWM:\s+(\d+)", status):
            result["peak"] = max(int(peak[1]), resource.getrusage(-1).ru_maxrss)
    print(json.dumps(result))
