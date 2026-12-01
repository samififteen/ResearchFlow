"""Deterministic heuristics used by the demo provider.

This module is what makes ``demo mode`` a genuinely working pipeline rather than
a canned animation: every output is derived from the data that is actually in
the pipeline state (retrieved snippets, extracted claims, verification verdicts).
It is intentionally transparent — the UI labels these results as demo data.
"""

from __future__ import annotations

import re
from typing import Any

from app.agents import text_utils as tu

DOMAIN_HINTS: list[tuple[str, tuple[str, ...]]] = [
    ("Artificial intelligence", ("ai", "llm", "model", "agent", "machine", "neural", "gpt", "automation")),
    ("Climate & energy", ("climate", "carbon", "energy", "solar", "emission", "renewable", "warming")),
    ("Health & medicine", ("health", "clinical", "patient", "vaccine", "disease", "therapy", "medical")),
    ("Economics & markets", ("market", "econom", "inflation", "gdp", "trade", "invest", "price")),
    ("Public policy", ("policy", "regulation", "government", "law", "governance", "compliance")),
    ("Education", ("education", "student", "learning", "school", "university", "curriculum")),
    ("Software engineering", ("software", "framework", "backend", "frontend", "api", "database", "code")),
    ("Work & society", ("remote", "work", "productivity", "labour", "labor", "employee", "culture")),
]

ASPECT_LIBRARY: list[tuple[str, str, tuple[str, ...]]] = [
    (
        "Background and definitions",
        "Establish what the topic covers, key definitions and how the field has developed.",
        ("overview", "background", "definition", "history"),
    ),
    (
        "Current evidence and data",
        "Collect quantitative evidence, recent studies and measured outcomes.",
        ("data", "study", "statistics", "evidence", "results"),
    ),
    (
        "Drivers and mechanisms",
        "Explain the mechanisms, incentives and causal drivers behind the observed effects.",
        ("drivers", "causes", "mechanism", "why"),
    ),
    (
        "Challenges and limitations",
        "Identify practical barriers, failure modes and methodological limitations.",
        ("challenges", "limitations", "barriers", "risks"),
    ),
    (
        "Comparative and opposing perspectives",
        "Compare competing viewpoints, alternative methods and conflicting evidence.",
        ("comparison", "criticism", "alternatives", "debate"),
    ),
    (
        "Outlook and future directions",
        "Assess emerging trends, forecasts and open research questions.",
        ("future", "outlook", "forecast", "trends"),
    ),
]


def _source_text(source: dict[str, Any]) -> str:
    return (
        source.get("text")
        or source.get("extracted_text")
        or source.get("snippet")
        or ""
    )


def _citation(claim: dict[str, Any]) -> str:
    indexes = claim.get("source_indexes") or []
    return "".join(f"[{index}]" for index in indexes)


