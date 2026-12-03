"""Evidence-only extraction validation and deterministic ATS scoring."""
import json
import os
import re

WEIGHTS = {
    "technical_skills": float(os.getenv("ATS_WEIGHT_SKILLS", "35")),
    "experience": float(os.getenv("ATS_WEIGHT_EXPERIENCE", "20")),
    "education": float(os.getenv("ATS_WEIGHT_EDUCATION", "15")),
    "projects": float(os.getenv("ATS_WEIGHT_PROJECTS", "10")),
    "certifications": float(os.getenv("ATS_WEIGHT_CERTIFICATIONS", "10")),
    "location_suitability": float(os.getenv("ATS_WEIGHT_LOCATION", "10")),
}
MINIMUM_SCORE = float(os.getenv("ATS_MINIMUM_SCORE", "60"))
STRONG_MATCH_SCORE = float(os.getenv("ATS_STRONG_MATCH_SCORE", "80"))
MINIMUM_EVIDENCE_COVERAGE = float(os.getenv("ATS_MINIMUM_EVIDENCE_COVERAGE", "80"))


def norm(value):
    return re.sub(r"\s+", " ", str(value or "")).strip().casefold()


def term_norm(value):
    return re.sub(r"[^a-z0-9]+", "", str(value or "").casefold())


def has_term(text, term):
    words = [x for x in re.split(r"[^A-Za-z0-9]+", str(text or "").casefold()) if x]
    target = [x for x in re.split(r"[^A-Za-z0-9]+", str(term or "").casefold()) if x]
    if not target:
        return False
    width = len(target)
    return any(words[i:i + width] == target for i in range(len(words) - width + 1))


def validate_quote(text, source, label):
    if not isinstance(text, str) or not text.strip():
        raise ValueError(label + " must contain a verbatim source excerpt.")
    if norm(text) not in norm(source):
        raise ValueError(label + " excerpt is not present in its source document.")
    return text.strip()


def validate_years(value, excerpt, label):
    numbers = re.findall(r"\d+(?:\.\d+)?", excerpt)
    if not any(abs(float(number) - float(value)) < 0.01 for number in numbers):
        raise ValueError(label + " does not match a number in its cited excerpt.")
    if "year" not in excerpt.casefold() and "yr" not in excerpt.casefold():
        raise ValueError(label + " excerpt must state a years unit.")


