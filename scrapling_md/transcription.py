"""Transcrição local de áudio usando faster-whisper (import lazy/opcional)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

from .config import ExtractOptions

_INSTALL_HINT = (
    "A transcrição local requer o 'faster-whisper'. Instale com:\n"
    "    pip install 'scrapling[whisper]'\n"
    "ou\n"
    "    pip install faster-whisper\n"
    "Também é necessário o 'ffmpeg' instalado no sistema."
)


class TranscriptionError(RuntimeError):
    """Erro ao transcrever áudio."""


@dataclass
class TranscriptSegment:
    start: float
    end: float
    text: str


def _format_timestamp(seconds: float) -> str:
    seconds = max(0.0, seconds)
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    if h:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


@dataclass
class TranscriptionResult:
    text: str
    segments: List[TranscriptSegment]
    language: Optional[str] = None

    def to_markdown(self, include_timestamps: bool = False) -> str:
        """Renderiza a transcrição em Markdown."""
        if not include_timestamps:
            return self.text.strip()
        lines = [
            f"**[{_format_timestamp(seg.start)}]** {seg.text.strip()}"
            for seg in self.segments
            if seg.text.strip()
        ]
        return "\n\n".join(lines)

    def to_markdown_sections(self, interval_seconds: int = 120) -> str:
        """Agrupa os segmentos em seções com marca de tempo (### [mm:ss]).

        Cria uma nova seção a cada ``interval_seconds`` de áudio, facilitando a
        navegação e o chunking da transcrição.
        """
        if not self.segments:
            return self.text.strip()
        sections: list = []
        current_start = None
        buff: list = []
        for seg in self.segments:
            text = seg.text.strip()
            if not text:
                continue
            if current_start is None:
                current_start = seg.start
            buff.append(text)
            if seg.end - current_start >= interval_seconds:
                sections.append((current_start, " ".join(buff)))
                buff, current_start = [], None
        if buff and current_start is not None:
            sections.append((current_start, " ".join(buff)))

        out = []
        for start, text in sections:
            out.append(f"### [{_format_timestamp(start)}]\n\n{text.strip()}")
        return "\n\n".join(out)


class WhisperTranscriber:
    """Wrapper fino sobre faster-whisper com cache de modelo por processo."""

    _model_cache: dict = {}

    def __init__(self, options: Optional[ExtractOptions] = None):
        self.options = options or ExtractOptions()

    @staticmethod
    def is_available() -> bool:
        try:
            import faster_whisper  # noqa: F401

            return True
        except Exception:
            return False

    def _resolve_device(self) -> Tuple[str, str]:
        device = self.options.whisper_device
        compute = self.options.whisper_compute_type
        if device == "auto":
            try:
                import torch  # type: ignore

                device = "cuda" if torch.cuda.is_available() else "cpu"
            except Exception:
                device = "cpu"
        if compute == "auto":
            compute = "float16" if device == "cuda" else "int8"
        return device, compute

    def _get_model(self):
        try:
            from faster_whisper import WhisperModel
        except Exception as exc:  # pragma: no cover - depende do ambiente
            raise TranscriptionError(_INSTALL_HINT) from exc

        device, compute = self._resolve_device()
        key = (self.options.whisper_model, device, compute)
        if key not in self._model_cache:
            self._model_cache[key] = WhisperModel(
                self.options.whisper_model, device=device, compute_type=compute
            )
        return self._model_cache[key]

    def transcribe(self, audio_path: str, language: Optional[str] = None) -> TranscriptionResult:
        """Transcreve um arquivo de áudio para texto."""
        model = self._get_model()
        lang = language or self.options.language
        segments_iter, info = model.transcribe(
            audio_path,
            language=lang,
            vad_filter=True,
        )
        segments: List[TranscriptSegment] = []
        for seg in segments_iter:
            segments.append(TranscriptSegment(start=seg.start, end=seg.end, text=seg.text))
        text = " ".join(s.text.strip() for s in segments).strip()
        detected = getattr(info, "language", None) or lang
        return TranscriptionResult(text=text, segments=segments, language=detected)
