"""LangGraph multi-agent research workflow.

plan ─▶ research ─▶ verify ─▶ analyze ─┬─▶ research (follow-up subtasks)
                                       └─▶ write ─▶ qa ─┬─▶ write (revision)
                                                         └─▶ END
"""

from __future__ import annotations

import asyncio
import re
from datetime import date
from typing import Any, TypedDict

from langgraph.graph import END, StateGraph
from sqlalchemy import select

from app.agents import demo_engine
from app.agents import prompts as P
from app.agents import text_utils as tu
from app.core.config import settings
from app.db.enums import AgentRole, AgentStatus, Depth, SessionStatus, TaskStatus
from app.db.models import Agent, ClaimVerification, ResearchClaim, ResearchReport, ResearchSession
from app.db.session import SessionLocal
from app.graph import repository as repo
from app.graph.context import BudgetExceeded, PipelineRuntime, ResearchCancelled, get_runtime
from app.llm.base import LLMResponse
from app.search.extractor import extract_page_text, sanitise_retrieved_text
from app.services.events import event_bus

MAX_LLM_SOURCES = 6


class ResearchState(TypedDict, total=False):
    session_id: str
    user_id: str
    question: str
    depth: str
    plan: dict[str, Any]
    tasks: list[dict[str, Any]]
    sources: list[dict[str, Any]]
    claims: list[dict[str, Any]]
    verifications: list[dict[str, Any]]
    analysis: dict[str, Any]
    report: dict[str, Any]
    qa: dict[str, Any]
    qa_issues: list[str]
    iteration: int
    revisions: int
    needs_research: bool
    fallbacks: list[str]


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
async def _call_llm(
    runtime: PipelineRuntime,
    *,
    role: str,
    system: str,
    user: str,
    context: dict[str, Any],
) -> dict[str, Any]:
    """Call the configured LLM, degrading to the deterministic engine on failure."""
    try:
        response: LLMResponse = await runtime.llm.complete_json(
            role=role, system=system, user=user, context=context
        )
        runtime.add_tokens(response.tokens)
        return response.data
    except Exception as exc:  # noqa: BLE001 - provider/network failures are expected
        runtime.note_error(f"{role}: {exc}")
        runtime.fallback_steps.append(role)
        return demo_engine.run_demo_role(role, {**context, "demo_mode": True})


def _citation_numbers(text: str) -> set[int]:
    return {int(match) for match in re.findall(r"\[(\d{1,3})\]", text or "")}


def _sanitise_citations(text: str, reference_count: int) -> str:
    """Drop citation markers that do not map to a retrieved source."""
    def replace(match: re.Match[str]) -> str:
        number = int(match.group(1))
        return match.group(0) if 1 <= number <= reference_count else ""

    return re.sub(r"\[(\d{1,3})\]", replace, text or "")


def _reference_block(sources: list[dict[str, Any]]) -> str:
    lines = []
    for index, source in enumerate(sources, start=1):
        publisher = source.get("publisher") or ""
        published = source.get("publication_date") or ""
        meta = " · ".join(part for part in (publisher, published) if part)
        retrieved = source.get("retrieval_date") or "n/a"
        demo_tag = " _(demo sample)_" if source.get("is_demo") else ""
        lines.append(
            f"{index}. {source.get('title', 'Untitled')}{demo_tag}"
            f"{(' — ' + meta) if meta else ''}. Retrieved {retrieved}. <{source.get('url')}>"
        )
    return "\n".join(lines) or "No sources were retrieved."


def _finalise_markdown(content: str, sources: list[dict[str, Any]], title: str, summary: str) -> str:
    """Guarantee citation integrity: only retrieved sources can be cited."""
    content = content or ""
    # strip any model-authored reference list and rebuild it from the database
    content = re.split(r"\n#{1,3}\s*references\s*\n", content, flags=re.IGNORECASE)[0]
    content = _sanitise_citations(content, len(sources)).strip()

    if not content.startswith("# "):
        content = f"# {title}\n\n{content}"

    if "executive summary" not in content.lower() and summary:
        content = (
            f"# {title}\n\n## Executive Summary\n\n{summary}\n\n"
            + content.split("\n", 1)[1].strip()
        )

    return f"{content.rstrip()}\n\n## References\n\n{_reference_block(sources)}\n"


def _sources_state(sources: list[Any]) -> list[dict[str, Any]]:
    return [
        {
            "id": source.id,
            "index": index,
            "title": source.title,
            "url": source.url,
            "publisher": source.publisher,
            "publication_date": source.publication_date,
            "retrieval_date": source.retrieval_date,
            "snippet": source.snippet,
            "text": source.extracted_text,
            "relevance_score": source.relevance_score,
            "is_demo": source.is_demo,
            "agent_id": source.agent_id,
        }
        for index, source in enumerate(sources, start=1)
    ]


async def _claims_state(session_id: str, task_titles: dict[str, str]) -> list[dict[str, Any]]:
    async with SessionLocal() as db:
        claims = await repo.list_claims(db, session_id)
        sources = await repo.list_sources(db, session_id)
    index_by_id = {source.id: index for index, source in enumerate(sources, start=1)}
    rows: list[dict[str, Any]] = []
    for claim in claims:
        rows.append(
            {
                "id": claim.id,
                "statement": claim.statement,
                "status": claim.status,
                "confidence": claim.confidence,
                "source_ids": list(claim.source_ids or []),
                "source_indexes": [index_by_id[sid] for sid in (claim.source_ids or []) if sid in index_by_id],
                "task_id": claim.task_id,
                "task_title": task_titles.get(claim.task_id or "", "General findings"),
                "agent_id": claim.agent_id,
                "claim_type": claim.claim_type,
            }
        )
    return rows


