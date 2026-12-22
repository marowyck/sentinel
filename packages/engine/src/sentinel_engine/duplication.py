"""Token-based clone detection.

Textual clones match token for token. Structural clones match once names and
literals are abstracted away; their similarity is the share of tokens that are
also equal, so it is measured rather than guessed.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from .config import Thresholds
from .model import Module, Token

_ABSTRACT = {
    "identifier": "ID",
    "property_identifier": "ID",
    "shorthand_property_identifier": "ID",
    "shorthand_property_identifier_pattern": "ID",
    "type_identifier": "ID",
    "private_property_identifier": "ID",
    "string": "LIT",
    "string_fragment": "LIT",
    "number": "LIT",
    "integer": "LIT",
    "float": "LIT",
}
_MIN_VARIETY = 12
_STRUCTURAL_FACTOR = 1.5
_MAX_BUCKET = 24


@dataclass(slots=True)
class Clone:
    kind: str  # "textual" or "structural"
    left: str
    left_start: int
    left_end: int
    right: str
    right_start: int
    right_end: int
    tokens: int
    similarity: float


@dataclass(slots=True)
class DuplicationReport:
    clones: list[Clone]
    duplicated_lines: dict[str, set[int]]


Stream = tuple[str, list[Token]]


def detect(modules: Sequence[Module], thresholds: Thresholds) -> DuplicationReport:
    streams = [(m.path, _relevant(m)) for m in modules if not m.is_test]
    textual = _match(streams, "textual", thresholds.duplicate_tokens, thresholds.duplicate_lines)
    window = int(thresholds.duplicate_tokens * _STRUCTURAL_FACTOR)
    structural = [
        clone
        for clone in _match(streams, "structural", window, thresholds.duplicate_lines)
        if not any(_overlaps(clone, other) for other in textual)
    ]
    lines: dict[str, set[int]] = {}
    for clone in textual:
        lines.setdefault(clone.left, set()).update(range(clone.left_start, clone.left_end + 1))
        lines.setdefault(clone.right, set()).update(range(clone.right_start, clone.right_end + 1))
    return DuplicationReport(textual + structural, lines)


def _relevant(module: Module) -> list[Token]:
    """Import blocks repeat by nature, so they are not evidence of duplication."""
    skipped: set[int] = set()
    for item in module.imports:
        if item.kind != "lazy":
            skipped.add(item.line)
    ranges = [
        (n.start_point[0] + 1, n.end_point[0] + 1)
        for n in module.root.children
        if n.type in ("import_statement", "import_from_statement")
    ]
    for start, end in ranges:
        skipped.update(range(start, end + 1))
    return [t for t in module.tokens if t.start not in skipped and t.text.strip()]


def _match(streams: list[Stream], kind: str, window: int, min_lines: int) -> list[Clone]:
    keys = [
        [t.text if kind == "textual" else _ABSTRACT.get(t.type, t.text) for t in tokens]
        for _, tokens in streams
    ]
    seen: dict[int, list[tuple[int, int]]] = {}
    clones: list[Clone] = []
    for index, stream in enumerate(keys):
        position, covered = 0, 0
        for position, digest in enumerate(_rolling(stream, window)):
            bucket = seen.setdefault(digest, [])
            if position >= covered:
                best = _longest(keys, bucket, index, position, window)
                if best:
                    other, start, length = best
                    clone = _clone(streams, kind, (other, start), (index, position), length)
                    if _worthwhile(clone, stream[position : position + length], min_lines):
                        clones.append(clone)
                        covered = position + length
            if len(bucket) < _MAX_BUCKET:
                bucket.append((index, position))
    return clones


def _rolling(stream: list[str], window: int) -> list[int]:
    base, modulus = 1_000_003, (1 << 61) - 1
    if len(stream) < window:
        return []
    values = [hash(item) & 0xFFFFFFFF for item in stream]
    lead = pow(base, window - 1, modulus)
    digest = 0
    for value in values[:window]:
        digest = (digest * base + value) % modulus
    digests = [digest]
    for index in range(window, len(values)):
        digest = ((digest - values[index - window] * lead) * base + values[index]) % modulus
        digests.append(digest)
    return digests


def _longest(
    keys: list[list[str]], bucket: list[tuple[int, int]], index: int, position: int, window: int
) -> tuple[int, int, int] | None:
    best: tuple[int, int, int] | None = None
    for other, start in bucket:
        limit = position - start if other == index else len(keys[other]) - start
        limit = min(limit, len(keys[index]) - position)
        length = 0
        left, right = keys[other], keys[index]
        while length < limit and left[start + length] == right[position + length]:
            length += 1
        if length >= window and (best is None or length > best[2]):
            best = (other, start, length)
    return best


def _clone(
    streams: list[Stream], kind: str, left: tuple[int, int], right: tuple[int, int], length: int
) -> Clone:
    left_path, left_tokens = streams[left[0]]
    right_path, right_tokens = streams[right[0]]
    a = left_tokens[left[1] : left[1] + length]
    b = right_tokens[right[1] : right[1] + length]
    equal = sum(1 for x, y in zip(a, b, strict=True) if x.text == y.text)
    return Clone(
        kind, left_path, a[0].start, a[-1].end, right_path, b[0].start, b[-1].end, length,
        round(100 * equal / length, 1),
    )  # fmt: skip


def _worthwhile(clone: Clone, keys: list[str], min_lines: int) -> bool:
    span = min(clone.left_end - clone.left_start, clone.right_end - clone.right_start) + 1
    return span >= min_lines and len(set(keys)) >= _MIN_VARIETY


def _overlaps(a: Clone, b: Clone) -> bool:
    return a.right == b.right and a.right_start <= b.right_end and b.right_start <= a.right_end