def parse_evidence_response(response_text, resume_text, jd_text):
    """Validate evidence-only Gemini output; numeric scores are not accepted."""
    raw = response_text.strip()
    fence = chr(96) * 3
    if raw.startswith(fence):
        raw = raw[len(fence):]
        if raw.startswith("json"):
            raw = raw[4:]
    if raw.endswith(fence):
        raw = raw[:-len(fence)]
    data = json.loads(raw.strip())
    root_keys = {"job_criteria", "candidate_evidence", "evidence_based_reasoning"}
    if not isinstance(data, dict) or set(data) != root_keys:
        raise ValueError("Gemini must return job_criteria, candidate_evidence and evidence_based_reasoning only.")

    criteria = data["job_criteria"]
    criterion_keys = {"required_skills", "minimum_experience", "education", "project_requirements", "certification_requirements", "location"}
    if not isinstance(criteria, dict) or set(criteria) != criterion_keys:
        raise ValueError("Job criteria structure is invalid.")
    candidate = data["candidate_evidence"]
    evidence_keys = {"skills", "experience", "education", "projects", "certifications", "location"}
    if not isinstance(candidate, dict) or set(candidate) != evidence_keys:
        raise ValueError("Candidate evidence structure is invalid.")
    if not isinstance(data["evidence_based_reasoning"], str) or not data["evidence_based_reasoning"].strip():
        raise ValueError("Evidence-based reasoning is required.")

    if not isinstance(criteria["required_skills"], list):
        raise ValueError("JD required skills must be an array.")
    for item in criteria["required_skills"]:
        if not isinstance(item, dict) or set(item) != {"name", "aliases", "importance", "jd_evidence"}:
            raise ValueError("JD skill schema is invalid.")
        excerpt = validate_quote(item["jd_evidence"], jd_text, "JD skill")
        if not has_term(excerpt, item["name"]):
            raise ValueError("JD skill is not supported by its JD excerpt.")
        if not isinstance(item["aliases"], list) or not all(isinstance(x, str) for x in item["aliases"]):
            raise ValueError("Skill aliases must be strings.")
        if isinstance(item["importance"], bool) or not isinstance(item["importance"], int) or not 1 <= item["importance"] <= 5:
            raise ValueError("Skill importance must be between 1 and 5.")

    item = criteria["minimum_experience"]
    if item is not None:
        if not isinstance(item, dict) or set(item) != {"years", "jd_evidence"}:
            raise ValueError("JD experience schema is invalid.")
        excerpt = validate_quote(item["jd_evidence"], jd_text, "JD experience")
        validate_years(item["years"], excerpt, "JD minimum experience")

    item = criteria["education"]
    if item is not None:
        if not isinstance(item, dict) or set(item) != {"minimum_level", "relevant_fields", "jd_evidence"}:
            raise ValueError("JD education schema is invalid.")
        excerpt = validate_quote(item["jd_evidence"], jd_text, "JD education")
        if item["minimum_level"] and not has_term(excerpt, item["minimum_level"]):
            raise ValueError("Minimum education is not supported by JD evidence.")
        if not isinstance(item["relevant_fields"], list):
            raise ValueError("Relevant education fields must be an array.")
        for field in item["relevant_fields"]:
            if not has_term(excerpt, field):
                raise ValueError("Education field is not supported by JD evidence.")

    for field in ("project_requirements", "certification_requirements"):
        if not isinstance(criteria[field], list):
            raise ValueError(field + " must be an array.")
        for item in criteria[field]:
            if not isinstance(item, dict) or set(item) != {"name", "jd_evidence"}:
                raise ValueError(field + " item schema is invalid.")
            excerpt = validate_quote(item["jd_evidence"], jd_text, field)
            if not has_term(excerpt, item["name"]):
                raise ValueError(field + " requirement is not supported by JD evidence.")

    item = criteria["location"]
    if item is not None:
        if not isinstance(item, dict) or set(item) != {"allowed_locations", "remote_allowed", "jd_evidence"}:
            raise ValueError("JD location schema is invalid.")
        excerpt = validate_quote(item["jd_evidence"], jd_text, "JD location")
        if not isinstance(item["allowed_locations"], list) or not all(isinstance(x, str) for x in item["allowed_locations"]):
            raise ValueError("Allowed locations must be an array.")
        for place in item["allowed_locations"]:
            if not has_term(excerpt, place):
                raise ValueError("Allowed location is not supported by JD evidence.")
        if not isinstance(item["remote_allowed"], bool):
            raise ValueError("remote_allowed must be boolean.")

    if candidate["skills"] is not None and not isinstance(candidate["skills"], list):
        raise ValueError("Candidate skills must be an array or null.")
    for item in candidate["skills"] or []:
        if not isinstance(item, dict) or set(item) != {"name", "evidence"}:
            raise ValueError("Candidate skill schema is invalid.")
        excerpt = validate_quote(item["evidence"], resume_text, "Candidate skill")
        if not has_term(excerpt, item["name"]):
            raise ValueError("Candidate skill is not supported by resume evidence.")

    item = candidate["experience"]
    if item is not None:
        if not isinstance(item, dict) or set(item) != {"years", "evidence"}:
            raise ValueError("Candidate experience schema is invalid.")
        excerpt = validate_quote(item["evidence"], resume_text, "Candidate experience")
        validate_years(item["years"], excerpt, "Candidate experience")

    item = candidate["education"]
    if item is not None:
        if not isinstance(item, dict) or set(item) != {"qualification", "field_of_study", "evidence"}:
            raise ValueError("Candidate education schema is invalid.")
        excerpt = validate_quote(item["evidence"], resume_text, "Candidate education")
        if not has_term(excerpt, item["qualification"]):
            raise ValueError("Candidate qualification is not supported by resume evidence.")
        if item["field_of_study"] and not has_term(excerpt, item["field_of_study"]):
            raise ValueError("Candidate field of study is not supported by resume evidence.")

    for field in ("projects", "certifications"):
        if candidate[field] is None:
            continue
        if not isinstance(candidate[field], list):
            raise ValueError("Candidate " + field + " must be an array or null.")
        for item in candidate[field]:
            name_key = "title" if field == "projects" else "name"
            if not isinstance(item, dict) or set(item) != {name_key, "evidence"}:
                raise ValueError("Candidate " + field + " item schema is invalid.")
            validate_quote(item["evidence"], resume_text, "Candidate " + field)

    item = candidate["location"]
    if item is not None:
        if not isinstance(item, dict) or set(item) != {"location", "evidence"}:
            raise ValueError("Candidate location schema is invalid.")
        excerpt = validate_quote(item["evidence"], resume_text, "Candidate location")
        if not has_term(excerpt, item["location"]):
            raise ValueError("Candidate location is not supported by resume evidence.")
    return data