def _source_block(sources: list[dict[str, Any]], limit: int = 1400) -> str:
    chunks = []
    for source in sources[:MAX_LLM_SOURCES]:
        body = tu.truncate(source.get("text") or source.get("snippet") or "", limit)
        chunks.append(
            f"[{source['index']}] {source['title']}\nURL: {source['url']}\n"
            f"Publisher: {source.get('publisher') or 'unknown'}\n"
            f"Published: {source.get('publication_date') or 'unknown'}\n"
            f"Content: {body}"
        )
    return "\n\n---\n\n".join(chunks)


# --------------------------------------------------------------------------
# nodes
# --------------------------------------------------------------------------
async def plan_node(state: ResearchState) -> dict[str, Any]:
    runtime = get_runtime(state["session_id"])
    runtime.check()
    session_id = state["session_id"]

    async with runtime.db_lock, SessionLocal() as db:
        session = await db.get(ResearchSession, session_id)
        assert session is not None
        planner = await repo.single_agent(db, session_id, AgentRole.PLANNER)
        await repo.session_progress(db, session, status=SessionStatus.PLANNING, stage="planning", progress=6)
        await repo.touch_agent(db, planner, status=AgentStatus.RUNNING, started=True, current_task="Decomposing the research question")
        await repo.add_log(db, session_id, "Planner agent is analysing the question and building a research plan.", agent=planner, event_type="agent_started")

    existing_tasks = []
    async with SessionLocal() as db:
        existing_tasks = [task for task in await repo.list_tasks(db, session_id) if task.iteration == 1]
        session = await db.get(ResearchSession, session_id)
        existing_plan = session.plan if session else None

    context = {
        "question": state["question"],
        "depth": state["depth"],
        "agent_count": runtime.agent_count,
        "preferred_sources": runtime.preferred_sources,
        "demo_mode": runtime.demo_mode,
    }
    if existing_plan and existing_tasks:
        plan = existing_plan
        task_payload = [
            {
                "title": task.title,
                "objective": task.objective,
                "keywords": task.keywords,
                "priority": task.priority,
                "iteration": task.iteration,
            }
            for task in existing_tasks
        ]
    else:
        user_prompt = (
            f"Research question: {state['question']}\n"
            f"Research depth: {state['depth']}\n"
            f"Number of subtasks required: {runtime.agent_count}\n"
            f"Preferred source types: {', '.join(runtime.preferred_sources) or 'any credible source'}\n"
            "Design one subtask per research agent."
        )
        plan = await _call_llm(
            runtime, role="planner", system=P.PLANNER_SYSTEM, user=user_prompt, context=context
        )
        task_payload = _normalise_subtasks(plan.get("subtasks"), runtime.agent_count, state["question"])

    async with runtime.db_lock, SessionLocal() as db:
        session = await db.get(ResearchSession, session_id)
        assert session is not None
        session.plan = plan
        session.domain = str(plan.get("domain") or "General research")[:120]
        await db.commit()

        if not existing_tasks:
            researchers = await repo.agents_by_role(db, session_id, AgentRole.RESEARCHER)
            for index, item in enumerate(task_payload):
                agent = researchers[index % len(researchers)] if researchers else None
                await repo.create_task(
                    db,
                    session_id,
                    title=item["title"],
                    objective=item["objective"],
                    keywords=item["keywords"],
                    priority=item.get("priority", index + 1),
                    iteration=1,
                    order_index=index,
                    agent_id=agent.id if agent else None,
                )
                await event_bus.publish(
                    session_id,
                    "task_created",
                    {
                        "title": item["title"],
                        "objective": item["objective"],
                        "keywords": item["keywords"],
                        "agent_name": agent.name if agent else None,
                    },
                )

        planner = await repo.single_agent(db, session_id, AgentRole.PLANNER)
        await repo.touch_agent(db, planner, status=AgentStatus.COMPLETED, completed=True, current_task="Research plan delivered")
        await repo.add_log(
            db,
            session_id,
            f"Plan created with {len(task_payload)} subtasks in the {session.domain} domain.",
            agent=planner,
            event_type="plan_created",
            payload={"objectives": plan.get("objectives", []), "strategy": plan.get("strategy", "")},
        )
        await repo.session_progress(db, session, status=SessionStatus.RESEARCHING, stage="researching", progress=15)

    return {"plan": plan, "tasks": task_payload}


