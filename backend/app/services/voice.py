import asyncio
import time
from pathlib import Path

import edge_tts

DEFAULT_VOICE = "en-IN-NeerjaNeural"  # Male: en-IN-PrabhatNeural


async def _synthesize(text: str, out_path: Path, voice: str) -> None:
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(str(out_path))


def _offline_tts(text: str, out_path: Path) -> Path:
    """Internet ke bina Windows ki awaaz se WAV banata hai."""
    import pyttsx3

    wav_path = out_path.with_suffix(".wav")
    engine = pyttsx3.init()
    engine.setProperty("rate", 165)
    engine.save_to_file(text, str(wav_path))
    engine.runAndWait()
    engine.stop()
    if not wav_path.exists() or wav_path.stat().st_size == 0:
        raise RuntimeError("Offline TTS failed")
    return wav_path


def synthesize_speech(text: str, out_path: Path, voice: str = DEFAULT_VOICE, retries: int = 2) -> Path:
    """Pehle Edge-TTS (online). Fail ho to offline pyttsx3 par chala jata hai."""
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # cache: pehle se bani file dobara nahi banti
    for cached in (out_path, out_path.with_suffix(".wav")):
        if cached.exists() and cached.stat().st_size > 0:
            return cached

    for attempt in range(1, retries + 1):
        try:
            asyncio.run(_synthesize(text, out_path, voice))
            if out_path.exists() and out_path.stat().st_size > 0:
                return out_path
        except Exception:
            out_path.unlink(missing_ok=True)
            time.sleep(attempt)

    print("Edge-TTS unavailable, using offline voice")
    return _offline_tts(text, out_path)