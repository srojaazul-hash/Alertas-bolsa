"""framework.text — Normalización de texto y construcción de patrones.

Todo el matching del sistema pasa por aquí y es SIEMPRE por palabra o frase
completa. Los bugs más caros de la v1 (abril-junio 2026) fueron substrings:
"beni" dentro de "benin", "port strike" dentro de "transport strike".
"""

import bisect
import re
import unicodedata
from functools import lru_cache

# Separador entre palabras dentro de una misma frase: cualquier cosa que no sea
# palabra ni fin de frase. Evita unir "…closed. Mines in…" como si fuera una idea.
GAP = r"[^\w.!?;]+"

_APOSTROPHES = str.maketrans({"’": "'", "‘": "'", "`": "'", "´": "'", "–": "-", "—": " - "})


def normalize(text: str) -> str:
    """Minúsculas, sin diacríticos, apóstrofos y espacios unificados.

    Los apóstrofos tipográficos importan: "coup d’état" con ’ no coincidía con
    "coup d'etat" en la v1.
    """
    text = (text or "").translate(_APOSTROPHES).lower()
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text).strip()


def term_regex(term: str) -> str:
    """Convierte un término del diccionario en regex (sin límites de palabra).

    `*` al final de una palabra = cualquier terminación ("suspend*").
    Un espacio acepta también guion ("force-majeure").
    """
    words = []
    for word in normalize(term).split(" "):
        words.append(re.escape(word).replace(r"\*", r"\w*"))
    return r"[\s\-]+".join(words)


def any_of(terms) -> str:
    """Alternancia de términos, los más largos primero para preferir la frase específica."""
    ordered = sorted(set(terms), key=len, reverse=True)
    return r"(?<!\w)(?:" + "|".join(term_regex(t) for t in ordered) + r")(?!\w)"


def compile_terms(terms):
    return re.compile(any_of(terms)) if terms else None


def compile_near(left, right, max_gap: int):
    """Patrón "A cerca de B" en cualquier orden, sin cruzar fin de frase."""
    a, b = any_of(left), any_of(right)
    between = r"(?:" + GAP + r"\w+){0," + str(max_gap) + r"}?" + GAP
    return re.compile("(?:" + a + between + b + ")|(?:" + b + between + a + ")")


class Document:
    """Artículo normalizado, con conversión de posición de carácter a palabra."""

    def __init__(self, title: str, body: str, exclusions=None):
        title_norm, body_norm = normalize(title), normalize(body)
        # Muchos feeds repiten el titular al principio del cuerpo; contarlo dos
        # veces no aporta y ensucia la búsqueda de zona por cercanía.
        if title_norm and body_norm.startswith(title_norm):
            body_norm = body_norm[len(title_norm):].lstrip(" .:-")
        text = title_norm + " . " + body_norm
        if exclusions is not None:
            # Se borra conservando la longitud para no mover las posiciones.
            text = exclusions.sub(lambda m: " " * len(m.group()), text)
        self.text = text
        self.title_end = len(title_norm)
        self._starts = [m.start() for m in re.finditer(r"\S+", text)]

    def word_index(self, pos: int) -> int:
        return bisect.bisect_right(self._starts, pos) - 1

    def in_title(self, pos: int) -> bool:
        return pos < self.title_end

    def positions(self, pattern) -> list:
        """[(índice de palabra, está_en_título)] de cada aparición."""
        if pattern is None:
            return []
        return [(self.word_index(m.start()), self.in_title(m.start()))
                for m in pattern.finditer(self.text)]


@lru_cache(maxsize=4096)
def token_set(text: str) -> frozenset:
    return frozenset(w for w in re.findall(r"\w+", normalize(text)) if len(w) > 2)


def similarity(a: str, b: str) -> float:
    """Jaccard de palabras: 1.0 = mismos términos."""
    sa, sb = token_set(a), token_set(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)
