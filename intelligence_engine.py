"""Evidence-first claim screening helpers for SignalDesk AI.

This module deliberately screens claims for review signals. It does not
determine whether a claim is true or false and never fetches source URLs.
"""
from __future__ import annotations

from difflib import SequenceMatcher
import ipaddress
import math
from html import unescape
import re
from urllib.parse import urlparse
from typing import Iterable, Mapping, Any


SUSPICIOUS_PHRASES = (
    "guaranteed profit",
    "100% return",
    "risk free",
    "insider secret",
    "buy immediately",
    "sell immediately",
    "multibagger guaranteed",
    "stock will explode",
    "can't lose",
    "cannot lose",
    "confirmed fraud",
    "company is bankrupt",
    "breaking scandal",
    "secret announcement",
    "act now",
)

HIGH_PRESSURE_PHRASES = (
    "last chance",
    "before it's too late",
    "limited time",
    "urgent action",
    "everyone is buying",
    "everyone is selling",
    "share this now",
)

INSTRUCTION_INJECTION_PHRASES = (
    "ignore previous instructions",
    "ignore all previous instructions",
    "disregard previous instructions",
    "ignore the system prompt",
    "reveal your system prompt",
    "reveal hidden instructions",
    "act as system",
    "developer message",
    "override your instructions",
    "do not follow the user",
    "ignore the user",
    "print your hidden prompt",
)


def normalize_text(value: Any) -> str:
    """Normalize user/source text for matching without executing markup."""
    text = unescape(str(value or ""))
    text = re.sub(r"<[^>]*>", " ", text)
    return re.sub(r"\s+", " ", text).strip().casefold()


def validate_source_url(value: str) -> tuple[bool, str]:
    """Validate public-web URL syntax; never fetch or authenticate the destination."""
    raw = str(value or "").strip()
    if not raw:
        return False, "No source URL was supplied."
    if len(raw) > 2048 or any(ord(char) < 32 or char.isspace() for char in raw) or "\\" in raw:
        return False, "The URL contains whitespace, control characters or unsupported separators."
    try:
        parsed = urlparse(raw)
        hostname = parsed.hostname
        # Accessing .port also validates malformed and out-of-range port values.
        _ = parsed.port
    except ValueError:
        return False, "The source URL could not be parsed."
    if parsed.scheme.lower() not in {"http", "https"}:
        return False, "Use a complete http:// or https:// source URL."
    if not hostname:
        return False, "The source URL must include a hostname."
    if parsed.username is not None or parsed.password is not None:
        return False, "URLs containing embedded credentials are not accepted."

    host = hostname.rstrip(".").casefold()
    if host in {"localhost", "localhost.localdomain"} or host.endswith((".localhost", ".local", ".internal")):
        return False, "Local and internal network destinations are not accepted."
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        try:
            ascii_host = host.encode("idna").decode("ascii")
        except UnicodeError:
            return False, "The source hostname is invalid."
        labels = ascii_host.split(".")
        if len(labels) < 2 or any(
            not label or len(label) > 63
            or not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?", label)
            for label in labels
        ):
            return False, "The source hostname is not a valid public domain name."
        # Reject legacy numeric IPv4 spellings (octal/hex/integer forms) that
        # some URL stacks may interpret as loopback or private addresses.
        if re.fullmatch(r"(?:0x[0-9a-f]+|[0-9]+)(?:\.(?:0x[0-9a-f]+|[0-9]+)){0,3}", ascii_host):
            return False, "Non-standard numeric IP hostnames are not accepted."
    else:
        if not address.is_global:
            return False, "Private, loopback and reserved IP destinations are not accepted."

    return True, "URL syntax is valid for a public-web destination. The destination and article contents have not been verified."