def _plan(context: dict[str, Any]) -> dict[str, Any]:
    question: str = context.get("question", "").strip()
    agent_count: int = int(context.get("agent_count") or 3)
    preferred: list[str] = context.get("preferred_sources") or []
    depth: str = context.get("depth", "standard")

    low = question.lower()
    domain = "General research"
    for label, hints in DOMAIN_HINTS:
        if any(hint in low for hint in hints):
            domain = label
            break

    focus_keywords = tu.keywords_from(question, limit=8)
    agent_count = max(1, min(agent_count, len(ASPECT_LIBRARY)))

    subtasks: list[dict[str, Any]] = []
    for index in range(agent_count):
        title, objective, extra = ASPECT_LIBRARY[index]
        keywords = list(dict.fromkeys([*focus_keywords[:4], *extra]))
        subtasks.append(
            {
                "title": f"{title} — {', '.join(focus_keywords[:2]) or 'topic'}",
                "objective": objective,
                "keywords": keywords[:6],
                "priority": index + 1,
            }
        )

    research_questions = [
        f"What does the current evidence say about {focus_keywords[0] if focus_keywords else 'this topic'}?",
        "Which measured outcomes are replicated across independent sources?",
        "Where do credible sources disagree, and why?",
        "What remains unknown or weakly evidenced?",
    ]

    objectives = [
        f"Map the established findings on {tu.truncate(question, 90)}",
        "Separate replicated evidence from single-source claims",
        "Document contradictions, limitations and gaps in the evidence base",
    ]

    strategy = (
        f"Run {agent_count} parallel research agents over {depth} depth, each responsible for one "
        "angle of the question. Retrieved passages are embedded and de-duplicated, claims are "
        "extracted per source, then independently verified before a critical analysis pass looks "
        "for contradictions. The report is written only from verified or partially supported "
        "claims and is audited before publication."
    )
    if preferred:
        strategy += f" Preferred source types: {', '.join(preferred)}."

    return {
        "domain": domain,
        "strategy": strategy,
        "research_questions": research_questions,
        "objectives": objectives,
        "subtasks": subtasks,
        "expected_structure": [
            "Executive Summary",
            "Introduction",
            "Research Objectives",
            "Methodology",
            "Detailed Findings",
            "Comparative Analysis",
            "Evidence and Verification",
            "Contradictions and Limitations",
            "Research Gaps",
            "Conclusion",
            "Future Research Directions",
            "References",
        ],
        "risks": [
            "Source coverage may be skewed by whichever pages the search provider ranks highest.",
            "Publication dates are often missing, so recency cannot always be assessed.",
            "Demo mode reports are generated from labelled sample material, not live web results.",
        ]
        if context.get("demo_mode")
        else [
            "Source coverage may be skewed by whichever pages the search provider ranks highest.",
            "Publication dates are often missing, so recency cannot always be assessed.",
        ],
    }


def _research(context: dict[str, Any]) -> dict[str, Any]:
    task: dict[str, Any] = context.get("task") or {}
    question: str = context.get("question", "")
    sources: list[dict[str, Any]] = context.get("sources") or []
    max_findings: int = int(context.get("max_findings") or 6)
    keywords: list[str] = task.get("keywords") or tu.keywords_from(question, 6)

    findings: list[dict[str, Any]] = []
    used_sources: list[int] = []

    for source in sources:
        text = _source_text(source)
        index = int(source.get("index") or 0)
        if not text or index <= 0:
            continue
        candidates = tu.sentences(text)
        if not candidates:
            continue
        scored = sorted(
            candidates,
            key=lambda sentence: (
                sum(1 for keyword in keywords if keyword.lower() in sentence.lower()),
                min(len(sentence), 240),
            ),
            reverse=True,
        )
        picked = [sentence for sentence in scored[:2] if len(sentence.split()) >= 8]
        for sentence in picked:
            if len(findings) >= max_findings:
                break
            findings.append(
                {
                    "claim": tu.sentence_case(sentence)[:400],
                    "evidence": tu.truncate(sentence, 260),
                    "source_index": index,
                    "confidence": 0.45 + min(0.35, len(sentence.split()) / 120),
                }
            )
            if index not in used_sources:
                used_sources.append(index)
        if len(findings) >= max_findings:
            break

    summary = (
        f"{len(findings)} source-grounded findings were extracted across {len(used_sources)} sources "
        f"for “{task.get('title', 'this subtask')}”. "
        f"Most relevant sources: {', '.join(str(i) for i in used_sources[:4]) or 'none'}."
    )
    open_questions = []
    if len(used_sources) < 2:
        open_questions.append("Fewer than two independent sources were available for this subtask.")
    if not any(source.get("publication_date") for source in sources):
        open_questions.append("No publication dates were returned, so recency is unverified.")

    return {
        "summary": summary,
        "keywords": tu.dedupe([*keywords, *tu.keywords_from(" ".join(f["claim"] for f in findings), 4)])[:8],
        "findings": findings,
        "open_questions": open_questions,
    }


