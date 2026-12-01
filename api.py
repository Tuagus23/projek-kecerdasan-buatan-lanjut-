import asyncio
import json
import logging
import math
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager, suppress
from pathlib import Path

import torch
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, Field

from research.pipeline import ARTIFACTS, ROOT, ResearchPipeline
from research.verification import SYNTHETIC_RECORDS, VerificationService
from vehicle_model import load_rgb


@asynccontextmanager
async def lifespan(_):
    async def expire_results():
        while True:
            await asyncio.sleep(60)
            prune_jobs()
    task = asyncio.create_task(expire_results())
    yield
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task


app = FastAPI(title="Lajur Research API", version="2.0.0", lifespan=lifespan)
engine = ResearchPipeline()
executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="lajur")
jobs = {}
lock = threading.RLock()
JOB_TTL = 30 * 60
MAX_BYTES = 100 * 1024 * 1024
logger = logging.getLogger("lajur")


class VerificationRequest(BaseModel):
    nrkb: str = Field(min_length=1, max_length=24)
    confirmed: bool = False
    observed: dict[str, str] | None = None


def prune_jobs():
    now = time.monotonic()
    with lock:
        for key, job in list(jobs.items()):
            if job["state"] in ("done", "error", "cancelled") and now - job["updated"] > JOB_TTL:
                del jobs[key]


def update_job(key, **values):
    with lock:
        jobs[key].update(values, updated=time.monotonic())


def create_job(kind):
    prune_jobs()
    with lock:
        if sum(job["state"] in ("queued", "running", "cancelling") for job in jobs.values()) >= 3:
            raise HTTPException(429, "Antrean penuh. Tunggu analisis selesai atau batalkan pekerjaan sebelumnya.")
        completed = sorted((job for job in jobs.values() if job["state"] in ("done", "error", "cancelled")), key=lambda job: job["updated"])
        while len(jobs) >= 8 and completed:
            del jobs[completed.pop(0)["id"]]
        key = uuid.uuid4().hex
        jobs[key] = {"id": key, "kind": kind, "state": "queued", "message": "Menunggu giliran…",
                     "updated": time.monotonic(), "cancel": threading.Event(), "progress": None}
        return key


def run_media(key, path, sample_fps):
    try:
        if jobs[key]["cancel"].is_set():
            update_job(key, state="cancelled", message="Analisis dibatalkan.")
            return
        update_job(key, state="running", message="Membuka berkas…")
        progress = lambda message: update_job(key, message=message)
        if jobs[key]["kind"] == "video":
            result = engine.video(path, sample_fps=sample_fps, progress=progress,
                                  cancelled=jobs[key]["cancel"].is_set,
                                  on_frame=lambda value: update_job(key, progress=value))
        else:
            photo = load_rgb(path)
            if photo.width * photo.height > 32_000_000:
                raise ValueError("Foto melebihi 32 megapiksel. Perkecil foto lalu unggah kembali.")
            result = engine.image(photo, progress)
        state = "cancelled" if jobs[key]["cancel"].is_set() else "done"
        update_job(key, state=state, result=result, message="Analisis dibatalkan." if state == "cancelled" else "Analisis selesai.")
    except (ValueError, UnidentifiedImageError, Image.DecompressionBombError) as error:
        update_job(key, state="error", message=str(error))
    except Exception:
        logger.exception("Analysis job %s failed", key)
        update_job(key, state="error", message="Model atau berkas gagal diproses. Periksa log server dan koneksi untuk unduhan model, lalu coba lagi.")
    finally:
        path.unlink(missing_ok=True)


@app.get("/api/health")
def health():
    return {"status": "ok", "device": "cuda" if torch.cuda.is_available() else "cpu",
            "verification_source": "synthetic", "official_connected": False,
            "privacy": "Berkas diproses di server ini dan dihapus setelah pekerjaan selesai. Hasil di RAM kedaluwarsa setelah 30 menit, diperiksa setiap menit; maksimum delapan pekerjaan."}