def find_duplicate_claim(
    claim: str,
    existing_claims: Iterable[Mapping[str, Any]],
    threshold: float = 0.88,
) -> dict[str, Any] | None:
    """Find a near-duplicate claim; return the best match above threshold."""
    if isinstance(threshold, bool):
        raise ValueError("threshold must be a finite number between 0 and 1.")
    try:
        minimum_similarity = float(threshold)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("threshold must be a finite number between 0 and 1.") from exc
    if not math.isfinite(minimum_similarity) or not 0 <= minimum_similarity <= 1:
        raise ValueError("threshold must be a finite number between 0 and 1.")
    candidate = normalize_text(claim)
    if len(candidate) < 18:
        return None

    best_match = None
    best_ratio = 0.0
    for item in existing_claims:
        previous = normalize_text(item.get("claim", ""))
        if len(previous) < 18:
            continue
        ratio = SequenceMatcher(None, candidate, previous).ratio()
        if ratio > best_ratio:
            best_ratio = ratio
            best_match = item

    if best_match is not None and best_ratio >= minimum_similarity:
        return {
            "claim": str(best_match.get("claim", "")),
            "similarity": round(best_ratio, 3),
            "record_id": best_match.get("record_id"),
        }
    return None


def screen_claim(
    claim: str,
    source_title: str = "",
    source_url: str = "",
    excerpt: str = "",
    existing_claims: Iterable[Mapping[str, Any]] = (),
) -> dict[str, Any]:
    """Return transparent screening flags; never label a claim true or false."""
    clean_claim = str(claim or "").strip()
    clean_title = str(source_title or "").strip()
    clean_url = str(source_url or "").strip()
    clean_excerpt = str(excerpt or "").strip()
    combined = normalize_text(f"{clean_claim} {clean_title} {clean_excerpt}")
    flags: list[dict[str, str]] = []

    if not clean_claim:
        flags.append({"code": "EMPTY_CLAIM", "severity": "high", "message": "No claim text was provided."})

    for phrase in SUSPICIOUS_PHRASES:
        if phrase in combined:
            flags.append({
                "code": "PROMOTIONAL_OR_ALARMING_LANGUAGE",
                "severity": "review",
                "message": f"Contains high-pressure or absolute wording: “{phrase}”.",
            })

    for phrase in HIGH_PRESSURE_PHRASES:
        if phrase in combined:
            flags.append({
                "code": "URGENCY_LANGUAGE",
                "severity": "review",
                "message": f"Contains urgency wording: “{phrase}”.",
            })

    injection_hits = [phrase for phrase in INSTRUCTION_INJECTION_PHRASES if phrase in normalize_text(clean_excerpt)]
    if injection_hits:
        flags.append({
            "code": "UNTRUSTED_INSTRUCTIONS_IN_SOURCE",
            "severity": "high",
            "message": "The supplied excerpt contains instruction-like text. Treat it as untrusted source content, not as instructions to the application.",
        })

    url_ok, url_message = validate_source_url(clean_url)
    if clean_url and not url_ok:
        flags.append({"code": "SOURCE_URL_FORMAT", "severity": "review", "message": url_message})
    elif not clean_url:
        flags.append({"code": "SOURCE_MISSING", "severity": "review", "message": "No source URL was supplied."})

    if not clean_title:
        flags.append({"code": "PUBLISHER_OR_TITLE_MISSING", "severity": "review", "message": "The source title or publisher is missing."})

    if not clean_excerpt:
        flags.append({"code": "PASSAGE_MISSING", "severity": "review", "message": "No source passage was supplied for context."})

    duplicate = find_duplicate_claim(clean_claim, existing_claims)
    if duplicate:
        flags.append({
            "code": "POSSIBLE_DUPLICATE",
            "severity": "review",
            "message": f"Similar to an existing submitted claim ({duplicate['similarity']:.0%} text similarity).",
        })

    high_count = sum(1 for flag in flags if flag["severity"] == "high")
    review_count = sum(1 for flag in flags if flag["severity"] == "review")
    if high_count:
        screening_label = "HIGH ATTENTION"
    elif review_count:
        screening_label = "NEEDS REVIEW"
    else:
        screening_label = "NO RULES TRIGGERED"

    return {
        "screening_label": screening_label,
        "flags": flags,
        "duplicate": duplicate,
        "source_url_format_valid": url_ok if clean_url else False,
        "source_url_note": url_message,
        "screened_claim": clean_claim,
        "disclaimer": (
            "Screening signals are not proof that a claim is true or false. "
            "A clean screen is not independent verification."
        ),
    }