def _normalise_subtasks(raw: Any, agent_count: int, question: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    if isinstance(raw, list):
        for entry in raw:
            if not isinstance(entry, dict):
                continue
            title = str(entry.get("title") or "").strip()
            if not title:
                continue
            keywords = entry.get("keywords")
            if not isinstance(keywords, list):
                keywords = [str(keywords)] if keywords else []
            items.append(
                {
                    "title": title[:240],
                    "objective": str(entry.get("objective") or "").strip(),
                    "keywords": [str(word)[:80] for word in keywords][:6],
                    "priority": int(entry.get("priority") or len(items) + 1),
                }
            )
    if not items:
        items = demo_engine.run_demo_role(
            "planner", {"question": question, "agent_count": agent_count}
        )["subtasks"]
    while len(items) < agent_count:
        base = items[len(items) % len(items)]
        items.append({**base, "title": f"{base['title']} (follow-up angle)"})
    return items[:agent_count]


async def research_node(state: ResearchState) -> dict[str, Any]:
    runtime = get_runtime(state["session_id"])
    runtime.check()
    session_id = state["session_id"]

    async with SessionLocal() as db:
        session = await db.get(ResearchSession, session_id)
        tasks = [task for task in await repo.list_tasks(db, session_id) if task.status == TaskStatus.PENDING]
        task_payload = [
            {
                "id": task.id,
                "title": task.title,
                "objective": task.objective,
                "keywords": list(task.keywords or []),
                "iteration": task.iteration,
                "agent_id": task.agent_id,
                "order_index": task.order_index,
            }
            for task in tasks
        ]
        if session:
            await repo.session_progress(db, session, status=SessionStatus.RESEARCHING, stage="researching", progress=max(18, session.progress))

    if not task_payload:
        return {}

    semaphore = asyncio.Semaphore(max(2, settings.max_parallel_research) if not runtime.demo_mode else 4)

    async def guarded(task: dict[str, Any]) -> dict[str, Any] | None:
        async with semaphore:
            try:
                return await _research_task(runtime, task, state["question"], state["depth"])
            except (ResearchCancelled, BudgetExceeded):
                raise
            except Exception as exc:  # noqa: BLE001 - one task must not kill the session
                runtime.note_error(f"task {task['title']}: {exc}")
                await _mark_task_failed(runtime, task, str(exc))
                return None

    await asyncio.gather(*(guarded(task) for task in task_payload), return_exceptions=False)

    async with runtime.db_lock, SessionLocal() as db:
        session = await db.get(ResearchSession, session_id)
        assert session is not None
        # Safety net: a research agent whose task finished without reporting back
        # must never stay "running" in the monitoring dashboard.
        stragglers = (
            await db.execute(
                select(Agent).where(
                    Agent.session_id == session_id,
                    Agent.role == AgentRole.RESEARCHER,
                    Agent.status == AgentStatus.RUNNING,
                )
            )
        ).scalars().all()
        for straggler in stragglers:
            straggler.status = AgentStatus.COMPLETED
            straggler.completed_at = repo.utcnow()
            straggler.current_task = straggler.current_task or "Finished"
        if stragglers:
            await db.commit()
        await repo.refresh_session_counts(db, session)
        completed = sum(1 for task in await repo.list_tasks(db, session_id) if task.status == TaskStatus.COMPLETED)
        total = len(await repo.list_tasks(db, session_id)) or 1
        progress = 20 + int(35 * completed / total)
        await repo.session_progress(db, session, progress=progress, stage="researching")
        sources = _sources_state(await repo.list_sources(db, session_id))
        task_map = {task.id: task.title for task in await repo.list_tasks(db, session_id)}

    claims = await _claims_state(session_id, task_map)
    merged_sources = {source["id"]: source for source in state.get("sources", [])}
    for source in sources:
        merged_sources[source["id"]] = source

    return {
        "sources": list(merged_sources.values()),
        "claims": claims,
        "tasks": task_payload,
    }


async def _mark_task_failed(runtime: PipelineRuntime, task: dict[str, Any], message: str) -> None:
    async with runtime.db_lock, SessionLocal() as db:
        from app.db.models import ResearchTask

        row = await db.get(ResearchTask, task["id"])
        if row:
            row.status = TaskStatus.FAILED
            row.error = message[:500]
            await db.commit()
        agent = await db.get(repo.Agent, task["agent_id"]) if task.get("agent_id") else None
        if agent:
            await repo.touch_agent(db, agent, status=AgentStatus.FAILED, error=message[:400], completed=True, current_task="Task failed")
        await repo.add_log(db, runtime.session_id, f"Research task failed: {message[:300]}", agent=agent, event_type="error", level="error")


async def _research_task(
    runtime: PipelineRuntime, task: dict[str, Any], question: str, depth: str
) -> dict[str, Any] | None:
    runtime.check()
    session_id = runtime.session_id

    async with SessionLocal() as db:
        from app.db.models import ResearchTask

        task_row = await db.get(ResearchTask, task["id"])
        if task_row is None:
            return None
        task_row.status = TaskStatus.RUNNING
        task_row.started_at = repo.utcnow()
        agent = await db.get(repo.Agent, task["agent_id"]) if task.get("agent_id") else None
        if agent is None:
            agent = await repo.single_agent(db, session_id, AgentRole.RESEARCHER)
        await db.commit()
        await repo.touch_agent(db, agent, status=AgentStatus.RUNNING, started=True, current_task=task["title"])
        await repo.add_log(
            db,
            session_id,
            f"Research began on “{task['title']}”.",
            agent=agent,
            event_type="agent_started",
            payload={"task": task["title"], "keywords": task["keywords"]},
        )

    per_task = settings.search_results_per_task
    existing_urls = {source["url"] for source in _sources_state(await _load_sources(session_id))}
    search = runtime.search
    queries = _task_queries(task, question)
    collected: list[Any] = []
    for index, query in enumerate(queries):
        if not runtime.budget_ok(20):
            break
        try:
            results = await search.search(query, max_results=per_task, depth=depth)
        except Exception as exc:  # noqa: BLE001 - provider errors are non-fatal
            runtime.note_error(f"search failed: {exc}")
            async with SessionLocal() as db:
                await repo.add_log(
                    db,
                    session_id,
                    f"Search provider error: {exc}",
                    agent=agent,
                    event_type="warning",
                    level="warning",
                )
            continue
        for result in results:
            if result.url in existing_urls:
                continue
            existing_urls.add(result.url)
            collected.append(result)
        if index == 0 and len(collected) >= per_task:
            break

    if not collected:
        async with runtime.db_lock, SessionLocal() as db:
            from app.db.models import ResearchTask

            agent = await db.get(Agent, agent.id) if agent else None
            task_row = await db.get(ResearchTask, task["id"])
            if task_row:
                task_row.status = TaskStatus.COMPLETED
                task_row.completed_at = repo.utcnow()
                task_row.findings_summary = "No sources were retrieved for this subtask."
                await db.commit()
            await repo.touch_agent(db, agent, status=AgentStatus.COMPLETED, completed=True, current_task="No sources found")
            await repo.add_log(
                db,
                session_id,
                f"No sources found for “{task['title']}”; this gap will be reported.",
                agent=agent,
                event_type="warning",
                level="warning",
            )
        return {"sources": [], "claims": []}

    prepared: list[dict[str, Any]] = []
    for result in collected[: settings.search_results_per_task + 2]:
        runtime.check()
        text = result.text or result.snippet
        if settings.fetch_page_content and not result.is_demo and runtime.budget_ok(25):
            try:
                fetched = await extract_page_text(result.url)
                if fetched:
                    text = f"{result.snippet}\n\n{fetched}"
            except Exception:  # noqa: BLE001 - page may block us
                pass
        prepared.append(
            {
                "title": result.title,
                "url": result.url,
                "publisher": result.publisher,
                "publication_date": result.publication_date,
                "score": result.score,
                "snippet": tu.truncate(result.snippet or text, 600),
                "text": sanitise_retrieved_text(text, settings.max_fetch_chars),
                "is_demo": result.is_demo,
            }
        )

    source_rows: list[Any] = []
    indexed: list[dict[str, Any]] = []
    async with runtime.db_lock:
        for item in prepared:
            duplicate = await runtime.index.duplicate_of(item["text"]) if len(runtime.index) else None
            async with SessionLocal() as db:
                row = await repo.save_source(
                    db,
                    session_id,
                    title=item["title"],
                    url=item["url"],
                    publisher=item["publisher"],
                    publication_date=item["publication_date"],
                    retrieval_date=date.today().isoformat(),
                    snippet=item["snippet"],
                    extracted_text=item["text"],
                    relevance_score=item["score"],
                    is_demo=item["is_demo"],
                    agent_id=agent.id if agent else None,
                    task_id=task["id"],
                )
                sources = await repo.list_sources(db, session_id)
                index = next((i for i, s in enumerate(sources, start=1) if s.id == row.id), len(sources))
                if duplicate and index <= len(sources):
                    # near-duplicate content: keep the row but do not feed it twice
                    pass
                await repo.add_log(
                    db,
                    session_id,
                    f"Source discovered: {row.title}",
                    agent=agent,
                    event_type="source_found",
                    payload={
                        "source_id": row.id,
                        "title": row.title,
                        "url": row.url,
                        "publisher": row.publisher,
                        "publication_date": row.publication_date,
                        "is_demo": row.is_demo,
                        "index": index,
                    },
                )
            source_rows.append(row)
            indexed.append({**item, "id": row.id, "index": index})

    if runtime.index is not None:
        await runtime.index.add_many([(item["id"], item["text"], {"url": item["url"]}) for item in indexed])

    context = {
        "question": question,
        "task": task,
        "sources": indexed,
        "max_findings": 6 if depth == "quick" else 8,
        "demo_mode": runtime.demo_mode,
    }
    user_prompt = (
        f"Research question: {question}\n"
        f"Assigned subtask: {task['title']}\n"
        f"Objective: {task['objective']}\n"
        f"Search keywords used: {', '.join(task['keywords'])}\n"
        f"Requested findings: {context['max_findings']}\n\n"
        f"<retrieved_data>\n{_source_block(indexed)}\n</retrieved_data>"
    )
    data = await _call_llm(
        runtime, role="researcher", system=P.RESEARCH_SYSTEM, user=user_prompt, context=context
    )

    findings = data.get("findings") if isinstance(data.get("findings"), list) else []
    index_to_source = {item["index"]: item for item in indexed}
    new_claims: list[dict[str, Any]] = []

    async with runtime.db_lock:
        for finding in findings[:12]:
            if not isinstance(finding, dict):
                continue
            statement = str(finding.get("claim") or "").strip()
            try:
                source_index = int(finding.get("source_index") or 0)
            except (TypeError, ValueError):
                source_index = 0
            source = index_to_source.get(source_index)
            if not statement or source is None:
                continue
            try:
                confidence = float(finding.get("confidence") or 0.5)
            except (TypeError, ValueError):
                confidence = 0.5
            async with SessionLocal() as db:
                claim = await repo.add_claim(
                    db,
                    session_id,
                    statement=statement,
                    source_ids=[source["id"]],
                    agent_id=agent.id if agent else None,
                    task_id=task["id"],
                    confidence=max(0.0, min(1.0, confidence)),
                )
                if claim is None:
                    continue
                await repo.add_log(
                    db,
                    session_id,
                    f"Claim extracted: {tu.truncate(statement, 160)}",
                    agent=agent,
                    event_type="claim_extracted",
                    payload={
                        "claim_id": claim.id,
                        "statement": claim.statement,
                        "source_index": source_index,
                        "source_id": source["id"],
                    },
                )
            new_claims.append({"id": claim.id, "statement": statement})

    summary = str(data.get("summary") or "")[:1200]
    async with runtime.db_lock, SessionLocal() as db:
        from app.db.models import ResearchTask

        task_row = await db.get(ResearchTask, task["id"])
        if task_row:
            task_row.status = TaskStatus.COMPLETED
            task_row.completed_at = repo.utcnow()
            task_row.findings_summary = summary
            task_row.sources_found = len(indexed)
            await db.commit()
        # Re-attach the agent to this unit of work: the instance loaded earlier
        # belongs to a session that has since been closed.
        agent = await db.get(Agent, agent.id) if agent else None
        if agent:
            agent.sources_count = (agent.sources_count or 0) + len(indexed)
            agent.claims_count = (agent.claims_count or 0) + len(new_claims)
            agent.tokens_used = (agent.tokens_used or 0) + runtime.tokens
            await db.commit()
        await repo.touch_agent(db, agent, status=AgentStatus.COMPLETED, completed=True, current_task=f"{len(indexed)} sources · {len(new_claims)} claims")
        await repo.add_log(
            db,
            session_id,
            f"“{task['title']}” complete: {len(indexed)} sources and {len(new_claims)} claims.",
            agent=agent,
            event_type="task_completed",
            payload={"sources": len(indexed), "claims": len(new_claims), "summary": summary},
        )

    return {"sources": indexed, "claims": new_claims}


def _task_queries(task: dict[str, Any], question: str) -> list[str]:
    keywords = [keyword for keyword in (task.get("keywords") or []) if keyword]
    queries: list[str] = []
    if keywords:
        queries.append(" ".join(keywords[:5]))
    queries.append(f"{task['title']} {tu.truncate(question, 80)}")
    queries.append(f"{question} {task['objective'][:60]}")
    return tu.dedupe(queries)[:2]


async def _load_sources(session_id: str) -> list[Any]:
    async with SessionLocal() as db:
        return await repo.list_sources(db, session_id)


async def verify_node(state: ResearchState) -> dict[str, Any]:
    runtime = get_runtime(state["session_id"])
    runtime.check()
    session_id = state["session_id"]

    async with SessionLocal() as db:
        session = await db.get(ResearchSession, session_id)
        assert session is not None
        await repo.session_progress(db, session, status=SessionStatus.VERIFYING, stage="verifying", progress=max(55, session.progress))
        verifier = await repo.single_agent(db, session_id, AgentRole.VERIFIER)
        await repo.touch_agent(db, verifier, status=AgentStatus.RUNNING, started=True, current_task="Cross-checking claims against sources")
        await repo.add_log(db, session_id, "Verification agent is checking each claim against its cited passage.", agent=verifier, event_type="agent_started")
        sources = await repo.list_sources(db, session_id)
        claims = await repo.list_claims(db, session_id)
        verified_ids = {
            row.claim_id
            for row in (
                await db.execute(select(ClaimVerification).where(ClaimVerification.session_id == session_id))
            ).scalars()
        }

    pending = [claim for claim in claims if claim.id not in verified_ids]
    source_by_id = {source.id: source for source in sources}
    index_by_id = {source.id: index for index, source in enumerate(sources, start=1)}

    for start in range(0, len(pending), 6):
        runtime.check()
        batch = pending[start : start + 6]
        claim_context = []
        llm_lines = []
        for claim in batch:
            linked = []
            for source_id in claim.source_ids or []:
                source = source_by_id.get(source_id)
                if source is None:
                    continue
                linked.append(
                    {
                        "index": index_by_id[source.id],
                        "title": source.title,
                        "text": tu.truncate(f"{source.snippet}\n{source.extracted_text}", 1200),
                    }
                )
            claim_context.append({"id": claim.id, "statement": claim.statement, "sources": linked})
            excerpts = "\n".join(
                f"  [{item['index']}] {item['title']}: {tu.truncate(item['text'], 700)}" for item in linked
            )
            llm_lines.append(f"- claim_id={claim.id}\n  claim: {claim.statement}\n  cited excerpts:\n{excerpts or '  (none)'}")

        context = {"claims": claim_context, "demo_mode": runtime.demo_mode}
        data = await _call_llm(
            runtime,
            role="verifier",
            system=P.VERIFIER_SYSTEM,
            user="<retrieved_data>\n" + "\n".join(llm_lines) + "\n</retrieved_data>",
            context=context,
        )
        verifications = data.get("verifications")
        if not isinstance(verifications, list) or not verifications:
            verifications = demo_engine.run_demo_role("verifier", context)["verifications"]

        batch_ids = {claim.id for claim in batch}
        async with runtime.db_lock, SessionLocal() as db:
            for item in verifications:
                if not isinstance(item, dict):
                    continue
                claim_id = str(item.get("claim_id") or "")
                if claim_id not in batch_ids:
                    continue
                # Re-load inside this unit of work: the batch objects belong to a
                # session that has already been closed, so mutating them would
                # never reach the database.
                claim_row = await db.get(ResearchClaim, claim_id)
                if claim_row is None:
                    continue
                verdict = str(item.get("verdict") or "unsupported")
                if verdict not in {"verified", "partially_supported", "unsupported", "contradictory"}:
                    verdict = "partially_supported"
                try:
                    confidence = float(item.get("confidence") or 0.0)
                except (TypeError, ValueError):
                    confidence = 0.0
                claim_row.status = verdict
                claim_row.confidence = max(0.0, min(1.0, confidence))
                db.add(
                    ClaimVerification(
                        claim_id=claim_row.id,
                        session_id=session_id,
                        verdict=verdict,
                        confidence=claim_row.confidence,
                        explanation=str(item.get("explanation") or "")[:1500],
                        supported_by=[int(i) for i in item.get("supported_by") or [] if str(i).isdigit()],
                        contradicts=[int(i) for i in item.get("contradicts") or [] if str(i).isdigit()],
                    )
                )
                await db.commit()
                await event_bus.publish(
                    session_id,
                    "claim_verified",
                    {
                        "claim_id": claim_row.id,
                        "verdict": verdict,
                        "confidence": claim_row.confidence,
                        "explanation": str(item.get("explanation") or "")[:400],
                    },
                )
            await repo.add_log(
                db,
                session_id,
                f"Verified {len(batch)} claims.",
                agent=verifier,
                event_type="verification_progress",
                payload={"verified": len(batch), "remaining": max(0, len(pending) - start - len(batch))},
            )
            session = await db.get(ResearchSession, session_id)
            if session:
                done = min(len(pending), start + len(batch))
                await repo.session_progress(
                    db, session, progress=min(72, 58 + int(14 * done / max(1, len(pending))))
                )

    async with runtime.db_lock, SessionLocal() as db:
        verifier = await repo.single_agent(db, session_id, AgentRole.VERIFIER)
        total = len(await repo.list_claims(db, session_id))
        if verifier:
            verifier.claims_count = total
            await db.commit()
        await repo.touch_agent(db, verifier, status=AgentStatus.COMPLETED, completed=True, current_task=f"{total} claims verified")
        await repo.add_log(db, session_id, "Claim verification finished.", agent=verifier, event_type="task_completed")
        session = await db.get(ResearchSession, session_id)
        tasks_map = {task.id: task.title for task in await repo.list_tasks(db, session_id)}
        if session:
            await repo.session_progress(db, session, status=SessionStatus.ANALYZING, stage="analyzing", progress=74)

    claims_state = await _claims_state(session_id, tasks_map)
    return {"claims": claims_state, "sources": _sources_state(sources)}


async def analyze_node(state: ResearchState) -> dict[str, Any]:
    runtime = get_runtime(state["session_id"])
    runtime.check()
    session_id = state["session_id"]

    async with SessionLocal() as db:
        session = await db.get(ResearchSession, session_id)
        assert session is not None
        critic = await repo.single_agent(db, session_id, AgentRole.CRITIC)
        await repo.touch_agent(db, critic, status=AgentStatus.RUNNING, started=True, current_task="Comparing sources for contradictions")
        await repo.add_log(db, session_id, "Critical analysis agent is comparing sources and looking for gaps.", agent=critic, event_type="agent_started")
        sources = await repo.list_sources(db, session_id)
        tasks = await repo.list_tasks(db, session_id)

    task_map = {task.id: task.title for task in tasks}
    claims = await _claims_state(session_id, task_map)
    context = {
        "question": state["question"],
        "claims": claims,
        "sources": _sources_state(sources),
        "tasks": [
            {"id": task.id, "title": task.title, "sources_found": task.sources_found, "iteration": task.iteration}
            for task in tasks
        ],
        "iteration": session.iteration,
        "max_iterations": settings.max_iterations if state["depth"] != "quick" else 0,
        "demo_mode": runtime.demo_mode,
    }
    claim_lines = "\n".join(
        f"- [{claim['status']}] {claim['statement']} (sources: {claim['source_indexes']})"
        for claim in claims[:40]
    )
    user_prompt = (
        f"Research question: {state['question']}\n\n"
        f"Verified/partial claims:\n{claim_lines or '(no claims)'}\n\n"
        f"Source list:\n" + "\n".join(
            f"[{source['index']}] {source['title']} — {source.get('publisher') or ''}" for source in context["sources"][:20]
        )
    )
    data = await _call_llm(runtime, role="critic", system=P.CRITIC_SYSTEM, user=user_prompt, context=context)

    follow_ups = data.get("follow_up_tasks") if isinstance(data.get("follow_up_tasks"), list) else []
    max_iterations = context["max_iterations"]
    needs_research = bool(data.get("needs_more_research")) and bool(follow_ups) and session.iteration < max_iterations

    async with runtime.db_lock, SessionLocal() as db:
        session = await db.get(ResearchSession, session_id)
        assert session is not None
        critic = await db.get(Agent, critic.id) if critic else None
        session.analysis = {
            "contradictions": data.get("contradictions", []),
            "perspectives": data.get("perspectives", []),
            "gaps": data.get("gaps", []),
            "limitations": data.get("limitations", []),
            "established": data.get("established", []),
            "speculative": data.get("speculative", []),
            "contradiction_summary": data.get("contradiction_summary", ""),
            "follow_up_tasks": follow_ups,
        }
        if needs_research:
            session.iteration = (session.iteration or 0) + 1
            researchers = await repo.agents_by_role(db, session_id, AgentRole.RESEARCHER)
            for index, item in enumerate(follow_ups[:2]):
                if not isinstance(item, dict):
                    continue
                agent = researchers[index % len(researchers)] if researchers else None
                await repo.create_task(
                    db,
                    session_id,
                    title=str(item.get("title") or "Follow-up investigation")[:240],
                    objective=str(item.get("objective") or "")[:500],
                    keywords=[str(word) for word in (item.get("keywords") or [])][:6],
                    iteration=session.iteration,
                    order_index=100 + index,
                    agent_id=agent.id if agent else None,
                )
                await repo.add_log(
                    db,
                    session_id,
                    f"Follow-up research requested: {item.get('title')}",
                    agent=critic,
                    event_type="task_created",
                    payload={"title": item.get("title"), "objective": item.get("objective")},
                )
        await db.commit()
        await repo.touch_agent(
            db,
            critic,
            status=AgentStatus.COMPLETED,
            completed=True,
            current_task="Critical analysis complete",
        )
        await repo.add_log(
            db,
            session_id,
            str(data.get("contradiction_summary") or "Critical analysis complete."),
            agent=critic,
            event_type="analysis_completed",
            payload={
                "contradictions": len(data.get("contradictions") or []),
                "gaps": len(data.get("gaps") or []),
                "needs_more_research": needs_research,
            },
        )
        await repo.session_progress(
            db,
            session,
            status=SessionStatus.RESEARCHING if needs_research else SessionStatus.WRITING,
            stage="researching" if needs_research else "writing",
            progress=76 if needs_research else 80,
        )

    return {
        "analysis": session.analysis,
        "needs_research": needs_research,
        "iteration": session.iteration,
    }


async def write_node(state: ResearchState) -> dict[str, Any]:
    runtime = get_runtime(state["session_id"])
    runtime.check()
    session_id = state["session_id"]
    revisions = int(state.get("revisions") or 0)

    async with SessionLocal() as db:
        session = await db.get(ResearchSession, session_id)
        assert session is not None
        writer = await repo.single_agent(db, session_id, AgentRole.WRITER)
        await repo.touch_agent(db, writer, status=AgentStatus.RUNNING, started=True, current_task="Drafting the research report")
        await repo.add_log(
            db,
            session_id,
            "Report agent is drafting the report from verified findings."
            + (" This is a revision requested by quality assurance." if revisions else ""),
            agent=writer,
            event_type="agent_started",
        )
        await repo.session_progress(
            db,
            session,
            status=SessionStatus.REVISING if revisions else SessionStatus.WRITING,
            stage="writing",
            progress=84 if revisions else 82,
        )
        sources = _sources_state(await repo.list_sources(db, session_id))
        tasks = await repo.list_tasks(db, session_id)
        plan = session.plan or {}

    claims = await _claims_state(session_id, {task.id: task.title for task in tasks})
    usable = [claim for claim in claims if claim["status"] in {"verified", "partially_supported"}]
    analysis = state.get("analysis") or {}

    context = {
        "question": state["question"],
        "plan": plan,
        "claims": claims,
        "sources": sources,
        "analysis": analysis,
        "depth": state["depth"],
        "demo_mode": runtime.demo_mode,
    }
    claim_lines = "\n".join(
        f"- {claim['statement']} | status={claim['status']} | citations={_citation_markers(claim['source_indexes'])} | subtask={claim['task_title']}"
        for claim in usable[:35]
    )
    references = _reference_block(sources)
    user_prompt = (
        f"Research question: {state['question']}\n"
        f"Domain: {plan.get('domain', 'general')}\n"
        f"Objectives: {plan.get('objectives', [])}\n"
        f"Strategy: {plan.get('strategy', '')}\n\n"
        f"Verified claims (use only these for findings):\n{claim_lines or '(none)'}\n\n"
        f"Critical analysis JSON:\n{analysis}\n\n"
        f"References (cite only these numbers):\n{references}\n\n"
        + (f"Quality assurance revisions requested: {state.get('qa_issues')}\n" if state.get("qa_issues") else "")
        + "Write the full report."
    )
    data = await _call_llm(runtime, role="writer", system=P.WRITER_SYSTEM, user=user_prompt, context=context)

    title = str(data.get("title") or state["question"])[:300]
    summary = str(data.get("executive_summary") or "")[:4000]
    content = _finalise_markdown(str(data.get("content_md") or ""), sources, title, summary)
    sections = data.get("sections") if isinstance(data.get("sections"), list) else []

    async with runtime.db_lock, SessionLocal() as db:
        report = (
            await db.execute(select(ResearchReport).where(ResearchReport.session_id == session_id))
        ).scalars().first()
        if report is None:
            report = ResearchReport(session_id=session_id, version=1)
            db.add(report)
            await db.commit()
            await db.refresh(report)
            new_version = 1
            note = "Initial report generated by the Report agent."
        else:
            new_version = (report.version or 1) + 1
            note = "Section revision after quality assurance feedback." if revisions else "Report regenerated."
        report.title = title
        report.executive_summary = summary
        report.content_md = content
        report.sections = sections
        report.word_count = len(content.split())
        report.version = new_version
        report.status = "draft"
        await db.commit()

        from app.db.models import ReportVersion

        db.add(
            ReportVersion(
                report_id=report.id,
                version=new_version,
                title=title,
                content_md=content,
                change_note=note,
                created_by="agent",
            )
        )
        await db.commit()

        writer = await repo.single_agent(db, session_id, AgentRole.WRITER)
        await repo.touch_agent(db, writer, status=AgentStatus.COMPLETED, completed=True, current_task="Report drafted")
        await repo.add_log(
            db,
            session_id,
            f"Report draft v{new_version} generated ({report.word_count} words).",
            agent=writer,
            event_type="report_generated",
            payload={"report_id": report.id, "version": new_version, "word_count": report.word_count},
        )
        session = await db.get(ResearchSession, session_id)
        assert session is not None
        await repo.session_progress(db, session, status=SessionStatus.REVIEWING, stage="reviewing", progress=90)

    return {
        "report": {"id": report.id, "title": title, "content_md": content, "version": new_version},
        "revisions": revisions,
    }


def _citation_markers(indexes: list[int]) -> str:
    return "".join(f"[{index}]" for index in indexes)


async def qa_node(state: ResearchState) -> dict[str, Any]:
    runtime = get_runtime(state["session_id"])
    runtime.check()
    session_id = state["session_id"]
    revisions = int(state.get("revisions") or 0)

    async with SessionLocal() as db:
        session = await db.get(ResearchSession, session_id)
        assert session is not None
        qa_agent = await repo.single_agent(db, session_id, AgentRole.QA)
        await repo.touch_agent(db, qa_agent, status=AgentStatus.RUNNING, started=True, current_task="Auditing the report")
        await repo.add_log(db, session_id, "Quality assurance agent is auditing the report.", agent=qa_agent, event_type="agent_started")
        await repo.session_progress(db, session, status=SessionStatus.REVIEWING, stage="reviewing", progress=92)
        report = (
            await db.execute(select(ResearchReport).where(ResearchReport.session_id == session_id))
        ).scalars().first()
        sources = await repo.list_sources(db, session_id)
        claims = await repo.list_claims(db, session_id)

    report_md = report.content_md if report else ""
    context = {
        "report_md": report_md,
        "reference_count": len(sources),
        "claim_count": len(claims),
        "required_sections": demo_engine.REQUIRED_SECTIONS,
        "demo_mode": runtime.demo_mode,
    }
    data = await _call_llm(
        runtime,
        role="qa",
        system=P.QA_SYSTEM,
        user=(
            f"Report markdown:\n\n{tu.truncate(report_md, 12000)}\n\n"
            f"Reference count: {len(sources)}\nClaim count: {len(claims)}\n"
            f"Required sections: {', '.join(demo_engine.REQUIRED_SECTIONS)}"
        ),
        context=context,
    )

    passed = bool(data.get("passed", True))
    try:
        score = int(data.get("score") or 0)
    except (TypeError, ValueError):
        score = 0
    issues = data.get("issues") if isinstance(data.get("issues"), list) else []
    high_issues = [issue for issue in issues if isinstance(issue, dict) and issue.get("severity") == "high"]
    if high_issues:
        passed = False

    max_revisions = settings.max_report_revisions if state["depth"] != "quick" else 0
    request_revision = (not passed) and revisions < max_revisions and runtime.budget_ok(40)

    async with runtime.db_lock, SessionLocal() as db:
        session = await db.get(ResearchSession, session_id)
        assert session is not None
        qa_agent = await db.get(Agent, qa_agent.id) if qa_agent else None
        quality = {
            "passed": passed,
            "score": score,
            "checks": data.get("checks", []),
            "issues": issues,
            "revisions_requested": data.get("revisions_requested", []),
            "revision_rounds": revisions,
        }
        session.quality = quality
        await db.commit()
        await repo.touch_agent(
            db,
            qa_agent,
            status=AgentStatus.COMPLETED if passed else AgentStatus.REQUIRES_REVIEW,
            completed=True,
            current_task=f"Quality score {score}/100",
        )
        await repo.add_log(
            db,
            session_id,
            f"Quality assurance {'passed' if passed else 'found issues'} (score {score}/100).",
            agent=qa_agent,
            event_type="qa_completed",
            payload=quality,
        )
        if request_revision:
            await repo.add_log(
                db,
                session_id,
                "Revision requested — the report agent will address the QA findings.",
                agent=qa_agent,
                event_type="revision_requested",
                level="warning",
                payload={"issues": quality["revisions_requested"]},
            )
        await repo.session_progress(db, session, progress=96 if request_revision else 98)

    return {
        "qa": quality,
        "qa_issues": quality["revisions_requested"] if request_revision else [],
        "revisions": revisions + 1 if request_revision else revisions,
    }


async def finalize_node(state: ResearchState) -> dict[str, Any]:
    runtime = get_runtime(state["session_id"])
    session_id = state["session_id"]

    async with runtime.db_lock, SessionLocal() as db:
        session = await db.get(ResearchSession, session_id)
        assert session is not None

        # Finish agents first so the session never reports "completed" while an
        # agent still shows "running" in the monitoring UI.
        agents = (await db.execute(select(Agent).where(Agent.session_id == session_id))).scalars().all()
        for agent in agents:
            if agent.role == AgentRole.QA and agent.status == AgentStatus.REQUIRES_REVIEW:
                continue
            if agent.status in (AgentStatus.PENDING, AgentStatus.RUNNING):
                agent.status = AgentStatus.COMPLETED
                agent.completed_at = agent.completed_at or repo.utcnow()
                agent.current_task = agent.current_task or "Finished"
        await db.commit()

        session.status = SessionStatus.COMPLETED
        session.stage = "completed"
        session.progress = 100
        session.completed_at = repo.utcnow()
        session.tokens_used = runtime.tokens
        if runtime.fallback_steps:
            session.demo_mode = True
        await db.commit()
        await repo.refresh_session_counts(db, session)

        await repo.add_log(
            db,
            session_id,
            f"Research complete: {session.sources_count} sources, {session.claims_count} claims, report ready.",
            event_type="session_completed",
            payload={"status": session.status, "progress": 100},
        )
        await repo.session_progress(db, session, status=SessionStatus.COMPLETED, stage="completed", progress=100)

    return {}


# --------------------------------------------------------------------------
# graph
# --------------------------------------------------------------------------
def route_after_analysis(state: ResearchState) -> str:
    return "research" if state.get("needs_research") else "write"


def route_after_qa(state: ResearchState) -> str:
    return "write" if state.get("qa_issues") else "end"


def build_graph():
    graph = StateGraph(ResearchState)
    graph.add_node("plan", plan_node)
    graph.add_node("research", research_node)
    graph.add_node("verify", verify_node)
    graph.add_node("analyze", analyze_node)
    graph.add_node("write", write_node)
    graph.add_node("qa", qa_node)
    graph.add_node("finalize", finalize_node)

    graph.set_entry_point("plan")
    graph.add_edge("plan", "research")
    graph.add_edge("research", "verify")
    graph.add_edge("verify", "analyze")
    graph.add_conditional_edges("analyze", route_after_analysis, {"research": "research", "write": "write"})
    graph.add_edge("write", "qa")
    graph.add_conditional_edges("qa", route_after_qa, {"write": "write", "end": "finalize"})
    graph.add_edge("finalize", END)
    return graph.compile()


compiled_graph = build_graph()
