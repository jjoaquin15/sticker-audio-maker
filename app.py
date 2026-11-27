
from pathlib import Path
import shutil
import subprocess
import uuid

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.background import BackgroundTask

BASE = Path(__file__).parent
WORK = BASE / "work"
WORK.mkdir(exist_ok=True)

app = FastAPI(title="Sticker Audio Maker")

app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")

MAX_VIDEO_SIZE = 200 * 1024 * 1024
MAX_AUDIO_SIZE = 50 * 1024 * 1024


@app.get("/")
def home():
    return FileResponse(BASE / "static" / "index.html")


def run(cmd):
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=180
    )

    if result.returncode != 0:
        error = (result.stderr or result.stdout or "Error desconocido")[-2000:]
        raise RuntimeError(error)


async def save_upload(upload, destination, max_size):
    total = 0

    with destination.open("wb") as output:
        while True:
            chunk = await upload.read(1024 * 1024)

            if not chunk:
                break

            total += len(chunk)

            if total > max_size:
                raise HTTPException(
                    status_code=413,
                    detail="El archivo supera el tamaño máximo permitido."
                )

            output.write(chunk)

    if total == 0:
        raise HTTPException(
            status_code=400,
            detail="Uno de los archivos está vacío."
        )


@app.post("/create")
async def create(
    video: UploadFile = File(...),
    audio: UploadFile = File(...),
    video_start: float = Form(0),
    video_end: float = Form(5),
    audio_start: float = Form(0),
    audio_end: float = Form(5),
):
    if video_start < 0 or audio_start < 0:
        raise HTTPException(400, "Los tiempos no pueden ser negativos.")

    if video_end <= video_start or audio_end <= audio_start:
        raise HTTPException(400, "El final debe ser posterior al inicio.")

    video_duration = video_end - video_start
    audio_duration = audio_end - audio_start

    if video_duration > 30 or audio_duration > 30:
        raise HTTPException(
            400,
            "Cada fragmento puede durar como máximo 30 segundos."
        )

    video_ext = Path(video.filename or "").suffix.lower()
    audio_ext = Path(audio.filename or "").suffix.lower()

    allowed_video = {
        ".mp4", ".mov", ".m4v", ".avi", ".webm", ".mkv"
    }

    if video_ext not in allowed_video:
        raise HTTPException(
            400,
            "El video debe estar en formato MP4, MOV, M4V, AVI, WEBM o MKV."
        )

    if audio_ext != ".mp3":
        raise HTTPException(
            400,
            "El audio debe ser un archivo MP3."
        )

    job = WORK / uuid.uuid4().hex
    job.mkdir(parents=True, exist_ok=True)

    try:
        video_path = job / ("video" + video_ext)
        audio_path = job / "audio.mp3"

        await save_upload(video, video_path, MAX_VIDEO_SIZE)
        await save_upload(audio, audio_path, MAX_AUDIO_SIZE)

        output = job / "resultado.mp4"

        duration = min(video_duration, audio_duration)

        video_filter = (
            f"trim=start={video_start:.3f}:duration={duration:.3f},"
            "setpts=PTS-STARTPTS,"
            "scale=512:512:force_original_aspect_ratio=decrease,"
            "pad=512:512:(ow-iw)/2:(oh-ih)/2,"
            "fps=15"
        )

        audio_filter = (
            f"atrim=start={audio_start:.3f}:duration={duration:.3f},"
            "asetpts=PTS-STARTPTS"
        )

        run([
            "ffmpeg",
            "-y",
            "-i", str(video_path),
            "-i", str(audio_path),
            "-filter_complex",
            f"[0:v]{video_filter}[v];[1:a]{audio_filter}[a]",
            "-map", "[v]",
            "-map", "[a]",
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "128k",
            "-shortest",
            "-movflags", "+faststart",
            str(output)
        ])

        return FileResponse(
            output,
            media_type="video/mp4",
            filename="sticker-con-audio.mp4",
            background=BackgroundTask(
                shutil.rmtree,
                job,
                ignore_errors=True
            )
        )

    except HTTPException:
        shutil.rmtree(job, ignore_errors=True)
        raise

    except Exception as error:
        shutil.rmtree(job, ignore_errors=True)
        raise HTTPException(
            status_code=500,
            detail=f"No se pudo crear el video: {str(error)[:1000]}"
        )

    finally:
        await video.close()
        await audio.close()