def _verify(context: dict[str, Any]) -> dict[str, Any]:
    claims: list[dict[str, Any]] = context.get("claims") or []
    verifications: list[dict[str, Any]] = []

    for claim in claims:
        statement = claim.get("statement", "")
        claim_sources = claim.get("sources") or []
        best_ratio = 0.0
        best_index = None
        contradict_index = None
        evidence_snippet = ""

        claim_numbers = set(tu.numbers_in(statement))
        for source in claim_sources:
            text = _source_text(source)
            index = source.get("index")
            ratio = tu.overlap_ratio(statement, text)
            if ratio > best_ratio:
                best_ratio = ratio
                best_index = index
                evidence_snippet = _best_sentence(statement, text)
            source_numbers = set(tu.numbers_in(text))
            conflicting = {
                number
                for number in claim_numbers
                if re.search(r"\d", number)
                and source_numbers
                and number not in source_numbers
                and any(number.split()[0].rstrip("%") != other.split()[0].rstrip("%") for other in source_numbers)
            }
            if conflicting and index != best_index:
                contradict_index = index

        if best_ratio >= 0.62:
            verdict = "verified"
            confidence = min(0.92, 0.6 + best_ratio * 0.4)
        elif best_ratio >= 0.34:
            verdict = "partially_supported"
            confidence = 0.4 + best_ratio * 0.35
        else:
            verdict = "unsupported"
            confidence = max(0.1, round(best_ratio, 2))

        if contradict_index is not None and verdict != "unsupported":
            verdict = "contradictory"
            confidence = min(confidence, 0.5)

        if verdict == "verified":
            explanation = (
                f"The cited source shares {best_ratio:.0%} of the claim's key terms and contains "
                f"matching figures. Supporting passage: “{tu.truncate(evidence_snippet, 200)}”."
            )
        elif verdict == "partially_supported":
            explanation = (
                f"The source covers the topic but only {best_ratio:.0%} of the claim's key terms "
                "appear, so part of the statement is extrapolated rather than directly stated."
            )
        elif verdict == "contradictory":
            explanation = (
                "Another cited source reports different figures for the same quantity "
                f"(conflicting source: [{contradict_index}]). Treat the number with caution."
            )
        else:
            explanation = (
                "The cited text does not contain the claim's key terms or figures; the claim is "
                "probably an inference by the research agent rather than a sourced fact."
            )

        verifications.append(
            {
                "claim_id": claim.get("id"),
                "verdict": verdict,
                "confidence": round(float(confidence), 2),
                "explanation": explanation,
                "supported_by": [best_index] if best_index else [],
                "contradicts": [contradict_index] if contradict_index else [],
            }
        )

    return {"verifications": verifications}


def _best_sentence(claim: str, text: str) -> str:
    candidates = tu.sentences(text) or [text]
    return max(candidates, key=lambda sentence: tu.overlap_ratio(claim, sentence), default=text)


