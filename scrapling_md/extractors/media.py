"""Extrator de vídeo/áudio (yt-dlp + transcrição local com Whisper)."""

from __future__ import annotations

import os
import re
import tempfile
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from ..config import ExtractOptions
from ..models import ExtractionResult, SourceType
from .base import BaseExtractor

# Domínios reconhecidos como mídia (vídeo/áudio). Não é exaustivo — o yt-dlp
# suporta centenas de sites; isto serve para o roteamento automático.
_MEDIA_DOMAINS = {
    "youtube.com",
    "youtu.be",
    "m.youtube.com",
    "music.youtube.com",
    "vimeo.com",
    "dailymotion.com",
    "twitch.tv",
    "soundcloud.com",
    "ted.com",
    "bitchute.com",
    "rumble.com",
    "facebook.com",
    "tiktok.com",
    "twitter.com",
    "x.com",
    "instagram.com",
}

_MEDIA_EXTENSIONS = (
    ".mp4", ".mkv", ".webm", ".mov", ".avi", ".flv",
    ".mp3", ".wav", ".m4a", ".aac", ".ogg", ".opus", ".flac",
)


class MediaExtractor(BaseExtractor):
    """Baixa o áudio de um vídeo/áudio e transcreve para Markdown."""

    name = "media"

    @classmethod
    def can_handle(cls, source: str, options: Optional[ExtractOptions] = None) -> bool:
        parsed = urlparse(source)
        host = (parsed.netloc or "").lower()
        if host.startswith("www."):
            host = host[4:]
        if host in _MEDIA_DOMAINS:
            return True
        path = (parsed.path or source).lower()
        return path.endswith(_MEDIA_EXTENSIONS)

    # -- yt-dlp -----------------------------------------------------------
    def _ydl_info(self, source: str) -> Dict[str, Any]:
        try:
            from yt_dlp import YoutubeDL
        except Exception as exc:  # pragma: no cover
            raise RuntimeError(
                "O suporte a vídeo/áudio requer 'yt-dlp'. Instale com:\n"
                "    pip install 'scrapling[media]'"
            ) from exc

        opts = {
            "quiet": not self.options.verbose,
            "no_warnings": not self.options.verbose,
            "skip_download": True,
            "noplaylist": True,
        }
        with YoutubeDL(opts) as ydl:
            return ydl.extract_info(source, download=False)

    def _download_audio(self, source: str, tmpdir: str) -> str:
        from yt_dlp import YoutubeDL

        outtmpl = os.path.join(tmpdir, "audio.%(ext)s")
        opts = {
            "quiet": not self.options.verbose,
            "no_warnings": not self.options.verbose,
            "noplaylist": True,
            "format": "bestaudio/best",
            "outtmpl": outtmpl,
            "postprocessors": [
                {"key": "FFmpegExtractAudio", "preferredcodec": "mp3"}
            ],
        }
        with YoutubeDL(opts) as ydl:
            ydl.download([source])
        for fname in os.listdir(tmpdir):
            if fname.startswith("audio."):
                return os.path.join(tmpdir, fname)
        raise RuntimeError("Falha ao baixar o áudio da fonte de mídia.")

    # -- Legendas ---------------------------------------------------------
    @staticmethod
    def _parse_vtt(vtt_text: str) -> str:
        """Extrai texto puro de uma legenda WebVTT/SRT, removendo timestamps."""
        lines: List[str] = []
        seen: set = set()
        for raw in vtt_text.splitlines():
            line = raw.strip()
            if not line or line == "WEBVTT":
                continue
            if "-->" in line:
                continue
            if line.isdigit():
                continue
            # Remove tags de timing inline (<00:00:00.000>) e <c> tags.
            line = re.sub(r"<[^>]+>", "", line).strip()
            if not line or line in seen:
                continue
            seen.add(line)
            lines.append(line)
        return "\n".join(lines).strip()

    def _try_subtitles(self, info: Dict[str, Any]) -> Optional[str]:
        """Tenta obter legendas existentes (manuais ou automáticas)."""
        import urllib.request

        lang = self.options.language
        subs = info.get("subtitles") or {}
        auto = info.get("automatic_captions") or {}

        def pick(track_map: Dict[str, Any]) -> Optional[str]:
            if not track_map:
                return None
            keys = list(track_map.keys())
            chosen = None
            if lang:
                chosen = next((k for k in keys if k == lang or k.startswith(lang)), None)
            if not chosen:
                chosen = next((k for k in keys if k.startswith("en")), None) or keys[0]
            tracks = track_map.get(chosen) or []
            vtt = next((t for t in tracks if t.get("ext") == "vtt"), None)
            return (vtt or (tracks[0] if tracks else {})).get("url")

        url = pick(subs) or pick(auto)
        if not url:
            return None
        try:
            with urllib.request.urlopen(url, timeout=self.options.timeout) as resp:
                data = resp.read().decode("utf-8", errors="replace")
            text = self._parse_vtt(data)
            return text or None
        except Exception:
            return None

    # -- Markdown ---------------------------------------------------------
    @staticmethod
    def _format_duration(seconds: Optional[float]) -> str:
        if seconds is None:
            return ""
        seconds = int(seconds)
        h, m, s = seconds // 3600, (seconds % 3600) // 60, seconds % 60
        return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"

    def _build_metadata(self, info: Dict[str, Any], method: str, language: Optional[str]) -> Dict[str, Any]:
        upload_date = info.get("upload_date")
        if upload_date and len(upload_date) == 8:
            upload_date = f"{upload_date[:4]}-{upload_date[4:6]}-{upload_date[6:]}"
        meta: Dict[str, Any] = {
            "title": info.get("title", ""),
            "uploader": info.get("uploader") or info.get("channel"),
            "upload_date": upload_date,
            "duration": info.get("duration"),
            "duration_string": self._format_duration(info.get("duration")),
            "webpage_url": info.get("webpage_url"),
            "language": language or info.get("language"),
            "transcript_method": method,
            "view_count": info.get("view_count"),
            "tags": info.get("tags") or info.get("categories"),
        }
        desc = info.get("description")
        if desc:
            meta["description"] = desc.strip().split("\n")[0][:300]
        return {k: v for k, v in meta.items() if v not in (None, "", [])}

    def _build_body(self, info: Dict[str, Any], transcript: str) -> str:
        parts: List[str] = []
        desc = (info.get("description") or "").strip()
        if desc:
            parts.append("## Descrição\n\n" + desc)

        chapters = info.get("chapters") or []
        if chapters:
            ch_lines = ["## Capítulos", ""]
            for ch in chapters:
                ts = self._format_duration(ch.get("start_time"))
                ch_lines.append(f"- **{ts}** — {ch.get('title', '').strip()}")
            parts.append("\n".join(ch_lines))

        parts.append("## Transcrição\n\n" + transcript.strip())
        from ..markdown import clean_markdown

        return clean_markdown("\n\n".join(parts))

    def extract(self, source: str) -> ExtractionResult:
        info = self._ydl_info(source)
        transcript: Optional[str] = None
        method = ""
        language = self.options.language

        if self.options.prefer_subtitles:
            transcript = self._try_subtitles(info)
            if transcript:
                method = "subtitles"

        if not transcript:
            from ..transcription import WhisperTranscriber

            with tempfile.TemporaryDirectory(prefix="scrapling_md_") as tmp:
                audio_path = self._download_audio(source, tmp)
                transcriber = WhisperTranscriber(self.options)
                result = transcriber.transcribe(audio_path, language=language)
                if self.options.transcript_sections:
                    transcript = result.to_markdown_sections(
                        self.options.transcript_section_seconds
                    )
                else:
                    transcript = result.to_markdown(self.options.include_timestamps)
                language = result.language
                method = f"faster-whisper:{self.options.whisper_model}"

        metadata = self._build_metadata(info, method, language)
        body = self._build_body(info, transcript or "")
        metadata["word_count"] = len((transcript or "").split())
        return ExtractionResult(
            source_url=info.get("webpage_url", source),
            source_type=SourceType.MEDIA,
            title=info.get("title", ""),
            body_markdown=body,
            metadata=metadata,
        )