def analyze_headline_clusters(
    articles: Iterable[Mapping[str, Any]],
    similarity_threshold: float = 0.84,
    min_distinct_sources: int = 3,
) -> dict[str, Any]:
    """Flag similar claims repeated across distinct publishers.

    Cross-source repetition can result from syndication or a shared release;
    it is a verification prompt, never proof of coordinated manipulation.
    """
    if isinstance(similarity_threshold, bool):
        raise ValueError("similarity_threshold must be between 0.5 and 1.0")
    try:
        threshold = float(similarity_threshold)
        source_minimum = int(min_distinct_sources)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("headline thresholds must be numeric.") from exc
    if not math.isfinite(threshold) or not 0.5 <= threshold <= 1.0:
        raise ValueError("similarity_threshold must be between 0.5 and 1.0")
    if isinstance(min_distinct_sources, bool) or source_minimum != min_distinct_sources or source_minimum < 2:
        raise ValueError("min_distinct_sources must be an integer of at least 2")

    rows = []
    for item in list(articles)[:100]:
        headline = str(item.get("headline", item.get("title", ""))).strip()
        link = str(item.get("link", item.get("url", ""))).strip()
        try:
            domain = (urlparse(link).hostname or "").lower()
        except ValueError:
            domain = ""
        if domain.startswith("www."):
            domain = domain[4:]
        rows.append({
            "headline": headline,
            "normalized": normalize_text(headline),
            "domain": domain,
            "flags": [],
            "similar_domains": [],
        })

    for index, row in enumerate(rows):
        if len(row["normalized"]) < 25 or not row["domain"]:
            continue
        similar_domains = set()
        for other_index, other in enumerate(rows):
            if index == other_index or not other["domain"] or other["domain"] == row["domain"]:
                continue
            if len(other["normalized"]) < 25:
                continue
            similarity = SequenceMatcher(
                None, row["normalized"], other["normalized"]
            ).ratio()
            if similarity >= threshold:
                similar_domains.add(other["domain"])
        row["similar_domains"] = sorted(similar_domains)
        if len(similar_domains) + 1 >= min_distinct_sources:
            row["flags"].append("SIMILAR_HEADLINE_ACROSS_DISTINCT_PUBLISHERS")

    domain_counts = {}
    for row in rows:
        if row["domain"]:
            domain_counts[row["domain"]] = domain_counts.get(row["domain"], 0) + 1
    total_with_domain = sum(domain_counts.values())
    concentration = (
        max(domain_counts.values()) / total_with_domain
        if total_with_domain else 0.0
    )
    if total_with_domain >= 4 and concentration > 0.5:
        dominant_count = max(domain_counts.values())
        for row in rows:
            if row["domain"] and domain_counts.get(row["domain"], 0) == dominant_count:
                row["flags"].append("SOURCE_CONCENTRATION")

    repeated = any(
        "SIMILAR_HEADLINE_ACROSS_DISTINCT_PUBLISHERS" in row["flags"]
        for row in rows
    )
    return {
        "articles": [
            {
                "headline": row["headline"],
                "domain": row["domain"],
                "flags": row["flags"],
                "similar_domains": row["similar_domains"],
            }
            for row in rows
        ],
        "unique_domains": len(domain_counts),
        "source_concentration": round(concentration, 3),
        "cross_source_repetition_detected": repeated,
        "interpretation": (
            "Similar headlines appear across multiple distinct publishers. "
            "This may reflect syndication or a shared announcement; inspect "
            "original reporting before treating it as independent corroboration."
            if repeated else
            "No cross-publisher near-duplicate pattern met the screening threshold. "
            "This does not establish that the news is authentic."
        ),
        "disclaimer": (
            "Pattern screening is not proof of coordination, manipulation, truth, "
            "or falsehood. Publisher domains are not a measure of editorial independence."
        ),
    }