def _critic(context: dict[str, Any]) -> dict[str, Any]:
    claims: list[dict[str, Any]] = context.get("claims") or []
    sources: list[dict[str, Any]] = context.get("sources") or []
    tasks: list[dict[str, Any]] = context.get("tasks") or []
    iteration = int(context.get("iteration") or 0)
    max_iterations = int(context.get("max_iterations") or 1)

    contradictory = [claim for claim in claims if claim.get("status") == "contradictory"]
    unsupported = [claim for claim in claims if claim.get("status") == "unsupported"]
    verified = [claim for claim in claims if claim.get("status") == "verified"]

    contradictions: list[dict[str, Any]] = []
    seen_pairs: set[tuple[str, str]] = set()
    for i, claim in enumerate(claims):
        for other in claims[i + 1 :]:
            if tu.jaccard(claim.get("statement", ""), other.get("statement", "")) < 0.45:
                continue
            numbers_a = set(tu.numbers_in(claim.get("statement", "")))
            numbers_b = set(tu.numbers_in(other.get("statement", "")))
            opposite = tu.has_negation(claim.get("statement", "")) != tu.has_negation(
                other.get("statement", "")
            )
            if (numbers_a and numbers_b and numbers_a != numbers_b) or opposite:
                key = tuple(sorted([claim.get("id", ""), other.get("id", "")]))
                if key in seen_pairs:
                    continue
                seen_pairs.add(key)
                contradictions.append(
                    {
                        "topic": tu.truncate(claim.get("statement", ""), 110),
                        "claim_a": claim.get("statement", ""),
                        "claim_b": other.get("statement", ""),
                        "source_indexes": list(
                            dict.fromkeys(
                                [*(claim.get("source_indexes") or []), *(other.get("source_indexes") or [])]
                            )
                        ),
                        "assessment": "The two statements describe different magnitudes or opposite "
                        "directions for the same relationship; the better-cited claim is the safer one "
                        "to rely on until a primary source resolves the conflict.",
                    }
                )

    publishers = {source.get("publisher") or source.get("url", "") for source in sources}
    gaps: list[dict[str, Any]] = []
    for task in tasks:
        if int(task.get("sources_found") or 0) == 0:
            gaps.append(
                {
                    "gap": f"No sources were retrieved for “{task.get('title')}”.",
                    "why_it_matters": "Conclusions that depend on this subtask rest on no direct evidence.",
                }
            )
    if len(publishers) < 3:
        gaps.append(
            {
                "gap": "Only a small number of distinct publishers were retrieved.",
                "why_it_matters": "Low publisher diversity increases the risk of echoing a single viewpoint.",
            }
        )
    if len(verified) < max(3, len(claims) // 2):
        gaps.append(
            {
                "gap": "A large share of extracted claims is only partially supported.",
                "why_it_matters": "Quantitative conclusions should be treated as indicative, not settled.",
            }
        )

    perspectives = [
        {
            "perspective": "Empirical / quantitative view",
            "summary": f"{len(verified)} claims are directly backed by cited text with matching figures.",
        },
        {
            "perspective": "Critical view",
            "summary": f"{len(unsupported)} claims could not be tied to supporting text and are excluded from the findings.",
        },
        {
            "perspective": "Policy / practice view",
            "summary": "Practical recommendations should be framed as conditional on the local context, "
            "because evidence is concentrated in a handful of sources.",
        },
    ]

    limitations = [
        "Retrieved snippets are excerpts; the agents cannot read paywalled or JavaScript-rendered pages.",
        "Publication dates are frequently unavailable, limiting recency assessment.",
        "Verification compares wording and figures against retrieved passages; it cannot audit the "
        "underlying study design of a source.",
    ]
    if contradictions:
        limitations.append(f"{len(contradictions)} claim pairs report conflicting figures or directions.")

    follow_ups: list[dict[str, Any]] = []
    needs_more = bool(gaps or unsupported) and iteration < max_iterations
    if needs_more:
        for gap in gaps[:2]:
            follow_ups.append(
                {
                    "title": f"Close evidence gap: {tu.truncate(gap['gap'], 60)}",
                    "objective": gap["why_it_matters"],
                    "keywords": tu.keywords_from(gap["gap"], 5) or ["primary source", "latest data"],
                }
            )

    return {
        "contradictions": contradictions,
        "perspectives": perspectives,
        "gaps": gaps,
        "limitations": limitations,
        "established": [claim["statement"] for claim in verified[:5]],
        "speculative": [claim["statement"] for claim in unsupported[:5]],
        "needs_more_research": needs_more,
        "follow_up_tasks": follow_ups,
        "contradiction_summary": (
            f"{len(contradictions)} substantive disagreement(s) were detected across {len(sources)} sources; "
            f"{len(contradictory)} claims carry conflicting figures."
        ),
    }


def _methodology(context: dict[str, Any]) -> str:
    sources = context.get("sources") or []
    claims = context.get("claims") or []
    verified = sum(1 for claim in claims if claim.get("status") == "verified")
    demo_note = (
        "\n\n> **Demo mode.** No LLM or search provider credentials were configured, so this report "
        "was produced from clearly labelled sample material by the deterministic demo engine. "
        "Add `OPENAI_API_KEY` and `TAVILY_API_KEY` for live research.\n"
        if context.get("demo_mode")
        else ""
    )
    return (
        "The question was decomposed by the Planner agent into independent subtasks, each handled "
        "by a dedicated Research agent that searched the web, extracted page text and produced "
        "source-grounded findings. Findings were embedded, de-duplicated, converted into atomic "
        "claims and checked by the Verification agent against their cited passages. A Critical "
        "Analysis agent then compared sources for contradictions, bias and gaps before the Report "
        "agent assembled this document. The Quality Assurance agent audited citation integrity and "
        "completeness.\n\n"
        f"Scope: {len(sources)} sources, {len(claims)} claims, {verified} verified.\n"
        f"{demo_note}"
    )


def _writer(context: dict[str, Any]) -> dict[str, Any]:
    question: str = context.get("question", "")
    plan: dict[str, Any] = context.get("plan") or {}
    claims: list[dict[str, Any]] = context.get("claims") or []
    sources: list[dict[str, Any]] = context.get("sources") or []
    analysis: dict[str, Any] = context.get("analysis") or {}

    usable = [claim for claim in claims if claim.get("status") in {"verified", "partially_supported"}]
    unsupported = [claim for claim in claims if claim.get("status") in {"unsupported", "contradictory"}]

    grouped: dict[str, list[dict[str, Any]]] = {}
    for claim in usable:
        grouped.setdefault(claim.get("task_title") or "General findings", []).append(claim)

    title = (
        tu.sentence_case(question.rstrip("?").strip())[:150]
        or f"Research report: {plan.get('domain', 'General research')}"
    )
    domain = plan.get("domain", "General research")

    findings_md: list[str] = []
    for task_title, task_claims in grouped.items():
        bullets = []
        for claim in task_claims[:6]:
            citation = _citation(claim)
            bullets.append(f"- {claim['statement'].rstrip()} {citation}".strip())
        if bullets:
            findings_md.append(f"### {task_title}\n\n" + "\n".join(bullets))
    if not findings_md:
        findings_md.append(
            "No claim passed verification, so no findings are asserted. This usually means the "
            "search provider returned content unrelated to the question."
        )

    contradictions = analysis.get("contradictions") or []
    contradictions_md = []
    for item in contradictions[:5]:
        citations = "".join(f"[{index}]" for index in item.get("source_indexes") or [])
        contradictions_md.append(
            f"- **{item.get('topic', 'Disagreement')}** {citations}\n"
            f"  - Position A: {item.get('claim_a')}\n"
            f"  - Position B: {item.get('claim_b')}\n"
            f"  - Assessment: {item.get('assessment')}"
        )
    if not contradictions_md:
        contradictions_md.append(
            "- No direct numeric or directional contradictions were detected between the retrieved "
            "sources, which does not prove agreement — coverage may simply be narrow."
        )

    limitations = [f"- {item}" for item in (analysis.get("limitations") or [])]
    gaps = [
        f"- **{gap.get('gap')}** {gap.get('why_it_matters', '')}".strip()
        for gap in (analysis.get("gaps") or [])
    ]
    perspectives = [
        f"- **{item.get('perspective')}** — {item.get('summary')}"
        for item in (analysis.get("perspectives") or [])
    ]
    objectives = [f"- {item}" for item in plan.get("objectives") or []]
    research_questions = [f"- {item}" for item in plan.get("research_questions") or []]

    settled = (analysis.get("established") or [])[:4]
    speculative = (analysis.get("speculative") or [])[:4]

    summary = (
        f"This report investigates {tu.truncate(question, 160)} across {len(sources)} retrieved sources "
        f"in the {domain.lower()} domain. Of {len(claims)} extracted claims, {len(usable)} survived "
        f"verification well enough to be reported, and {len(unsupported)} were flagged as unsupported "
        "or contradictory and excluded from the findings.\n\n"
    )
    if settled:
        summary += "The strongest evidence supports the following: " + "; ".join(
            tu.truncate(item, 130) for item in settled[:3]
        ) + "."
    else:
        summary += (
            "No claim reached full verification, so the report is limited to describing what the "
            "retrieved sources discuss rather than asserting settled conclusions."
        )
    summary += (
        f" {analysis.get('contradiction_summary', '')} Readers should treat the confidence figures as "
        "explanations of the underlying evidence, not as statistical probabilities."
    )

    references = [
        f"{index}. {source.get('title', 'Untitled')}. {source.get('publisher') or ''}"
        f"{(' · ' + str(source.get('publication_date'))) if source.get('publication_date') else ''} "
        f"— retrieved {source.get('retrieval_date') or 'n/a'}. <{source.get('url')}>"
        for index, source in enumerate(sources, start=1)
    ]

    sections = [
        {
            "heading": "## Introduction",
            "markdown": (
                f"The research question was: *{question}*\n\n"
                f"{plan.get('strategy', '')}\n\n"
                f"This report is organised around the objectives and subtasks produced by the Planner "
                f"agent and covers {len(sources)} sources retrieved during the session."
            ),
        },
        {
            "heading": "## Research Objectives",
            "markdown": "\n".join(objectives) + ("\n\n**Research questions**\n\n" + "\n".join(research_questions)),
        },
        {"heading": "## Methodology", "markdown": _methodology(context)},
        {
            "heading": "## Detailed Findings",
            "markdown": "\n\n".join(findings_md),
        },
        {
            "heading": "## Comparative Analysis",
            "markdown": (
                "\n".join(perspectives)
                + "\n\nThe table below summarises how the evidence is distributed across verdicts.\n\n"
                + "| Verdict | Claims |\n| --- | --- |\n"
                + f"| Verified | {sum(1 for c in claims if c.get('status') == 'verified')} |\n"
                + f"| Partially supported | {sum(1 for c in claims if c.get('status') == 'partially_supported')} |\n"
                + f"| Unsupported | {sum(1 for c in claims if c.get('status') == 'unsupported')} |\n"
                + f"| Contradictory | {sum(1 for c in claims if c.get('status') == 'contradictory')} |"
            ),
        },
        {
            "heading": "## Evidence and Verification",
            "markdown": (
                "Each claim was compared against the specific passage that the research agent cited. "
                "A claim is *verified* when the passage contains its key terms and figures, "
                "*partially supported* when the topic is covered but details are extrapolated, and "
                "*unsupported* when the passage does not contain the claim at all.\n\n"
                + (
                    "\n".join(
                        f"- {claim.get('statement')} {_citation(claim)} — "
                        f"**{claim.get('status')}** ({claim.get('confidence', 0):.0%} support)"
                        for claim in usable[:6]
                    )
                    or "- No verified claims were available."
                )
                + "\n\nConfidence values describe the strength of the retrieved evidence; they are not "
                "calibrated probabilities."
            ),
        },
        {
            "heading": "## Contradictions and Limitations",
            "markdown": "### Contradictions\n\n" + "\n".join(contradictions_md) + "\n\n### Limitations\n\n" + "\n".join(limitations),
        },
        {
            "heading": "## Research Gaps",
            "markdown": "\n".join(gaps) or "- No specific gaps were identified by the analysis agent.",
        },
        {
            "heading": "## Conclusion",
            "markdown": (
                f"Across {len(sources)} sources, the evidence supports {len(usable)} of {len(claims)} "
                "extracted claims. "
                + (
                    "The clearest conclusion is that the question is partially answerable with public "
                    "web evidence, but quantitative specifics vary between sources."
                    if contradictions_md and len(contradictions) > 0
                    else "The evidence is broadly consistent but shallow: most claims rest on a single source."
                )
                + " Decisions that depend on precise figures should verify the underlying primary source "
                "before relying on them."
            ),
        },
        {
            "heading": "## Future Research Directions",
            "markdown": (
                "\n".join(f"- {item}" for item in (speculative[:3] or []))
                + ("\n" if speculative else "")
                + "\n".join(
                    f"- {task.get('objective')} (follow-up: {task.get('title')})"
                    for task in (analysis.get("follow_up_tasks") or [])
                )
                + "\n- Re-run the session with deeper search and compare results over time."
            ),
        },
        {
            "heading": "## References",
            "markdown": "\n".join(references) or "No sources were retrieved.",
        },
    ]

    body = "\n\n".join(
        [f"# {title}", "## Executive Summary", summary, *[f"{s['heading']}\n\n{s['markdown']}" for s in sections]]
    )

    return {
        "title": title,
        "executive_summary": summary,
        "sections": sections,
        "content_md": body,
    }


REQUIRED_SECTIONS = [
    "Introduction",
    "Methodology",
    "Detailed Findings",
    "Evidence and Verification",
    "Contradictions and Limitations",
    "Research Gaps",
    "Conclusion",
    "References",
]


def _qa(context: dict[str, Any]) -> dict[str, Any]:
    report_md: str = context.get("report_md") or ""
    reference_count: int = int(context.get("reference_count") or 0)
    claim_count: int = int(context.get("claim_count") or 0)

    checks: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []

    missing = [section for section in REQUIRED_SECTIONS if section.lower() not in report_md.lower()]
    checks.append(
        {
            "name": "Section completeness",
            "passed": not missing,
            "detail": "All required sections present." if not missing else f"Missing: {', '.join(missing)}",
        }
    )
    if missing:
        issues.append(
            {"severity": "high", "section": ", ".join(missing), "description": "Required section missing."}
        )

    cited = {int(number) for number in re.findall(r"\[(\d{1,3})\]", report_md)}
    invalid = sorted(number for number in cited if number < 1 or number > reference_count)
    checks.append(
        {
            "name": "Citation integrity",
            "passed": not invalid,
            "detail": (
                f"All {len(cited)} citation markers map to one of {reference_count} retrieved sources."
                if not invalid
                else f"Citation markers outside the reference list: {invalid}"
            ),
        }
    )
    if invalid:
        issues.append(
            {
                "severity": "high",
                "section": "References",
                "description": f"Citations {invalid} do not correspond to retrieved sources.",
            }
        )

    paragraphs = [p.strip() for p in report_md.split("\n\n") if len(p.split()) > 25]
    duplicates = len(paragraphs) - len(set(paragraphs))
    checks.append(
        {
            "name": "Repetition",
            "passed": duplicates == 0,
            "detail": "No duplicated paragraphs." if duplicates == 0 else f"{duplicates} duplicated paragraph(s).",
        }
    )
    if duplicates:
        issues.append(
            {"severity": "medium", "section": "Detailed Findings", "description": "Duplicated paragraphs detected."}
        )

    word_count = len(report_md.split())
    min_words = 450 if claim_count >= 10 else 300
    checks.append(
        {
            "name": "Depth",
            "passed": word_count >= min_words,
            "detail": f"{word_count} words (minimum {min_words}).",
        }
    )
    if word_count < min_words:
        issues.append(
            {"severity": "medium", "section": "Whole report", "description": "Report is shorter than expected."}
        )

    has_summary = "executive summary" in report_md.lower()
    checks.append(
        {
            "name": "Executive summary",
            "passed": has_summary,
            "detail": "Executive summary present." if has_summary else "Executive summary missing.",
        }
    )

    high = sum(1 for issue in issues if issue["severity"] == "high")
    medium = sum(1 for issue in issues if issue["severity"] == "medium")
    score = max(0, 100 - high * 30 - medium * 8)
    passed = high == 0 and score >= 70

    revisions = [issue["description"] for issue in issues]
    return {
        "passed": passed,
        "score": score,
        "checks": checks,
        "issues": issues,
        "revisions_requested": revisions[:5],
    }


def _section(context: dict[str, Any]) -> dict[str, Any]:
    heading: str = context.get("section_title") or "section"
    claims: list[dict[str, Any]] = context.get("claims") or []
    usable = [claim for claim in claims if claim.get("status") in {"verified", "partially_supported"}][:8]
    body_lines = [
        f"- {claim.get('statement')} {_citation(claim)}".strip()
        for claim in usable
    ]
    body = (
        "\n".join(body_lines)
        or "- No verified claims are available for this section; regenerate after collecting more sources."
    )
    normalised = heading if heading.startswith("#") else f"## {heading}"
    return {"heading": normalised, "markdown": body}


def run_demo_role(role: str, context: dict[str, Any]) -> dict[str, Any]:
    handlers = {
        "planner": _plan,
        "researcher": _research,
        "verifier": _verify,
        "critic": _critic,
        "writer": _writer,
        "qa": _qa,
        "section": _section,
    }
    handler = handlers.get(role)
    if handler is None:
        return {"error": f"unknown demo role: {role}"}
    return handler(context)
