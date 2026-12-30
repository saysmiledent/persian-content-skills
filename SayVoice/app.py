"""Loopback-only desktop web app. Never use a public tunnel or share link."""
from pathlib import Path
import secrets
import socket
import threading
import traceback
import webbrowser
from typing import Literal
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, Response, PlainTextResponse
import voice

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
KEY = secrets.token_urlsafe(32)
ADDRESS = "127.0.0.1"
LIMIT = 20 * 1024 * 1024
Lang = Literal["fa", "ru"]


@app.middleware("http")
async def local(request: Request, call_next):
    if request.headers.get("host") != ADDRESS:
        return Response(status_code=403)
    if request.url.path != "/" and request.headers.get("x-studio") != KEY:
        return Response(status_code=403)
    if request.method == 'POST' and request.headers.get('origin') != "http://" + ADDRESS:
        return Response(status_code=403)
    if request.method == 'POST':
        length = request.headers.get("content-length", "")
        if not length.isdecimal() or int(length) > LIMIT:
            return PlainTextResponse("حداکثر حجم ۲۰ مگابایت است.", 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = ("default-src 'none'; script-src 'unsafe-inline'; "
        "style-src 'unsafe-inline'; connect-src 'self'; media-src blob:; frame-ancestors 'none'; base-uri 'none'")
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/")
def index():
    return HTMLResponse(Path(__file__).with_name("studio.html").read_text(encoding="utf-8").replace("__KEY__", KEY))


@app.get("/status")
def state():
    return dict(status=voice.status, device=voice.device,
                takes={k:[m for m in voice.MOODS if voice.profile(k,m).is_file()] for k in voice.T3},
                profiles={k: voice.profile(k).is_file() for k in voice.T3})


def run(fn, *args):
    if not voice.LOCK.acquire(blocking=False):
        return PlainTextResponse("Studio is busy", 409)
    try:
        voice.status = "Preparing…"
        return fn(*args)
    except ValueError as ex:
        return PlainTextResponse(str(ex), 400)
    except Exception as ex:
        traceback.print_exc()
        return PlainTextResponse(type(ex).__name__ + " · پنجره اجرا را بررسی کن.", 500)
    finally:
        voice.status = "Ready"
        voice.LOCK.release()


@app.post("/profile/{lang}")
async def profile(lang: Lang, request: Request, mood: str="neutral"):
    from starlette.concurrency import run_in_threadpool
    data = await request.body()
    return await run_in_threadpool(run, voice.enroll, lang, data, mood)


@app.post("/remove/{lang}")
def remove(lang: Lang, mood: str="neutral"):
    return run(lambda: voice.profile(lang, mood).unlink(missing_ok=True))


@app.post("/readback/{lang}")
def readback(lang: Lang, body: dict):
    try:
        return voice.plan(lang, body['rows'], body.get('mapping',''))
    except (ValueError, KeyError, TypeError, AttributeError) as ex:
        return PlainTextResponse(str(ex), 400)


@app.post("/render/{lang}/{fmt}")
def render(lang: Lang, fmt: Literal["mp3", "wav"], body: dict):
    def make():
        if "rows" in body:
            result = voice.perform(lang, body["rows"], body.get("mapping",""), float(body.get("speed",1)),
                                   float(body.get("amount",.75)), fmt)
        else:
            result = voice.synth(lang, str(body["text"]), float(body["speed"]), float(body["style"]), fmt)
        return Response(result, media_type="audio/mpeg" if fmt == "mp3" else "audio/wav")
    return run(make)


@app.post("/reshape/{mood}/{fmt}")
async def reshape(mood: str, fmt: Literal["mp3","wav"], request: Request,
                  amount: float=.75, speed: float=1., focus: float | None=None):
    from starlette.concurrency import run_in_threadpool
    data = await request.body()
    def make():
        result = voice.reshape(data, mood, amount, speed, fmt, focus)
        return Response(result, media_type="audio/mpeg" if fmt == "mp3" else "audio/wav")
    return await run_in_threadpool(run, make)


if __name__ == "__main__":
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        ADDRESS = "127.0.0.1:" + str(sock.getsockname()[1])
        print("SayVoice: http://" + ADDRESS + "   Stop: Ctrl+C", flush=True)
        threading.Timer(1.5, webbrowser.open, args=("http://" + ADDRESS,)).start()
        uvicorn.Server(uvicorn.Config(app, access_log=False, proxy_headers=False)).run(sockets=[sock])
