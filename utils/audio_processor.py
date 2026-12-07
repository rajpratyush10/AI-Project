import os
import streamlit as st
import yt_dlp
from pydub import AudioSegment

DOWNLOAD_DIR = "/tmp/downloads" if os.name != "nt" else "downloads"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)


def _get_config(key: str, default: str = "") -> str:
    """Read a config value from environment variables or Streamlit Secrets."""
    val = os.getenv(key)
    if val:
        return val.strip()
    try:
        if key in st.secrets:
            return str(st.secrets[key]).strip()
    except Exception:
        pass
    return default


def _resolve_cookie_file() -> str | None:
    """Return path to cookies.txt on disk or write YT_COOKIES secret to /tmp."""
    cookies_path = _get_config("YT_COOKIES_PATH", "cookies.txt")
    if os.path.exists(cookies_path):
        return cookies_path

    cookies_content = _get_config("YT_COOKIES")
    if cookies_content:
        tmp_cookie_path = "/tmp/yt_cookies.txt"
        with open(tmp_cookie_path, "w", encoding="utf-8") as f:
            f.write(cookies_content + "\n")
        return tmp_cookie_path

    return None


def download_youtube_audio(url: str) -> str:
    output_path = os.path.join(DOWNLOAD_DIR, "%(id)s.%(ext)s")
    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": output_path,
        "source_address": "0.0.0.0",  # Force IPv4 to avoid cloud IPv6 /64 blocks
        "js_runtimes": {"deno": {}, "node": {}},
        "remote_components": ["ejs:github"],
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "wav",
            }
        ],
        "postprocessor_args": ["-ac", "1", "-ar", "16000"],
        "quiet": True,
    }

    cookie_file = _resolve_cookie_file()
    browser = _get_config("YT_BROWSER")

    if cookie_file:
        ydl_opts["cookiefile"] = cookie_file
    elif browser:
        ydl_opts["cookiesfrombrowser"] = tuple(browser.split(":"))

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        base_name = os.path.splitext(ydl.prepare_filename(info))[0]
        filename = base_name + ".wav"

    return filename


def convert_to_wav(input_path: str) -> str:
    """Convert any audio/video file to 16kHz mono WAV format using pydub."""
    output_path = os.path.splitext(input_path)[0] + "_converted.wav"
    audio = AudioSegment.from_file(input_path)
    audio = audio.set_channels(1).set_frame_rate(16000)
    audio.export(output_path, format="wav")
    return output_path


def chunk_audio(wav_path: str, chunk_minutes: int = 5) -> list:
    audio = AudioSegment.from_wav(wav_path)
    chunk_ms = chunk_minutes * 60 * 1000
    chunks = []

    for i, start in enumerate(range(0, len(audio), chunk_ms)):
        chunk = audio[start : start + chunk_ms]
        chunk_path = f"{wav_path}_chunk_{i}.wav"
        chunk.export(chunk_path, format="wav")
        chunks.append(chunk_path)

    return chunks


def process_input(source: str) -> list:
    if source.startswith("http://") or source.startswith("https://"):
        print("Detected YouTube URL. Downloading audio...")
        wav_path = download_youtube_audio(source)
    else:
        print("Detected local file. Converting to WAV...")
        wav_path = convert_to_wav(source)

    print("Chunking audio...")
    chunks = chunk_audio(wav_path)
    print(f"Audio ready — {len(chunks)} chunk(s) created.")
    return chunks