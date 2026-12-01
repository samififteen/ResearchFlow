"""Report editing, versioning, regeneration, export and sharing."""

from __future__ import annotations

import json

from tests.conftest import register_user
from tests.helpers import start_session, wait_for_completion

QUESTION = "How do urban heat islands affect electricity demand in dense cities?"


async def _completed_report(client, auth):
    session = await start_session(client, auth["headers"], question=QUESTION, depth="quick", agent_count=2)
    snapshot = await wait_for_completion(client, auth["headers"], session["id"], timeout=150)
    assert snapshot["session"]["status"] == "completed", snapshot["session"].get("error")
    report = await client.get(f"/api/research/{session['id']}/report", headers=auth["headers"])
    assert report.status_code == 200, report.text
    return session["id"], report.json()


async def test_report_read_edit_and_versions(client, auth):
    session_id, report = await _completed_report(client, auth)
    assert report["session"]["id"] == session_id
    assert report["content_md"].strip()
    original_version = report["version"]

    edited = await client.put(
        f"/api/reports/{report['id']}",
        headers=auth["headers"],
        json={
            "title": "Heat islands and electricity demand — edited",
            "content_md": report["content_md"] + "\n\n## Editor note\n\nManually verified numbers.\n",
        },
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["title"].endswith("edited")
    assert edited.json()["version"] == original_version + 1

    versions = await client.get(f"/api/reports/{report['id']}/versions", headers=auth["headers"])
    versions_payload = versions.json()["versions"]
    assert len(versions_payload) >= 2
    assert versions_payload[0]["version"] == edited.json()["version"]
    assert any(version["created_by"] == "user" for version in versions_payload)


async def test_report_regenerate_section(client, auth):
    _, report = await _completed_report(client, auth)
    response = await client.post(
        f"/api/reports/{report['id']}/regenerate",
        headers=auth["headers"],
        json={"section": "Conclusion", "instructions": "Emphasise the uncertainty."},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["version"] > report["version"]
    assert "## Conclusion" in body["content_md"]
    assert "## References" in body["content_md"]


async def test_export_formats(client, auth):
    _, report = await _completed_report(client, auth)

    markdown = await client.get(
        f"/api/reports/{report['id']}/export?format=markdown", headers=auth["headers"]
    )
    assert markdown.status_code == 200
    assert markdown.text.startswith("# ")
    assert "## References" in markdown.text
    assert "attachment" in markdown.headers["content-disposition"]

    structured = await client.get(f"/api/reports/{report['id']}/export?format=json", headers=auth["headers"])
    payload = json.loads(structured.text)
    assert payload["report"]["id"] == report["id"]
    assert isinstance(payload["sources"], list) and payload["sources"]
    assert isinstance(payload["claims"], list) and payload["claims"]

    pdf = await client.get(f"/api/reports/{report['id']}/export?format=pdf", headers=auth["headers"])
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")
    assert pdf.headers["content-type"] == "application/pdf"


async def test_invalid_export_format_rejected(client, auth):
    _, report = await _completed_report(client, auth)
    response = await client.get(f"/api/reports/{report['id']}/export?format=docx", headers=auth["headers"])
    assert response.status_code == 422


async def test_share_link_and_revoke(client, auth):
    _, report = await _completed_report(client, auth)
    created = await client.post(
        f"/api/reports/{report['id']}/share", headers=auth["headers"], json={"access": "link"}
    )
    assert created.status_code == 200, created.text
    share = created.json()
    assert share["token"]
    assert share["url"].endswith(share["token"])

    public = await client.get(f"/api/share/{share['token']}")
    assert public.status_code == 200
    assert public.json()["report"]["id"] == report["id"]
    assert public.json()["share"]["view_count"] == 1

    revoked = await client.delete(
        f"/api/reports/{report['id']}/share/{share['id']}", headers=auth["headers"]
    )
    assert revoked.status_code == 200
    assert (await client.get(f"/api/share/{share['token']}")).status_code == 404


async def test_private_share_is_not_publicly_readable(client, auth):
    _, report = await _completed_report(client, auth)
    created = await client.post(
        f"/api/reports/{report['id']}/share", headers=auth["headers"], json={"access": "private"}
    )
    token = created.json()["token"]
    assert (await client.get(f"/api/share/{token}")).status_code == 404


async def test_report_access_is_scoped_to_owner(client, auth):
    _, report = await _completed_report(client, auth)
    other = await register_user(client, "other-reviewer@example.com")

    assert (
        await client.get(f"/api/reports/{report['id']}/export?format=markdown", headers=other["headers"])
    ).status_code == 403
    assert (
        await client.put(
            f"/api/reports/{report['id']}", headers=other["headers"], json={"title": "Hijacked"}
        )
    ).status_code == 403


async def test_report_missing_before_pipeline_finishes(client, auth):
    session = await start_session(client, auth["headers"], depth="quick", agent_count=1)
    response = await client.get(f"/api/research/{session['id']}/report", headers=auth["headers"])
    assert response.status_code in (404, 200)
    await wait_for_completion(client, auth["headers"], session["id"])