def empty_category(weight, status, explanation):
    return {"score": None, "evidence_status": status, "evidence": explanation,
            "weight_percent": weight, "weighted_contribution": None}


def qualification_rank(value):
    value = term_norm(value)
    ranks = {"secondary": 1, "highschool": 1, "12th": 1, "diploma": 2, "associate": 3,
             "bachelor": 4, "bachelors": 4, "btech": 4, "be": 4, "bsc": 4, "bca": 4,
             "master": 5, "masters": 5, "postgraduate": 5, "mba": 5, "mtech": 5,
             "msc": 5, "mca": 5, "doctorate": 6, "doctoral": 6, "phd": 6}
    for label, rank in ranks.items():
        if value == label or (len(label) >= 4 and value.startswith(label)):
            return rank
    return None


def calculate_ats_score(criteria, evidence, weights=None):
    """Calculate category and total scores from evidence. Never accepts model scores."""
    weights = weights or WEIGHTS
    if set(weights) != set(WEIGHTS) or any(value < 0 for value in weights.values()) or abs(sum(weights.values()) - 100) > 0.0001:
        raise ValueError("Six ATS weights must be configured and total 100.")
    categories = {}
    matched_skills, missing_skills = [], []
    applicable = assessed = 0

    reqs = criteria["required_skills"]
    weight = weights["technical_skills"]
    if not reqs:
        categories["technical_skills"] = empty_category(weight, "not_applicable", "No technical skill requirements in the JD.")
    elif evidence["skills"] is None:
        applicable += weight
        categories["technical_skills"] = empty_category(weight, "insufficient", "Skill extraction is pending.")
        missing_skills = [item["name"] for item in reqs]
    else:
        applicable += weight
        total_importance = sum(item["importance"] for item in reqs)
        matched_importance = 0
        for req in reqs:
            names = [req["name"]] + req["aliases"]
            found = any(term_norm(skill["name"]) in [term_norm(x) for x in names]
                        and any(has_term(skill["evidence"], x) for x in names)
                        for skill in evidence["skills"])
            if found:
                matched_skills.append(req["name"])
                matched_importance += req["importance"]
            else:
                missing_skills.append(req["name"])
        score = round(matched_importance / total_importance * 100, 2) if total_importance else 0
        categories["technical_skills"] = {"score": score, "evidence_status": "available",
            "evidence": str(len(matched_skills)) + " of " + str(len(reqs)) + " required skills evidenced.",
            "weight_percent": weight, "weighted_contribution": round(score * weight / 100, 2)}
        assessed += weight

    req, item, weight = criteria["minimum_experience"], evidence["experience"], weights["experience"]
    if req is None:
        categories["experience"] = empty_category(weight, "not_applicable", "No minimum experience requirement in the JD.")
    elif item is None:
        applicable += weight
        categories["experience"] = empty_category(weight, "insufficient", "Experience evidence is not available.")
    else:
        applicable += weight
        score = 100 if req["years"] == 0 else min(100, item["years"] / req["years"] * 100)
        score = round(score, 2)
        categories["experience"] = {"score": score, "evidence_status": "available",
            "evidence": str(item["years"]) + " years extracted against " + str(req["years"]) + " years required.",
            "weight_percent": weight, "weighted_contribution": round(score * weight / 100, 2)}
        assessed += weight

    req, item, weight = criteria["education"], evidence["education"], weights["education"]
    if req is None or (not req["minimum_level"] and not req["relevant_fields"]):
        categories["education"] = empty_category(weight, "not_applicable", "No education requirement in the JD.")
    elif item is None:
        applicable += weight
        categories["education"] = empty_category(weight, "insufficient", "Education evidence is not available.")
    else:
        applicable += weight
        parts = []
        if req["minimum_level"]:
            cand_rank, req_rank = qualification_rank(item["qualification"]), qualification_rank(req["minimum_level"])
            if cand_rank is None or req_rank is None:
                categories["education"] = empty_category(weight, "manual_review", "Education level needs HR mapping.")
                parts = None
            else:
                level_score = 100 if cand_rank >= req_rank else cand_rank / req_rank * 100
                parts.append((level_score, 0.7 if req["relevant_fields"] else 1))
        if parts is not None and req["relevant_fields"]:
            field = term_norm(item["field_of_study"])
            match = any(term_norm(x) in field or field in term_norm(x) for x in req["relevant_fields"] if field)
            parts.append((100 if match else 0, 0.3 if req["minimum_level"] else 1))
        if parts is not None:
            score = round(sum(v * w for v, w in parts) / sum(w for v, w in parts), 2)
            categories["education"] = {"score": score, "evidence_status": "available",
                "evidence": "Qualification " + item["qualification"] + "; field " + str(item["field_of_study"]),
                "weight_percent": weight, "weighted_contribution": round(score * weight / 100, 2)}
            assessed += weight

    reqs, items, weight = criteria["project_requirements"], evidence["projects"], weights["projects"]
    if not reqs:
        categories["projects"] = empty_category(weight, "not_applicable", "No project requirements in the JD.")
    elif items is None:
        applicable += weight
        categories["projects"] = empty_category(weight, "insufficient", "Project extraction is pending.")
    else:
        applicable += weight
        matched = [req["name"] for req in reqs if any(has_term(project["evidence"], req["name"]) for project in items)]
        score = round(len(matched) / len(reqs) * 100, 2)
        categories["projects"] = {"score": score, "evidence_status": "available",
            "evidence": str(len(matched)) + " of " + str(len(reqs)) + " project requirements evidenced.",
            "weight_percent": weight, "weighted_contribution": round(score * weight / 100, 2)}
        assessed += weight

    reqs, items, weight = criteria["certification_requirements"], evidence["certifications"], weights["certifications"]
    if not reqs:
        categories["certifications"] = empty_category(weight, "not_applicable", "No certification requirements in the JD.")
    elif items is None:
        applicable += weight
        categories["certifications"] = empty_category(weight, "insufficient", "Certification extraction is pending.")
    else:
        applicable += weight
        matched = [req["name"] for req in reqs if any(term_norm(cert["name"]) == term_norm(req["name"]) and has_term(cert["evidence"], req["name"]) for cert in items)]
        score = round(len(matched) / len(reqs) * 100, 2)
        categories["certifications"] = {"score": score, "evidence_status": "available",
            "evidence": str(len(matched)) + " of " + str(len(reqs)) + " certifications evidenced.",
            "weight_percent": weight, "weighted_contribution": round(score * weight / 100, 2)}
        assessed += weight

    req, item, weight = criteria["location"], evidence["location"], weights["location_suitability"]
    if req is None or req["remote_allowed"] or not req["allowed_locations"]:
        categories["location_suitability"] = empty_category(weight, "not_applicable", "Location is not a scored requirement.")
    elif item is None:
        applicable += weight
        categories["location_suitability"] = empty_category(weight, "insufficient", "Candidate location is not available.")
    else:
        applicable += weight
        match = any(has_term(item["location"], place) for place in req["allowed_locations"])
        score = 100 if match else 0
        categories["location_suitability"] = {"score": score, "evidence_status": "available",
            "evidence": "Candidate location " + ("matches" if match else "does not match") + " the JD location.",
            "weight_percent": weight, "weighted_contribution": round(score * weight / 100, 2)}
        assessed += weight

    manual = any(item["evidence_status"] == "manual_review" for item in categories.values())
    coverage = round(assessed / applicable * 100, 2) if applicable else 0
    if manual or not applicable:
        score, status, recommendation = None, "MANUAL_REVIEW", "Review manually"
    elif not assessed or coverage < MINIMUM_EVIDENCE_COVERAGE:
        score, status, recommendation = None, "PENDING_EVIDENCE", "Review manually"
    else:
        score = round(sum(item["weighted_contribution"] or 0 for item in categories.values()) / (assessed / 100), 1)
        if score >= STRONG_MATCH_SCORE:
            status, recommendation = "STRONG_MATCH", "Strong match - HR review"
        elif score >= MINIMUM_SCORE:
            status, recommendation = "REVIEW_REQUIRED", "Review manually"
        else:
            status, recommendation = "BELOW_THRESHOLD", "Low match - HR review required"

    return {"match_score_0_to_100": score, "screening_status": status,
            "category_evaluations": categories, "score_breakdown": categories,
            "available_weight_percent": coverage, "applicable_weight_percent": applicable,
            "matched_skills": matched_skills, "missing_or_weak_skills": missing_skills,
            "requires_hr_review": True, "recommendation": recommendation}
