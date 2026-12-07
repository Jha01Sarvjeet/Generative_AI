"""
Download every video of a YouTube playlist as audio (MP3 by default).

Setup (once):
    python -m pip install -U yt-dlp
    # MP3 conversion needs FFmpeg on PATH:  winget install ffmpeg

Usage:
    python yt_playlist_audio.py "<playlist_url>"
    python yt_playlist_audio.py "<playlist_url>" -o my_music -w 6       # 6 songs at a time
    python yt_playlist_audio.py "<playlist_url>" -f m4a --no-convert     # fastest, no FFmpeg

Re-running is safe: songs already downloaded are skipped (see .downloaded.txt).
"""

import argparse
import copy
import shutil
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

try:
    import yt_dlp
except ImportError:
    sys.exit("yt-dlp is not installed. Run:  python -m pip install -U yt-dlp")


DEFAULT_URL = "https://youtube.com/playlist?list=RDaYIq2efHS94&playnext=1&si=FQsg2zFCoGAgrAi0"
JS_RUNTIMES = {"deno": {}, "node": {}}  # YouTube needs a JS runtime for all formats
_print_lock = threading.Lock()


def log(msg: str) -> None:
    with _print_lock:
        print(msg, flush=True)


def list_playlist(url: str):
    """Fetch only the playlist's video ids (fast, no per-video lookups)."""
    opts = {"extract_flat": "in_playlist", "quiet": True, "js_runtimes": JS_RUNTIMES}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    entries = [e for e in (info.get("entries") or []) if e and e.get("id")]
    return info.get("title", "playlist"), [(i, e["id"], e.get("title") or e["id"]) for i, e in enumerate(entries, 1)]


def build_opts(out_dir: str, fmt: str, quality: str, convert: bool) -> dict:
    opts = {
        "format": "bestaudio/best" if convert else "bestaudio[ext=m4a]/bestaudio/best",
        "ignoreerrors": True,                               # skip private/deleted/blocked videos
        "download_archive": f"{out_dir}/.downloaded.txt",   # re-run = resume, no duplicates
        "windowsfilenames": True,
        "noplaylist": True,
        "quiet": True,
        "noprogress": True,
        "no_warnings": True,
        "js_runtimes": JS_RUNTIMES,
    }
    if convert:
        opts["postprocessors"] = [
            {"key": "FFmpegExtractAudio", "preferredcodec": fmt, "preferredquality": quality},
            {"key": "FFmpegMetadata"},
        ]
    return opts


def download_one(idx: int, vid: str, base_opts: dict, out_dir: str) -> str:
    opts = copy.deepcopy(base_opts)
    opts["outtmpl"] = f"{out_dir}/{idx:03d} - %(title)s.%(ext)s"
    with yt_dlp.YoutubeDL(opts) as ydl:
        if ydl.in_download_archive({"id": vid, "extractor_key": "Youtube"}):
            return "skipped"
        info = ydl.extract_info(f"https://www.youtube.com/watch?v={vid}", download=True)
    return "done" if info else "failed"


def download_playlist_audio(url: str, out_dir: str, fmt: str, quality: str, convert: bool, workers: int) -> None:
    if convert and not shutil.which("ffmpeg"):
        print("WARNING: FFmpeg not found, saving original audio (.m4a/.webm) instead of", fmt.upper())
        convert = False

    print("Reading playlist...")
    name, videos = list_playlist(url)
    total = len(videos)
    print(f"Playlist: {name}  |  {total} videos  |  {workers} at a time  ->  {out_dir}\n")

    base_opts = build_opts(out_dir, fmt, quality, convert)
    counts = {"done": 0, "skipped": 0, "failed": 0}
    finished = 0

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(download_one, i, vid, base_opts, out_dir): (i, t) for i, vid, t in videos}
        for fut in as_completed(futures):
            i, t = futures[fut]
            try:
                status = fut.result()
            except Exception as exc:  # keep going on any single-song failure
                status = "failed"
                log(f"    error on {i:03d}: {exc}")
            counts[status] += 1
            finished += 1
            log(f"[{finished}/{total}] {status:<7} {i:03d} - {t}")

    print(f"\nFinished: {counts['done']} downloaded, {counts['skipped']} already had, "
          f"{counts['failed']} failed.  Folder: {out_dir}")


def main() -> None:
    p = argparse.ArgumentParser(description="Download a YouTube playlist as audio.")
    p.add_argument("url", nargs="?", default=DEFAULT_URL, help="Playlist URL")
    p.add_argument("-o", "--out", default="downloads", help="Output folder (default: downloads)")
    p.add_argument("-f", "--format", default="mp3", choices=["mp3", "m4a", "opus", "wav", "flac"],
                   help="Audio format (default: mp3)")
    p.add_argument("-q", "--quality", default="192", help="Bitrate in kbps for lossy formats (default: 192)")
    p.add_argument("-w", "--workers", type=int, default=4, help="Songs downloaded at the same time (default: 4)")
    p.add_argument("--no-convert", action="store_true", help="Keep original audio stream, skip FFmpeg (fastest)")
    args = p.parse_args()

    download_playlist_audio(args.url, args.out, args.format, args.quality,
                            not args.no_convert, max(1, args.workers))


if __name__ == "__main__":
    main()