@app.post("/api/analyze", status_code=202)
async def analyze(file: UploadFile = File(...), kind: str = Form("photo"), sample_fps: float = Form(1.0)):
    if kind not in ("photo", "video") or not math.isfinite(sample_fps) or not 0.25 <= sample_fps <= 2:
        raise HTTPException(422, "Pilih foto atau video, dengan sampling 0,25 sampai 2 frame per detik.")
    suffix = Path(file.filename or "").suffix.lower()
    allowed = {"photo": (".jpg", ".jpeg", ".png", ".webp"), "video": (".mp4", ".mov", ".webm")}
    if suffix not in allowed[kind]:
        raise HTTPException(415, "Format berkas tidak sesuai dengan mode analisis.")
    key = create_job(kind)
    path = None
    try:
        with tempfile.NamedTemporaryFile(prefix="lajur-", suffix=suffix, delete=False) as destination:
            path = Path(destination.name)
            size = 0
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_BYTES or (kind == "photo" and size > 10 * 1024 * 1024):
                    raise HTTPException(413, "Batas ukuran foto 10 MB dan video 100 MB.")
                destination.write(chunk)
        if size == 0:
            raise HTTPException(422, "Berkas kosong. Pilih berkas lain.")
        executor.submit(run_media, key, path, sample_fps)
    except Exception:
        if path:
            path.unlink(missing_ok=True)
        with lock:
            jobs.pop(key, None)
        raise
    finally:
        await file.close()
    return {"id": key, "state": "queued"}


@app.get("/api/jobs/{key}")
def job_status(key: str):
    prune_jobs()
    with lock:
        job = jobs.get(key)
        if not job:
            raise HTTPException(404, "Pekerjaan tidak ditemukan atau hasil sudah kedaluwarsa.")
        return {name: value for name, value in job.items() if name not in ("cancel", "updated")}


@app.delete("/api/jobs/{key}")
def cancel_job(key: str):
    with lock:
        job = jobs.get(key)
        if not job:
            raise HTTPException(404, "Pekerjaan tidak ditemukan.")
        if job["state"] in ("queued", "running", "cancelling"):
            job["cancel"].set()
            update_job(key, state="cancelling", message="Membatalkan setelah frame atau inferensi saat ini selesai…")
        return {"id": key, "state": job["state"]}


@app.post("/api/verify")
def verify(request: VerificationRequest):
    return VerificationService().verify(request.nrkb, confirmed=request.confirmed, observed=request.observed)


@app.get("/api/research")
def research_status():
    checkpoints = [{"id": name, "ready": (ARTIFACTS / filename).is_file(), "filename": filename}
                   for name, filename in (("attributes", "attributes.pt"), ("plate", "plate_detector.pt"))]
    comparison = ROOT / "artifacts" / "balanced_archive" / "evaluation" / "comparison.json"
    return {"checkpoints": checkpoints, "vehicle": "SSDLite320 COCO, empat kelas", "ocr": "EasyOCR CRAFT + CRNN, bobot publik",
            "tracker": "IoU + Hungarian; baseline, bukan ByteTrack",
            "synthetic_plates": list(SYNTHETIC_RECORDS),
            "local_comparison": json.loads(comparison.read_text()) if comparison.exists() else None,
            "dataset": {"vehicle_archive": (ROOT / "data" / "dataset_balanced").is_dir(),
                        "bali_annotated": (ROOT / "data" / "bali" / "manifest.jsonl").is_file()},
            "training_guide": "/RESEARCH.md"}


@app.get("/RESEARCH.md", include_in_schema=False)
def training_guide():
    from fastapi.responses import PlainTextResponse
    return PlainTextResponse((ROOT / "RESEARCH.md").read_text(encoding="utf-8"))


if (ROOT / "web" / "dist").is_dir():
    app.mount("/", StaticFiles(directory=ROOT / "web" / "dist", html=True), name="web")
