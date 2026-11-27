from pathlib import Path
import shutil, subprocess, uuid
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

BASE = Path(__file__).parent
WORK = BASE / "work"
WORK.mkdir(exist_ok=True)
app = FastAPI(title="Sticker Audio Maker")

app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")

@app.get("/")
def home():
    return FileResponse(BASE / "static" / "index.html")

def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError((p.stderr or p.stdout)[-2500:])

@app.post("/create")
async def create(
    video: UploadFile = File(...),
    youtube_url: str = Form(...),
    video_start: float = Form(0),
    video_end: float = Form(5),
    audio_start: float = Form(0),
    audio_end: float = Form(5),
):
    if not youtube_url.startswith(("https://www.youtube.com/", "https://youtu.be/", "https://m.youtube.com/")):
        raise HTTPException(400, "Pegá un enlace válido de YouTube.")
    if video_start < 0 or audio_start < 0 or video_end <= video_start or audio_end <= audio_start:
        raise HTTPException(400, "Revisá los tiempos de inicio y final.")
    if video_end - video_start > 30 or audio_end - audio_start > 30:
        raise HTTPException(400, "La primera versión permite fragmentos de hasta 30 segundos.")
    job = WORK / uuid.uuid4().hex
    job.mkdir()
    try:
        video_path = job / "input_video"
        suffix = Path(video.filename or "video.mp4").suffix or ".mp4"
        video_path = video_path.with_suffix(suffix)
        with video_path.open("wb") as out:
            shutil.copyfileobj(video.file, out)

        audio_template = str(job / "audio.%(ext)s")
        # yt-dlp is used only for material the user is authorized to download.
        run(["yt-dlp", "--no-playlist", "-f", "bestaudio/best", "-o", audio_template, youtube_url])
        audio_files = list(job.glob("audio.*"))
        if not audio_files:
            raise RuntimeError("No se pudo obtener el audio del enlace.")

        output = job / "resultado.mp4"
        duration = min(video_end - video_start, audio_end - audio_start)
        run([
            "ffmpeg", "-y",
            "-ss", str(video_start), "-i", str(video_path),
            "-ss", str(audio_start), "-i", str(audio_files[0]),
            "-t", str(duration),
            "-map", "0:v:0", "-map", "1:a:0",
            "-vf", "scale=512:512:force_original_aspect_ratio=decrease,pad=512:512:(ow-iw)/2:(oh-ih)/2,fps=15",
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-shortest",
            "-movflags", "+faststart", str(output)
        ])
        return FileResponse(output, media_type="video/mp4", filename="sticker-con-audio.mp4")
    except RuntimeError as e:
        raise HTTPException(500, f"No se pudo crear el archivo: {e}")
    finally:
        # Files are retained briefly by the hosting environment; configure cleanup for production.
        pass
