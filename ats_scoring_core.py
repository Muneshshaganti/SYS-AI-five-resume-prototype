"""Strict, evidence-only Gemini parsing and the shared deterministic ATS scorer.

This module stays at the repository root for the Lambda handler. The canonical
scoring implementation and Pydantic schemas live under backend/app so the API
and Lambda use the same category names, weights, statuses, and calculation.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any


BACKEND_ROOT = Path(__file__).resolve().parent / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.schemas.ats import (  # noqa: E402
    ATSJobCriteria,
    ATSThresholds,
    ATSWeights,
    CandidateEvidence,
    CandidateWorkPreferences,
    EducationEvidence,
    EducationRecord,
    EvidenceQuote,
    ExperienceEvidence,
    ExperienceRecord,
    JobFitAssessment,
    _normalize_source,
    _source_contains_excerpt,
)

from app.services.ats_scoring import (  # noqa: E402
    SCORING_VERSION,
    build_result_identity,
    calculate_ats_score as _calculate_ats_score,
    configuration_fingerprint,
    validate_criteria_against_jd,
    validate_weighted_criteria_defined,
    _date_tokens_in_text,
    _parse_experience_month,
    EDUCATION_EVIDENCE_PATTERNS,
)


WEIGHTS = ATSWeights().model_dump()


def _decode_json(response_text: str) -> dict[str, Any]:
    if not isinstance(response_text, str):
        raise ValueError("Gemini extraction response must be text.")
    raw = response_text.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.IGNORECASE)
        raw = re.sub(r"\s*```$", "", raw)
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError("Gemini returned invalid JSON extraction data.") from exc
    if not isinstance(data, dict):
        raise ValueError("Gemini extraction response must be a JSON object.")
    return data


def _validate_quote_with_page_recovery(
    source: str,
    quote: Any,
    resume_pages: list[str] | None,
) -> tuple[Any, str | None, bool]:
    """Validate a verbatim excerpt and safely repair only a uniquely identifiable PDF page.

    The excerpt must exist in the complete extracted resume. For PDFs, a missing
    or incorrect page number is repaired only when the exact normalized excerpt
    occurs on exactly one physical page. Repeated excerpts remain ambiguous and
    are never assigned a guessed page.
    """
    if (getattr(quote, "source", "") or "").strip().casefold() != "resume":
        return quote, "SOURCE_NOT_RESUME", False
    if not _source_contains_excerpt(source, quote.text):
        return quote, "QUOTE_NOT_FOUND_IN_RESUME", False

    # None means no page metadata was supplied by the caller (legacy parser use).
    if resume_pages is None:
        return quote, None, False

    # An empty page list is a DOCX: physical pagination is not stable.
    if not resume_pages:
        if quote.page is not None:
            return quote, "PAGE_NOT_ALLOWED_FOR_DOCX", False
        return quote, None, False

    matching_pages = [
        page_number
        for page_number, page_text in enumerate(resume_pages, start=1)
        if _source_contains_excerpt(_normalize_source(page_text), quote.text)
    ]

    # Keep an already-correct physical citation, even if the same quote is
    # repeated elsewhere in the document.
    if quote.page is not None and quote.page in matching_pages:
        return quote, None, False

    # Repair only when the quote can be located on exactly one page.
    if len(matching_pages) == 1:
        corrected = quote.model_copy(update={"page": matching_pages[0]})
        return corrected, None, True

    if len(matching_pages) > 1:
        return quote, "PDF_PAGE_MATCH_AMBIGUOUS", False

    if quote.page is not None and (quote.page < 1 or quote.page > len(resume_pages)):
        return quote, "PAGE_OUT_OF_RANGE", False
    return quote, "QUOTE_NOT_FOUND_ON_CITED_PAGE", False


def _quote_validation_reason(
    source: str,
    quote: Any,
    resume_pages: list[str] | None,
) -> str | None:
    """Compatibility wrapper for callers that need only a validation reason."""
    _validated_quote, reason, _page_corrected = _validate_quote_with_page_recovery(
        source, quote, resume_pages
    )
    return reason


def _quote_is_source_valid(source: str, quote: Any, resume_pages: list[str] | None) -> bool:
    """Boolean compatibility wrapper for full-source and physical-page validation."""
    return _quote_validation_reason(source, quote, resume_pages) is None


def _append_evidence_diagnostic(
    diagnostics: list[dict[str, Any]],
    *,
    category: str,
    evidence_kind: str,
    requirement: str,
    quote_index: int | None,
    reason_code: str,
    action: str,
) -> None:
    """Record only safe metadata; never copy resume excerpts into diagnostics."""
    if len(diagnostics) >= 250:
        return
    diagnostics.append({
        "category": category,
        "evidence_kind": evidence_kind,
        "requirement": (requirement or category)[:160],
        "quote_index": quote_index,
        "reason_code": reason_code,
        "action": action,
    })


def _filter_model_quotes(
    item: Any,
    *,
    source: str,
    resume_pages: list[str] | None,
    category: str,
    evidence_kind: str,
    requirement: str,
    diagnostics: list[dict[str, Any]],
) -> tuple[Any, int, int]:
    """Keep each independently verified quote and discard only unsupported citations."""
    original_quotes = list(getattr(item, "evidence", None) or [])
    valid_quotes = []
    for quote_index, quote in enumerate(original_quotes):
        validated_quote, reason, page_corrected = _validate_quote_with_page_recovery(
            source, quote, resume_pages
        )
        if reason is None:
            valid_quotes.append(validated_quote)
            if page_corrected:
                _append_evidence_diagnostic(
                    diagnostics,
                    category=category,
                    evidence_kind=evidence_kind,
                    requirement=requirement,
                    quote_index=quote_index,
                    reason_code="PDF_PAGE_CITATION_RECOVERED",
                    action="PAGE_CITATION_CORRECTED",
                )
        else:
            _append_evidence_diagnostic(
                diagnostics,
                category=category,
                evidence_kind=evidence_kind,
                requirement=requirement,
                quote_index=quote_index,
                reason_code=reason,
                action="QUOTE_DROPPED",
            )
    return item.model_copy(update={"evidence": valid_quotes}), len(original_quotes), len(valid_quotes)


def _sanitize_candidate_evidence(
    evidence: CandidateEvidence,
    *,
    source: str,
    resume_pages: list[str] | None,
    fit_assessment: JobFitAssessment | None,
    diagnostics: list[dict[str, Any]],
) -> tuple[CandidateEvidence, list[str]]:
    """Filter candidate-profile citations individually; only wholly unsupported scored fields fail closed."""
    invalid_categories: list[str] = []
    updates: dict[str, Any] = {}
    semantic_categories = {"skills", "projects", "certifications"}

    for category in ("skills", "experience", "education", "projects", "certifications", "location"):
        value = getattr(evidence, category)
        if value is None:
            continue

        total_original = 0
        total_valid = 0
        if isinstance(value, list):
            kept_items = []
            for item in value:
                label = (
                    getattr(item, "name", None)
                    or getattr(item, "title", None)
                    or category
                )
                clean_item, original_count, valid_count = _filter_model_quotes(
                    item,
                    source=source,
                    resume_pages=resume_pages,
                    category=category,
                    evidence_kind="candidate_evidence",
                    requirement=str(label),
                    diagnostics=diagnostics,
                )
                total_original += original_count
                total_valid += valid_count
                if valid_count:
                    kept_items.append(clean_item)
            updates[category] = kept_items
        else:
            label = (
                getattr(value, "location", None)
                or getattr(value, "qualification", None)
                or category
            )
            clean_value, original_count, valid_count = _filter_model_quotes(
                value,
                source=source,
                resume_pages=resume_pages,
                category=category,
                evidence_kind="candidate_evidence",
                requirement=str(label),
                diagnostics=diagnostics,
            )
            total_original += original_count
            total_valid += valid_count
            nested_updates: dict[str, Any] = {}
            for nested_name in ("positions", "records"):
                nested_items = getattr(value, nested_name, None)
                if nested_items is None:
                    continue
                kept_nested = []
                for nested_item in nested_items or []:
                    nested_label = (
                        getattr(nested_item, "role_title", None)
                        or getattr(nested_item, "qualification", None)
                        or f"{category} record"
                    )
                    clean_nested, nested_original, nested_valid = _filter_model_quotes(
                        nested_item,
                        source=source,
                        resume_pages=resume_pages,
                        category=category,
                        evidence_kind="candidate_evidence",
                        requirement=str(nested_label),
                        diagnostics=diagnostics,
                    )
                    total_original += nested_original
                    total_valid += nested_valid
                    if not nested_valid:
                        continue

                    if nested_name == "positions":
                        cited_text = " ".join(quote.text for quote in clean_nested.evidence)
                        cited_date_tokens = _date_tokens_in_text(cited_text)
                        date_updates = {}
                        for field, is_end in (("start_date", False), ("end_date", True)):
                            date_value = getattr(clean_nested, field, None)
                            parsed_date = _parse_experience_month(date_value, is_end=is_end)
                            if date_value and parsed_date is not None and parsed_date not in cited_date_tokens:
                                date_updates[field] = None
                                _append_evidence_diagnostic(
                                    diagnostics,
                                    category=category,
                                    evidence_kind="candidate_evidence",
                                    requirement=str(nested_label),
                                    quote_index=None,
                                    reason_code="ROLE_DATES_NOT_SUPPORTED_BY_CITATION",
                                    action="DATE_VALUE_CLEARED",
                                )
                        if date_updates:
                            clean_nested = clean_nested.model_copy(update=date_updates)
                    kept_nested.append(clean_nested)
                nested_updates[nested_name] = kept_nested

            updates[category] = clean_value.model_copy(update=nested_updates) if nested_updates else clean_value

        if total_original and not total_valid:
            # Semantic skill/project/certification scoring is based on the
            # separately validated job-fit assessments when that contract exists.
            # Legacy extraction-only payloads still fail closed.
            if category not in semantic_categories or fit_assessment is None:
                invalid_categories.append(category)
                updates[category] = None

    return evidence.model_copy(update=updates), invalid_categories


def _sanitize_job_fit_assessment(
    fit_assessment: JobFitAssessment | None,
    *,
    source: str,
    resume_pages: list[str] | None,
    candidate_evidence: CandidateEvidence,
    diagnostics: list[dict[str, Any]],
) -> JobFitAssessment | None:
    """Validate each positive semantic assessment independently, preserving supported peers."""
    if fit_assessment is None:
        return None

    linked_quotes = {
        "projects": [
            quote.text
            for item in (candidate_evidence.projects or [])
            for quote in item.evidence
        ],
        "certifications": [
            quote.text
            for item in (candidate_evidence.certifications or [])
            for quote in item.evidence
        ],
    }
    updated_lists: dict[str, Any] = {}
    for category in ("skills", "projects", "certifications"):
        updated_assessments = []
        for assessment in getattr(fit_assessment, category):
            if assessment.status not in {"MATCH", "PARTIAL"}:
                # Non-positive assessments must not carry model-supplied
                # candidate evidence. Their status is already the decision;
                # retaining citations here would expose unverified claims.
                for quote_index, _quote in enumerate(assessment.evidence):
                    _append_evidence_diagnostic(
                        diagnostics,
                        category=category,
                        evidence_kind="job_fit_assessment",
                        requirement=assessment.requirement,
                        quote_index=quote_index,
                        reason_code="UNEXPECTED_EVIDENCE_FOR_NON_POSITIVE_ASSESSMENT",
                        action="QUOTE_DROPPED",
                    )
                updated_assessments.append(
                    assessment.model_copy(update={"evidence": []})
                    if assessment.evidence else assessment
                )
                continue

            valid_quotes = []
            for quote_index, quote in enumerate(assessment.evidence):
                validated_quote, reason, page_corrected = _validate_quote_with_page_recovery(
                    source, quote, resume_pages
                )
                if reason is None and category in {"projects", "certifications"}:
                    supporting_field = "projects" if category == "projects" else "certifications"
                    matching_sources = linked_quotes[supporting_field]
                    if not any(
                        _source_contains_excerpt(_normalize_source(candidate_quote), quote.text)
                        for candidate_quote in matching_sources
                    ):
                        reason = (
                            "PROJECT_QUOTE_NOT_LINKED_TO_EXTRACTED_PROJECT"
                            if category == "projects"
                            else "CERTIFICATION_QUOTE_NOT_LINKED_TO_EXTRACTED_CREDENTIAL"
                        )
                if reason is None:
                    valid_quotes.append(validated_quote)
                    if page_corrected:
                        _append_evidence_diagnostic(
                            diagnostics,
                            category=category,
                            evidence_kind="job_fit_assessment",
                            requirement=assessment.requirement,
                            quote_index=quote_index,
                            reason_code="PDF_PAGE_CITATION_RECOVERED",
                            action="PAGE_CITATION_CORRECTED",
                        )
                else:
                    _append_evidence_diagnostic(
                        diagnostics,
                        category=category,
                        evidence_kind="job_fit_assessment",
                        requirement=assessment.requirement,
                        quote_index=quote_index,
                        reason_code=reason,
                        action="QUOTE_DROPPED",
                    )

            if valid_quotes:
                updated_assessments.append(
                    assessment.model_copy(update={"evidence": valid_quotes})
                )
            else:
                _append_evidence_diagnostic(
                    diagnostics,
                    category=category,
                    evidence_kind="job_fit_assessment",
                    requirement=assessment.requirement,
                    quote_index=None,
                    reason_code="NO_VALID_SOURCE_CITATION",
                    action="ASSESSMENT_DOWNGRADED",
                )
                rationale = (
                    assessment.rationale
                    + " The assessment was changed to INSUFFICIENT_EVIDENCE because none of its cited excerpts passed source and page verification."
                )[:1000]
                updated_assessments.append(
                    assessment.model_copy(update={
                        "status": "INSUFFICIENT_EVIDENCE",
                        "evidence": [],
                        "rationale": rationale,
                    })
                )
        updated_lists[category] = updated_assessments

    return fit_assessment.model_copy(update=updated_lists)


MONTH_NAME_PATTERN = (
    r"January|February|March|April|May|June|July|August|September|October|November|December|"
    r"Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec"
)
def _resume_lines_by_page(resume_text: str, resume_pages: list[str] | None) -> list[tuple[str, int | None]]:
    """Return non-empty source lines with stable 1-based PDF page numbers."""
    if resume_pages:
        values: list[tuple[str, int | None]] = []
        for page_number, page_text in enumerate(resume_pages, start=1):
            values.extend((line.strip(), page_number) for line in page_text.splitlines() if line.strip())
        return values
    return [(line.strip(), None) for line in resume_text.splitlines() if line.strip()]


def _is_section_heading(line: str) -> bool:
    normalized = re.sub(r"[^a-z0-9]+", " ", line.casefold()).strip()
    return normalized in {
        "education", "academic background", "academic qualifications",
        "experience", "work experience", "professional experience",
        "certifications", "certifications awards", "awards and certifications",
        "skills tools", "skills", "projects", "case studies", "additional works",
    }


def _section_slice(lines: list[tuple[str, int | None]], heading: str) -> list[tuple[str, int | None]]:
    normalized_heading = re.sub(r"[^a-z0-9]+", " ", heading.casefold()).strip()
    start = None
    for index, (line, _page) in enumerate(lines):
        normalized = re.sub(r"[^a-z0-9]+", " ", line.casefold()).strip()
        if normalized == normalized_heading:
            start = index + 1
            break
    if start is None:
        return []
    end = len(lines)
    for index in range(start, len(lines)):
        if _is_section_heading(lines[index][0]):
            end = index
            break
    return lines[start:end]


def _source_quote(
    line: str,
    page_number: int | None,
    section: str,
    resume_text: str,
    resume_pages: list[str] | None,
) -> EvidenceQuote | None:
    """Create an exact source quote only when it can be located in the source."""
    excerpt = line.strip()
    if len(excerpt) > 2000:
        return None
    if not excerpt or not _source_contains_excerpt(_normalize_source(resume_text), excerpt):
        return None
    if resume_pages and page_number is not None:
        if page_number < 1 or page_number > len(resume_pages):
            return None
        if not _source_contains_excerpt(_normalize_source(resume_pages[page_number - 1]), excerpt):
            return None
    return EvidenceQuote(source="Resume", text=excerpt, page=page_number, section=section)


def _recover_education(
    resume_text: str,
    resume_pages: list[str] | None,
    lines: list[tuple[str, int | None]],
) -> EducationEvidence | None:
    """Recover clearly stated degree lines when the model omits structured education."""
    section = _section_slice(lines, "education")
    if not section:
        section = _section_slice(lines, "academic background")
    if not section:
        return None

    records: list[EducationRecord] = []
    all_quotes: list[EvidenceQuote] = []
    ranked: list[tuple[int, str]] = []
    for index, (line, page_number) in enumerate(section):
        if re.search(r"\b(?:currently pursuing|pursuing|in progress|expected to graduate|expected graduation)\b", line, re.I):
            continue
        matches: list[tuple[int, str]] = []
        for rank, _label, pattern in EDUCATION_EVIDENCE_PATTERNS:
            match = re.search(pattern, line, re.IGNORECASE)
            if match:
                matches.append((rank, match.group(0).strip()))
        if not matches:
            continue
        # Prefer the most specific full degree phrase when multiple
        # patterns match the same source line (for example "Master" and
        # "Master of Computer Applications").
        rank, qualification = max(matches, key=lambda item: (item[0], len(item[1])))
        degree_quote = _source_quote(line, page_number, "Education", resume_text, resume_pages)
        if degree_quote is None:
            continue
        record_quotes = [degree_quote]
        institution = None
        graduation_year = None
        # Resume education layouts commonly put institution and completion
        # dates on the following line. Preserve it as evidence, not as a guess.
        if index + 1 < len(section):
            next_line, next_page = section[index + 1]
            if not _is_section_heading(next_line):
                institution_match = re.search(
                    r"\b(?:university|college|institute|school)\b",
                    next_line,
                    re.IGNORECASE,
                )
                if institution_match:
                    institution = next_line.split("•")[0].strip()
                    year_matches = re.findall(r"\b(?:19|20)\d{2}\b", next_line)
                    graduation_year = int(year_matches[-1]) if year_matches else None
                    institution_quote = _source_quote(
                        next_line, next_page, "Education", resume_text, resume_pages
                    )
                    if institution_quote is not None:
                        record_quotes.append(institution_quote)
        records.append(EducationRecord(
            qualification=qualification,
            institution=institution,
            graduation_year=graduation_year,
            evidence=record_quotes,
        ))
        ranked.append((rank, qualification))
        all_quotes.extend(record_quotes)

    if not records:
        return None
    highest = max(ranked, key=lambda item: item[0])[1]
    return EducationEvidence(
        qualification=highest,
        evidence=all_quotes,
        records=records,
    )


def _recover_experience(
    resume_text: str,
    resume_pages: list[str] | None,
    lines: list[tuple[str, int | None]],
) -> ExperienceEvidence | None:
    """Recover dated internship/employment entries from explicit resume lines."""
    section = _section_slice(lines, "experience")
    if not section:
        section = _section_slice(lines, "work experience")
    if not section:
        section = _section_slice(lines, "professional experience")
    if not section:
        return None

    records: list[ExperienceRecord] = []
    all_quotes: list[EvidenceQuote] = []
    for index, (line, page_number) in enumerate(section):
        date_match = re.search(
            rf"\b({MONTH_NAME_PATTERN})\.?\s+((?:19|20)\d{{2}})\s*[-–—]\s*"
            rf"({MONTH_NAME_PATTERN})\.?\s+((?:19|20)\d{{2}})\b",
            line,
            re.IGNORECASE,
        )
        if not date_match:
            continue
        title = line.split("•", 1)[0].split("·", 1)[0].strip()
        if not title:
            continue

        role_quote = _source_quote(line, page_number, "Experience", resume_text, resume_pages)
        if role_quote is None:
            continue
        evidence_quotes = [role_quote]

        company = None
        if index > 0:
            previous_line, previous_page = section[index - 1]
            if previous_line.isupper() and len(previous_line) <= 160:
                company = previous_line
                company_quote = _source_quote(
                    previous_line, previous_page, "Experience", resume_text, resume_pages
                )
                if company_quote is not None:
                    evidence_quotes.append(company_quote)

        summary_lines: list[str] = []
        for next_index in range(index + 1, min(index + 5, len(section))):
            candidate_line, candidate_page = section[next_index]
            if re.search(
                rf"\b({MONTH_NAME_PATTERN})\.?\s+((?:19|20)\d{{2}})\s*[-–—]\s*"
                rf"({MONTH_NAME_PATTERN})\.?\s+((?:19|20)\d{{2}})\b",
                candidate_line,
                re.IGNORECASE,
            ):
                break
            if _is_section_heading(candidate_line) or (
                candidate_line.isupper() and len(candidate_line) <= 160
            ):
                break
            quote = _source_quote(
                candidate_line, candidate_page, "Experience", resume_text, resume_pages
            )
            if quote is None:
                continue
            evidence_quotes.append(quote)
            summary_lines.append(candidate_line.lstrip("•▪*- ").strip())

        lower_title = title.casefold()
        if re.search(r"\bintern(?:ship)?\b", lower_title):
            experience_type = "internship"
        elif re.search(r"\bapprentice(?:ship)?\b", lower_title):
            experience_type = "apprenticeship"
        elif re.search(r"\btrainee\b", lower_title):
            experience_type = "trainee"
        else:
            experience_type = "unknown"

        records.append(ExperienceRecord(
            role_title=title[:160],
            experience_type=experience_type,
            company=company,
            start_date=f"{date_match.group(1)} {date_match.group(2)}",
            end_date=f"{date_match.group(3)} {date_match.group(4)}",
            summary=" ".join(summary_lines)[:1500],
            evidence=evidence_quotes,
        ))
        all_quotes.extend(evidence_quotes)

    if not records:
        return None
    return ExperienceEvidence(evidence=all_quotes, positions=records)


def _recover_missing_resume_sections(
    evidence: CandidateEvidence,
    invalid_categories: list[str],
    resume_text: str,
    resume_pages: list[str] | None,
) -> tuple[CandidateEvidence, list[str]]:
    """Recover only explicit degree and dated-role lines; never infer missing facts."""
    lines = _resume_lines_by_page(resume_text, resume_pages)
    invalid = set(invalid_categories)

    if evidence.education is None or "education" in invalid or not evidence.education.records:
        recovered_education = _recover_education(resume_text, resume_pages, lines)
        if recovered_education is not None:
            evidence.education = recovered_education
            invalid.discard("education")

    if evidence.experience is None or "experience" in invalid or not evidence.experience.positions:
        recovered_experience = _recover_experience(resume_text, resume_pages, lines)
        if recovered_experience is not None:
            evidence.experience = recovered_experience
            invalid.discard("experience")

    return evidence, [name for name in invalid_categories if name in invalid]


def parse_evidence_response(
    response_text: str,
    resume_text: str,
    jd_text: str | None = None,
    resume_pages: list[str] | None = None,
) -> dict[str, Any]:
    """Validate candidate evidence against the full resume and any cited PDF page."""
    del jd_text  # The job criteria come from the saved HR configuration, not Gemini.
    data = _decode_json(response_text)
    expected = {"candidate_evidence", "job_fit_assessment"}
    legacy_expected = {"candidate_evidence"}
    if frozenset(data) not in {frozenset(expected), frozenset(legacy_expected)}:
        raise ValueError(
            "Gemini must return candidate_evidence and job_fit_assessment only; numeric scoring and HR decisions are generated by Python."
        )
    categories = {"skills", "experience", "education", "projects", "certifications", "location"}
    if not isinstance(data["candidate_evidence"], dict) or set(data["candidate_evidence"]) != categories:
        raise ValueError("Gemini must explicitly return all six candidate evidence categories.")
    evidence = CandidateEvidence.model_validate(data["candidate_evidence"])
    fit_assessment = (
        JobFitAssessment.model_validate(data["job_fit_assessment"])
        if "job_fit_assessment" in data and data["job_fit_assessment"] is not None
        else None
    )
    source = _normalize_source(resume_text)
    diagnostics: list[dict[str, Any]] = []

    invalid_categories: list[str] = []
    semantic_categories = {"skills", "projects", "certifications"}
    evidence_data = evidence.model_dump()

    for category in ("skills", "experience", "education", "projects", "certifications", "location"):
        value = getattr(evidence, category)
        if value is None:
            continue
        items = value if isinstance(value, list) else [value]

        # Semantic categories are assessed requirement by requirement below.
        # Remove unsupported profile records without discarding other valid
        # records in the same category.
        if category in semantic_categories and fit_assessment is not None:
            sanitized_items = []
            for item in items:
                valid_quotes = [
                    quote for quote in item.evidence
                    if _quote_is_source_valid(source, quote, resume_pages)
                ]
                if valid_quotes:
                    item_data = item.model_dump()
                    item_data["evidence"] = [quote.model_dump() for quote in valid_quotes]
                    sanitized_items.append(item_data)
            evidence_data[category] = sanitized_items
            continue

        # Structured categories are scored as a whole. Legacy semantic
        # responses without job-fit assessments also remain fail-closed.
        quotes = []
        for item in items:
            quotes.extend(item.evidence)
            for nested_name in ("positions", "records"):
                for nested_item in getattr(item, nested_name, []) or []:
                    quotes.extend(nested_item.evidence)
        if any(not _quote_is_source_valid(source, quote, resume_pages) for quote in quotes):
            invalid_categories.append(category)

    evidence = CandidateEvidence.model_validate(evidence_data)

    if fit_assessment is not None:
        project_source_quotes = [
            _normalize_source(quote.text)
            for item in (evidence.projects or [])
            for quote in item.evidence
        ]
        certification_source_quotes = [
            _normalize_source(quote.text)
            for item in (evidence.certifications or [])
            for quote in item.evidence
        ]
        fit_data = fit_assessment.model_dump()

        for category in ("skills", "projects", "certifications"):
            sanitized_assessments = []
            source_quotes = (
                project_source_quotes if category == "projects"
                else certification_source_quotes if category == "certifications"
                else []
            )
            for assessment in getattr(fit_assessment, category):
                assessment_data = assessment.model_dump()
                if assessment.status in {"MATCH", "PARTIAL"}:
                    invalid_reason = None
                    if not assessment.evidence:
                        invalid_reason = "No supporting resume excerpt was supplied."
                    elif any(
                        not _quote_is_source_valid(source, quote, resume_pages)
                        for quote in assessment.evidence
                    ):
                        invalid_reason = "At least one supporting excerpt could not be verified against the original resume."
                    elif category in {"projects", "certifications"} and any(
                        not any(
                            _source_contains_excerpt(profile_quote, quote.text)
                            for profile_quote in source_quotes
                        )
                        for quote in assessment.evidence
                    ):
                        invalid_reason = (
                            "The supporting excerpt could not be linked to a source-verified "
                            + ("project record." if category == "projects" else "certification record.")
                        )

                    if invalid_reason:
                        # A bad citation makes only this requirement unresolved.
                        # No unsupported excerpt is retained or given match credit.
                        assessment_data["status"] = "INSUFFICIENT_EVIDENCE"
                        assessment_data["evidence"] = []
                        assessment_data["rationale"] = (
                            assessment.rationale.rstrip()
                            + " "
                            + invalid_reason
                            + " HR verification is required; no match credit was assigned."
                        )[:1000]
                sanitized_assessments.append(assessment_data)

            fit_data[category] = sanitized_assessments

        fit_assessment = JobFitAssessment.model_validate(fit_data)

    if evidence.experience and "experience" not in invalid_categories:
        if any(
            not experience_position_dates_are_evidence_backed(position)
            for position in evidence.experience.positions
        ):
            invalid_categories.append("experience")

    # Do not retain unsupported structured evidence. Semantic categories with
    # Gemini fit assessments are handled per requirement above; other invalid
    # categories remain explicitly review-only.
    if invalid_categories:
        sanitized = evidence.model_dump()
        for category in invalid_categories:
            sanitized[category] = None
        evidence = CandidateEvidence.model_validate(sanitized)
        if fit_assessment is not None:
            fit_data = fit_assessment.model_dump()
            for category in invalid_categories:
                if category in semantic_categories:
                    fit_data[category] = []
            fit_assessment = JobFitAssessment.model_validate(fit_data)
    # Deterministic source-text recovery is limited to clear education and
    # month-dated experience lines. It cannot invent skills, certifications,
    # projects, role fit, or numeric scores.
    evidence, invalid_categories = _recover_missing_resume_sections(
        evidence,
        invalid_categories,
        resume_text,
        resume_pages,
    )

    return {
        "candidate_evidence": evidence,
        "job_fit_assessment": fit_assessment,
        "invalid_categories": invalid_categories,
        "evidence_validation_diagnostics": diagnostics,
    }


def calculate_ats_score(
    criteria: ATSJobCriteria | dict[str, Any],
    evidence: CandidateEvidence | dict[str, Any],
    weights: ATSWeights | dict[str, Any] | None = None,
    thresholds: ATSThresholds | dict[str, Any] | None = None,
    invalid_categories: list[str] | tuple[str, ...] | set[str] | None = None,
    candidate_work_preferences: CandidateWorkPreferences | dict[str, Any] | None = None,
    job_fit_assessment: JobFitAssessment | dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Use the API's canonical scoring function for Lambda and backend results."""
    return _calculate_ats_score(
        ATSJobCriteria.model_validate(criteria),
        CandidateEvidence.model_validate(evidence),
        ATSWeights.model_validate(weights) if weights is not None else None,
        ATSThresholds.model_validate(thresholds) if thresholds is not None else None,
        invalid_categories=invalid_categories,
        candidate_work_preferences=(
            CandidateWorkPreferences.model_validate(candidate_work_preferences)
            if candidate_work_preferences is not None
            else None
        ),
        job_fit_assessment=(
            JobFitAssessment.model_validate(job_fit_assessment)
            if job_fit_assessment is not None
            else None
        ),
    )


__all__ = [
    "SCORING_VERSION",
    "build_result_identity",
    "calculate_ats_score",
    "configuration_fingerprint",
    "parse_evidence_response",
    "validate_criteria_against_jd",
]
