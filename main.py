
import re
from typing import Optional
from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import httpx

app = FastAPI(title="Anonymous Viewer (TikTok) - Demo", version="0.1.0")

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

TIKTOK_OEMBED = "https://www.tiktok.com/oembed"

VIDEO_URL_RE = re.compile(r"(https?://)?(www\.)?tiktok\.com/(@[^/]+/video/\d+|v/\d+|player/v1/\d+|[^ ]+)", re.IGNORECASE)

def build_creator_url(handle: str) -> str:
    h = handle.strip()
    if h.startswith("@"):
        h = h[1:]
    return f"https://www.tiktok.com/@{h}"

async def fetch_oembed(url: str) -> dict:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(TIKTOK_OEMBED, params={"url": url}, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        return r.json()

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.post("/tiktok/resolve", response_class=HTMLResponse)
async def tiktok_resolve(request: Request, query: str = Form(...)):
    q = query.strip()
    try:
        # If it's a TikTok URL, resolve as a single post embed
        if VIDEO_URL_RE.search(q):
            # The oEmbed endpoint handles normal post URLs.
            # If a short redirect URL was provided (vm.tiktok.com/*), users should paste the final URL.
            data = await fetch_oembed(q)
            title = data.get("title") or "TikTok Video"
            embed_html = data.get("html", "")
            return templates.TemplateResponse("result.html", {"request": request, "title": title, "embed_html": embed_html, "kind": "video", "raw_url": q})
        else:
            # Treat as a username/handle and use Creator Profile Embed via oEmbed
            creator_url = build_creator_url(q)
            data = await fetch_oembed(creator_url)
            title = data.get("title") or "TikTok Creator"
            embed_html = data.get("html", "")
            return templates.TemplateResponse("result.html", {"request": request, "title": title, "embed_html": embed_html, "kind": "creator", "raw_url": creator_url})
    except httpx.HTTPStatusError as e:
        msg = f"Could not embed this URL/handle. Make sure it's a *public* TikTok post or profile. ({e.response.status_code})"
        return templates.TemplateResponse("error.html", {"request": request, "message": msg})
    except Exception as e:
        return templates.TemplateResponse("error.html", {"request": request, "message": f\"Unexpected error: {e}\"})

@app.get("/healthz", response_class=PlainTextResponse)
async def healthz():
    return "ok"

@app.get("/robots.txt", response_class=PlainTextResponse)
def robots():
    return "User-agent: *\nDisallow: /healthz\n"
