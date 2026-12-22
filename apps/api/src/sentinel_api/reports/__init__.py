"""Reports in four formats, all rendered from the same collected data."""

from .data import collect
from .render import RENDERERS

__all__ = ["RENDERERS", "collect"]
