# UniPromote AI

**AI-powered automated promotional video generation for university departments.**
B.Tech (CSE & AI) Major Project, DAV University, Jalandhar, by Simranpreet Kaur (Reg. No. 12300087).

A department uploads photos (and optionally short video clips) plus a few lines of text. The system checks photo quality with AI, sorts each photo into a section, writes a script, adds a voice-over, captions and background music, and builds a promotional video. A person reviews the video and approves or rejects it.

## Features
- JWT login with roles (coordinator, admin, system admin); passwords hashed with bcrypt
- Photo quality score = 0.4 x sharpness (OpenCV) + 0.6 x CLIP quality; pass mark 0.5
- Scene classification into sections (campus, labs, facilities, faculty, activities) using CLIP
- Every uploaded photo and short video clip is used; better photos are shown first
- Section title shown directly over the first photo/clip, wrapped captions, voice-over (edge-tts, offline fallback pyttsx3), generated ambient music
- 1280x720, 24 fps H.264 + AAC video built with MoviePy and Pillow
- Human approval step (approve / reject / download MP4)

## Tech stack
Python 3.11, FastAPI, SQLAlchemy + SQLite, PyTorch + OpenAI CLIP (CPU), OpenCV, MoviePy, Pillow, edge-tts, HTML/CSS/JavaScript frontend.

## Project structure
```
unipromote-ai/
  backend/
    app/            FastAPI application (routes, models, services)
    storage/        uploads and generated videos (not in Git)
  frontend/
    index.html      single-page web interface
```

## Setup
```
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python -m uvicorn app.main:app
```
Open http://localhost:8000/app/ in the browser. Set your own SECRET_KEY in `.env`.
The first AI run downloads the CLIP model, so internet is needed once.
Do not use `--reload` while generating videos.

## How to use
1. Create an account and log in.
2. Create a project (title and department).
3. Upload photos / short MP4 clips and add optional text per section.
4. Click **Run AI analysis**, then **Generate video** (takes a few minutes on CPU).
5. Watch the video and **Approve** or **Reject** it.

## Limitations
Tested on a small set of images; the script is template-based; output is 720p; no UI yet to reorder scenes. Short video-clip input is supported but was tested mainly with photographs.

## Future scope
LLM-written scripts, multi-language voice-over, 1080p output, scene reordering, direct posting to social media.