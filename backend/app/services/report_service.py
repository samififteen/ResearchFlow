"""Report regeneration, versioning and section replacement."""

from __future__ import annotations

import re
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents import demo_engine
from app.agents import prompts as P
from app.api import presenters
from app.core.config import settings
from app.db.models import ReportVersion, ResearchReport, ResearchSession
from app.graph.workflow import _finalise_markdown, _reference_block
from app.llm.factory import get_llm_client


def _writer_context(
    session: ResearchSession, sources: list[dict], claims: list[dict], analysis: dict | None = None
) -> dict[str, Any]:
    return {
        "question": session.question,
        "plan": session.plan or {},
        "claims": claims,
        "sources": sources,
        "analysis": analysis if analysis is not None else (session.analysis or {}),
        "depth": session.depth,
        "demo_mode": settings.demo_mode,
    }


async def _call_llm(role: str, system: str, user: str, context: dict[str, Any]) -> dict[str, Any]:
    client = get_llm_client()
    try:
        response = await client.complete_json(role=role, system=system, user=user, context=context)
        return response.data
    except Exception:  # noqa: BLE001 - fall back to the deterministic engine
        return demo_engine.run_demo_role(role, {**context, "demo_mode": True})


def _replace_section(content: str, heading: str, new_body: str) -> tuple[str, bool]:
    name = heading.lstrip("#").strip()
    pattern = re.compile(rf"(?ms)^##\s+{re.escape(name)}\s*$.*?(?=^##\s+|\Z)")
    replacement = f"## {name}\n\n{new_body.strip()}\n\n"
    if pattern.search(content):
        return pattern.sub(replacement, content, count=1), True
    return content.rstrip() + "\n\n" + replacement, False


async def regenerate_report(
    db: AsyncSession,
    session: ResearchSession,
    report: ResearchReport,
    *,
    section: str | None = None,
    instructions: str | None = None,
) -> dict[str, Any]:
    sources = await presenters.sources_payload(db, session.id)
    claims = await presenters.claims_payload(db, session.id)
    context = _writer_context(session, sources, claims)

    if section:
        usable = [claim for claim in claims if claim["status"] in {"verified", "partially_supported"}][:10]
        claim_lines = "\n".join(
            f"- {claim['statement']} (citations {''.join(f'[{i}]' for i in claim['source_indexes'])})"
            for claim in usable
        )
        data = await _call_llm(
            "section",
            P.SECTION_SYSTEM,
            f"Report title: {report.title}\nSection to regenerate: {section}\n"
            f"Extra instructions: {instructions or 'none'}\n\nVerified claims:\n{claim_lines}",
            context,
        )
        body = str(data.get("markdown") or "").strip()
        if not body:
            body = demo_engine.run_demo_role(
                "section", {"section_title": section, "claims": claims}
            )["markdown"]
        anchor = re.search(rf"(?ms)^##\s+{re.escape(section.lstrip('# '))}\s*$", report.content_md or "")
        if not anchor:
            # No such section yet: append it before the references.
            body_block = f"## {section.lstrip('# ')}\n\n{body}\n\n"
            content = re.sub(r"(?ms)^##\s*References\s*$", body_block + "## References\n", report.content_md or "")
            if content == report.content_md:
                content = (report.content_md or "").rstrip() + "\n\n" + body_block
        else:
            content, _ = _replace_section(report.content_md or "", section, body)
        content = _finalise_markdown(content, sources, report.title, report.executive_summary)
        note = f"Regenerated “{section.lstrip('# ')}” section."
    else:
        claim_lines = "\n".join(
            f"- {claim['statement']} | status={claim['status']} | citations="
            f"{''.join(f'[{i}]' for i in claim['source_indexes'])}"
            for claim in claims
            if claim["status"] in {"verified", "partially_supported"}
        )
        data = await _call_llm(
            "writer",
            P.WRITER_SYSTEM,
            f"Research question: {session.question}\n\nVerified claims:\n{claim_lines}\n\n"
            f"Critical analysis:\n{session.analysis}\n\nReferences:\n{_reference_block(sources)}\n\n"
            + (f"Additional instructions: {instructions}" if instructions else ""),
            context,
        )
        title = str(data.get("title") or report.title)
        summary = str(data.get("executive_summary") or report.executive_summary)
        content = _finalise_markdown(str(data.get("content_md") or ""), sources, title, summary)
        report.title = title
        report.executive_summary = summary
        note = "Full report regenerated."

    report.content_md = content
    report.word_count = len(content.split())
    report.version = (report.version or 1) + 1
    await db.commit()
    db.add(
        ReportVersion(
            report_id=report.id,
            version=report.version,
            title=report.title,
            content_md=content,
            change_note=note[:240],
            created_by="agent",
        )
    )
    await db.commit()
    await db.refresh(report)
    return {"note": note, "version": report.version, "content_md": content, "title": report.title}
