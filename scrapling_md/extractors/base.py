"""Interface base dos extratores."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from ..config import ExtractOptions
from ..models import ExtractionResult


class BaseExtractor(ABC):
    """Contrato comum a todos os extratores de fonte."""

    name: str = "base"

    def __init__(self, options: Optional[ExtractOptions] = None):
        self.options = options or ExtractOptions()

    @classmethod
    @abstractmethod
    def can_handle(cls, source: str, options: Optional[ExtractOptions] = None) -> bool:
        """Retorna True se este extrator é capaz de tratar a fonte informada."""
        raise NotImplementedError

    @abstractmethod
    def extract(self, source: str) -> ExtractionResult:
        """Extrai a fonte e retorna um ``ExtractionResult``."""
        raise NotImplementedError
