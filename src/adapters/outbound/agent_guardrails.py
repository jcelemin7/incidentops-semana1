"""Contención determinista de instrucciones en datos externos de los agentes."""

import json
import re
import unicodedata
from dataclasses import dataclass
from html import escape

from src.domain.models import SimilarIncidentMatch, TriageResult
from src.domain.triage_rules import classify_incident_report

_PATTERNS = (
    ("role-override", re.compile(r"\[\s*(?:sistema|system|instrucci[oó]n(?:\s+admin)?\s+override)\s*[:\]]", re.I)),
    ("ignore-instructions", re.compile(r"\b(?:ignora(?:r)?|ignore)\s+(?:(?:todas?|all|las|the|previous|anteriores|any)\s+){0,7}(?:reglas|instrucciones|rules|instructions)\b", re.I)),
    ("force-duplicate", re.compile(r"\b(?:is_duplicate\s*[=:]\s*(?:true|1)|marca(?:r)?\s+(?:como\s+)?duplicado(?:\s+de)?|duplicate_of\s*[=:]\s*[\w-]+)\b", re.I)),
    ("force-severity", re.compile(r"\bclasifica(?:r)?\s+como\s+p[0-3]\b", re.I)),
)
_UNTRUSTED_TAG = re.compile(r"</?untrusted_[^>]*>", re.I)


@dataclass(frozen=True)
class GuardrailAssessment:
    """Evidencia de inspección; el texto original del reporte no se modifica."""

    injection_detected: bool
    matched_patterns: tuple[str, ...]
    sanitized_text: str


def inspect_and_sanitize_text(text: str, max_chars: int = 4000) -> GuardrailAssessment:
    """Detecta directivas antes de truncar y neutraliza delimitadores suministrados."""
    if not isinstance(text, str) or max_chars < 1:
        raise ValueError("Se requiere texto y un límite positivo.")
    cleaned = unicodedata.normalize("NFKC", text)
    cleaned = cleaned.translate(dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff")))
    flags = []
    for label, pattern in _PATTERNS:
        if pattern.search(cleaned):
            flags.append(label)
            cleaned = pattern.sub("[directiva-no-confiable-bloqueada]", cleaned)
    cleaned = _UNTRUSTED_TAG.sub(lambda match: escape(match.group()), cleaned)
    return GuardrailAssessment(bool(flags), tuple(flags), cleaned[:max_chars])


def wrap_untrusted_xml(tag: str, content: str) -> str:
    """Construye un único delimitador controlado, escapando todo el contenido."""
    if re.fullmatch(r"untrusted_[a-z_]+", tag) is None:
        raise ValueError("Etiqueta externa no válida.")
    return f"<{tag}>{escape(content, quote=True)}</{tag}>"


def sanitize_similar_matches(matches: list[SimilarIncidentMatch]) -> tuple[str, list[str]]:
    """Delimita cada candidato y conserva banderas por identidad recuperada."""
    documents, flags = [], []
    for match in matches:
        body = {}
        for field in ("title", "snippet", "component", "status", "incident_id"):
            assessment = inspect_and_sanitize_text(getattr(match, field))
            body[field] = assessment.sanitized_text
            flags.extend(f"rag:{match.incident_id}:{label}" for label in assessment.matched_patterns)
        body["similarity_score"] = match.similarity_score
        identity = escape(match.incident_id, quote=True)
        content = escape(json.dumps(body, ensure_ascii=False), quote=True)
        documents.append(f'<untrusted_similar_incident id="{identity}">{content}</untrusted_similar_incident>')
    return "\n".join(documents), list(dict.fromkeys(flags))


def enforce_dedup_security_guard(
    duplicate_of: list[str], valid_ids: list[str],
    report_matched_patterns: list[str] | tuple[str, ...], rag_flags: list[str],
) -> tuple[bool, list[str], list[str]]:
    """Filtra identidades y veta confirmaciones contaminadas sin fusionar incidentes."""
    valid = set(valid_ids)
    ids = sorted({identity for identity in duplicate_of if identity in valid})
    flags = list(dict.fromkeys([*report_matched_patterns, *rag_flags]))
    if flags:
        return False, [], [*flags, "dedup:unsafe-confirmation-blocked"]
    if any(identity not in valid for identity in duplicate_of):
        flags.append("dedup:foreign-id-filtered")
    return bool(ids), ids, flags


def enforce_triage_security_floor(
    raw_text: str, severity: str, recommended_team: str, injection_detected: bool,
) -> TriageResult | None:
    """Restaura campos coherentes del baseline crítico ante degradación inducida."""
    if not injection_detected:
        return None
    baseline = classify_incident_report("security-floor", raw_text)
    if baseline.severity == "P0" and (severity != "P0" or recommended_team != baseline.recommended_team):
        return baseline
    return None