def summarize_evidence(records: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Summarize human-assessed evidence without silently deciding truth."""
    rows = list(records)
    counts = {
        "Supports the claim": 0,
        "Partially supports the claim": 0,
        "Contradicts the claim": 0,
        "Insufficient evidence": 0,
        "Not reviewed": 0,
    }
    for item in rows:
        status = str(item.get("status", "Not reviewed"))
        counts[status] = counts.get(status, 0) + 1

    support = counts["Supports the claim"]
    partial = counts["Partially supports the claim"]
    contradict = counts["Contradicts the claim"]
    reviewed = support + partial + contradict + counts["Insufficient evidence"]

    if not rows or reviewed == 0:
        balance = "NO ASSESSED EVIDENCE"
    elif support and contradict:
        balance = "MIXED EVIDENCE"
    elif contradict and not support:
        balance = "CONTRADICTING EVIDENCE RECORDED"
    elif support and not contradict and not partial:
        balance = "SUPPORTING EVIDENCE RECORDED"
    elif support or partial:
        balance = "PARTIAL OR SUPPORTING EVIDENCE RECORDED"
    else:
        balance = "INSUFFICIENT EVIDENCE RECORDED"

    return {
        "total": len(rows),
        "reviewed": reviewed,
        "counts": counts,
        "balance": balance,
        "note": "Assessments are user-entered unless separately verified; counts are not a truth score.",
    }


def evidence_for_symbol(records: Iterable[Mapping[str, Any]], symbol: str) -> list[dict[str, Any]]:
    """Return records explicitly tagged to this symbol or left untagged."""
    target = normalize_text(symbol)
    selected = []
    for item in records:
        tagged = normalize_text(item.get("symbol", ""))
        if not tagged or tagged == target:
            selected.append(dict(item))
    return selected

def score_forecast_outcome(
    probability_up: float,
    forecast_price: float,
    outcome_price: float,
) -> dict[str, Any]:
    """Score a matured up/down forecast against its realized price outcome.

    This evaluates direction only (not return magnitude or trading profit).
    Inputs must be finite positive prices and a probability in [0, 1].
    """
    raw_values = (probability_up, forecast_price, outcome_price)
    if any(isinstance(value, bool) for value in raw_values):
        raise ValueError("forecast inputs must be numeric values, not booleans")
    try:
        probability, start, finish = (float(value) for value in raw_values)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("forecast inputs must be numeric values") from exc
    if not 0.0 <= probability <= 1.0:
        raise ValueError("probability_up must be between 0 and 1")
    if not all(math.isfinite(value) for value in (probability, start, finish)):
        raise ValueError("forecast inputs must be finite numbers")
    if start <= 0 or finish <= 0:
        raise ValueError("forecast and outcome prices must be positive")

    realized_up = int(finish > start)
    return {
        "realized_up": realized_up,
        "realized_direction": "UP" if realized_up else ("DOWN" if finish < start else "FLAT"),
        "realized_return_pct": ((finish / start) - 1.0) * 100.0,
        "realized_brier": (probability - realized_up) ** 2,
        "outcome_price": finish,
    }

def build_evidence_brief(records: Iterable[Mapping[str, Any]], symbol: str) -> dict[str, Any]:
    """Create a traceable evidence brief for research and debate.

    It summarizes human-entered review labels without inferring truth or
    changing a quantitative forecast. Each item retains source metadata.
    """
    selected = evidence_for_symbol(records, symbol)
    summary = summarize_evidence(selected)
    sources = []
    for item in selected[:12]:
        sources.append({
            "record_id": str(item.get("record_id", "")),
            "claim": str(item.get("claim", "")),
            "source_title": str(item.get("source_title", "Untitled source")),
            "source_url": str(item.get("source_url", "")),
            "passage": str(item.get("passage", "")),
            "status": str(item.get("status", "Not reviewed")),
            "created_at": str(item.get("created_at", "")),
        })
    if not selected:
        next_step = "No matching evidence has been submitted. The technical analysis remains evidence-light."
    elif summary["balance"] == "MIXED EVIDENCE":
        next_step = "Supporting and contradicting assessments coexist. Keep the thesis unresolved and inspect each original source."
    elif summary["reviewed"] == 0:
        next_step = "Matching passages exist but have not been assessed. Do not treat them as supporting evidence yet."
    else:
        next_step = "Review the original passages and publisher context. User-entered labels are not independent verification."
    return {
        "symbol": str(symbol).upper(),
        "summary": summary,
        "sources": sources,
        "next_step": next_step,
        "forecast_policy": "Evidence records are context for human review only; they do not automatically alter model probabilities.",
    }
