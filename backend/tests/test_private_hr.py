import json

from jose import jwt

from app.config import get_settings
from app.services import private_hr

LESSON = "self-presentation"
PRIVATE_URL = f"/api/hr-screening/answers/{LESSON}"
PUBLIC_URL = f"/api/courses/hr-screening/lessons/{LESSON}"
ANSWER = {"question": "Practice prompt", "answer": "SYNTHETIC_PRIVATE_ANSWER"}


async def register(client, email, display_name="Same visible name"):
    response = await client.post(
        "/api/auth/register",
        json={"email": email, "password": "synthetic-test-password", "display_name": display_name},
    )
    assert response.status_code == 201
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    profile = await client.get("/api/auth/me", headers=headers)
    return headers, profile.json()


async def test_answers_are_only_served_to_owner_and_never_public(client, tmp_path, monkeypatch):
    monkeypatch.setattr(private_hr, "PRIVATE_HR_DIR", tmp_path)
    owner, profile = await register(client, "owner@example.com")
    owner_id = profile["id"]
    other, _ = await register(client, "other@example.com")
    path = tmp_path / f"{owner_id}.json"
    groups = {"self-intro": [ANSWER]}
    path.write_text(json.dumps({
        "owner_email": "owner@example.com",
        "owner_created_at": profile["created_at"],
        "lessons": {LESSON: groups},
    }))

    response = await client.get(PRIVATE_URL, headers=owner)
    assert response.json() == groups
    assert response.headers["Cache-Control"] == "private, no-store"
    assert response.headers["Vary"] == "Authorization"
    settings = get_settings()
    for extra in ({}, {"account_created_at": "2000-01-01T00:00:00"}):
        stale_token = jwt.encode(
            {"sub": str(owner_id), **extra}, settings.jwt_secret,
            algorithm=settings.jwt_algorithm,
        )
        stale_header = {"Authorization": f"Bearer {stale_token}"}
        assert (await client.get(PRIVATE_URL, headers=stale_header)).json() == {}
        assert (await client.get("/api/auth/me", headers=stale_header)).status_code == 200

    anonymous = await client.get(PRIVATE_URL)
    assert anonymous.status_code in (401, 403)
    assert ANSWER["answer"] not in anonymous.text
    unauthorised = await client.get(f"{PRIVATE_URL}?user_id={owner_id}", headers=other)
    assert unauthorised.json() == {}
    assert unauthorised.headers["Cache-Control"] == "private, no-store"
    assert (await client.get("/api/hr-screening/answers/behavioral-questions", headers=owner)).json() == {}
    for headers in ({}, owner, other):
        public = await client.get(PUBLIC_URL, headers=headers)
        assert public.status_code == 200
        assert ANSWER["answer"] not in public.text
    search = await client.get("/api/search", params={"q": ANSWER["answer"]}, headers=owner)
    assert search.json()["results"] == []
    slot_search = await client.get("/api/search", params={"q": "self-intro"})
    assert slot_search.json()["results"] == []

    path.unlink()
    assert (await client.get(PRIVATE_URL, headers=owner)).json() == {}


async def test_wrong_owner_and_invalid_file_fail_closed(client, tmp_path, monkeypatch):
    monkeypatch.setattr(private_hr, "PRIVATE_HR_DIR", tmp_path)
    owner, profile = await register(client, "owner@example.com")
    path = tmp_path / f"{profile['id']}.json"
    good = {
        "owner_email": "owner@example.com",
        "owner_created_at": profile["created_at"],
        "lessons": {LESSON: {"self-intro": [ANSWER]}},
    }
    for data in (
        json.dumps({**good, "owner_email": "other@example.com"}),
        json.dumps({**good, "owner_created_at": "2000-01-01T00:00:00"}),
        f'{{"broken": "{ANSWER["answer"]}"',
        "x" * (private_hr.MAX_FILE_BYTES + 1),
    ):
        path.write_text(data)
        response = await client.get(PRIVATE_URL, headers=owner)
        assert response.status_code == 200
        assert response.json() == {}


TECHNICAL_URL = "/api/cheatsheets/python-ai-interview/answers"


async def test_technical_answers_are_account_bound_and_uncacheable(client, tmp_path, monkeypatch):
    monkeypatch.setattr(private_hr, "TECHNICAL_INTERVIEW_DIR", tmp_path)
    owner, profile = await register(client, "owner@example.com")
    other, _ = await register(client, "other@example.com")
    answers = {f"synthetic-question-{i}": ANSWER["answer"] + "я" * 500 for i in range(72)}
    record = {
        "owner_email": "owner@example.com",
        "owner_created_at": profile["created_at"],
        "answers": answers,
    }
    path = tmp_path / f"{profile['id']}.json"
    data = json.dumps(record, ensure_ascii=False).encode("utf-8")
    assert len(data) > private_hr.MAX_FILE_BYTES
    path.write_bytes(data)

    response = await client.get(TECHNICAL_URL, headers=owner)
    assert response.status_code == 200
    assert response.json() == answers
    assert response.headers["Cache-Control"] == "private, no-store"
    assert response.headers["Vary"] == "Authorization"

    response = await client.get(f"{TECHNICAL_URL}?user_id={profile['id']}", headers=other)
    assert response.json() == {}
    assert response.headers["Cache-Control"] == "private, no-store"
    response = await client.get(TECHNICAL_URL)
    assert response.status_code in (401, 403)
    assert ANSWER["answer"] not in response.text

    settings = get_settings()
    for claims in ({}, {"account_created_at": "2000-01-01T00:00:00"}):
        legacy_token = jwt.encode(
            {"sub": str(profile["id"]), **claims}, settings.jwt_secret,
            algorithm=settings.jwt_algorithm,
        )
        assert (await client.get(TECHNICAL_URL, headers={"Authorization": f"Bearer {legacy_token}"})).json() == {}

    for invalid in (
        {**record, "owner_email": "other@example.com"},
        {**record, "owner_created_at": "2000-01-01T00:00:00"},
        {**record, "answers": {"../../unsafe": ANSWER["answer"]}},
    ):
        path.write_text(json.dumps(invalid))
        assert (await client.get(TECHNICAL_URL, headers=owner)).json() == {}

    path.write_bytes(b"x" * (private_hr.MAX_TECHNICAL_FILE_BYTES + 1))
    assert (await client.get(TECHNICAL_URL, headers=owner)).json() == {}
    path.unlink()
    assert (await client.get(TECHNICAL_URL, headers=owner)).json() == {}


AGENT_GUIDE_URL = "/api/cheatsheets/python-ai-interview/agent-guide"


async def test_agent_guide_shows_only_bound_account_its_structured_sections(client, tmp_path, monkeypatch):
    monkeypatch.setattr(private_hr, "AGENT_GUIDE_DIR", tmp_path)
    owner, profile = await register(client, "owner@example.com")
    other, _ = await register(client, "other@example.com")
    sections = [{"heading": "Synthetic heading", "items": [ANSWER]}]
    record = {
        "owner_email": "owner@example.com",
        "owner_created_at": profile["created_at"],
        "sections": sections,
    }
    path = tmp_path / f"{profile['id']}.json"
    path.write_text(json.dumps(record))

    response = await client.get(AGENT_GUIDE_URL, headers=owner)
    assert response.status_code == 200
    assert response.json() == sections
    assert response.headers["Cache-Control"] == "private, no-store"
    assert response.headers["Vary"] == "Authorization"
    response = await client.get(f"{AGENT_GUIDE_URL}?user_id={profile['id']}", headers=other)
    assert response.json() == []
    assert response.headers["Cache-Control"] == "private, no-store"
    response = await client.get(AGENT_GUIDE_URL)
    assert response.status_code in (401, 403)
    assert ANSWER["answer"] not in response.text

    settings = get_settings()
    token = jwt.encode(
        {"sub": str(profile["id"])}, settings.jwt_secret, algorithm=settings.jwt_algorithm,
    )
    assert (await client.get(AGENT_GUIDE_URL, headers={"Authorization": f"Bearer {token}"})).json() == []

    for bad_record in (
        {**record, "owner_email": "other@example.com"},
        {**record, "owner_created_at": "2000-01-01T00:00:00"},
        {**record, "sections": [{"heading": "Synthetic heading", "items": []}]},
    ):
        path.write_text(json.dumps(bad_record))
        assert (await client.get(AGENT_GUIDE_URL, headers=owner)).json() == []
    path.unlink()
    assert (await client.get(AGENT_GUIDE_URL, headers=owner)).json() == []


async def test_resume_cheatsheet_stays_inside_its_account(client, tmp_path, monkeypatch):
    monkeypatch.setattr(private_hr, "RESUME_DIR", tmp_path, raising=False)
    owner, profile = await register(client, "resume-owner@example.com")
    other, _ = await register(client, "resume-other@example.com")
    sections = [{
        "id": "first-topic", "title": "Synthetic topic", "quote": "Synthetic quote",
        "panels": [{"title": "Explanation", "text": "Private synthetic explanation"}],
        "scenarios": [{"title": "Success", "steps": [{
            "from_node": "Client", "to_node": "API", "title": "Read",
            "payload": "GET /tasks/42", "state": "Pending", "why": "Fetch a task",
        }]}],
        "questions": [ANSWER],
        "terms": [ANSWER],
    }]
    record = {
        "owner_email": "resume-owner@example.com",
        "owner_created_at": profile["created_at"],
        "sections": sections,
    }
    path = tmp_path / f"{profile['id']}.json"
    path.write_text(json.dumps(record))
    url = "/api/cheatsheets/my-resume"
    response = await client.get(url, headers=owner)
    assert response.status_code == 200
    assert response.json() == sections
    assert response.headers["Cache-Control"] == "private, no-store"
    assert response.headers["Vary"] == "Authorization"
    assert (await client.get(f"{url}?user_id={profile['id']}", headers=other)).json() == []
    assert (await client.get(url)).status_code in (401, 403)

    token = jwt.encode(
        {"sub": str(profile["id"])}, get_settings().jwt_secret, algorithm=get_settings().jwt_algorithm,
    )
    assert (await client.get(url, headers={"Authorization": f"Bearer {token}"})).json() == []
    path.write_text(json.dumps({**record, "owner_email": "different@example.com"}))
    assert (await client.get(url, headers=owner)).json() == []


async def test_resume_pdf_requires_owner_and_matching_release(client, tmp_path, monkeypatch):
    from hashlib import sha256

    monkeypatch.setattr(private_hr, "RESUME_DIR", tmp_path)
    owner, profile = await register(client, "pdf-owner@example.com")
    other, _ = await register(client, "pdf-other@example.com")
    payload = b"%PDF-1.7\nsynthetic document"
    account = tmp_path / str(profile["id"])
    account.with_suffix(".pdf").write_bytes(payload)
    record = {
        "owner_email": "pdf-owner@example.com",
        "owner_created_at": profile["created_at"],
        "sections": [],
        "pdf_sha256": sha256(payload).hexdigest(),
    }
    account.with_suffix(".json").write_text(json.dumps(record))
    url = "/api/cheatsheets/my-resume/pdf"
    result = await client.get(url, headers=owner)
    assert result.status_code == 200
    assert result.content == payload
    assert result.headers["Content-Type"] == "application/pdf"
    assert result.headers["Content-Disposition"].startswith("attachment;")
    assert result.headers["Cache-Control"] == "private, no-store"
    assert (await client.get(url, headers=other)).status_code == 404
    assert (await client.get(url)).status_code in (401, 403)
    account.with_suffix(".pdf").write_bytes(payload + b"modified")
    assert (await client.get(url, headers=owner)).status_code == 404


async def test_hr_cheatsheet_is_only_available_to_its_bound_owner(client, tmp_path, monkeypatch):
    directory = tmp_path / "hr-screening"
    directory.mkdir()
    monkeypatch.setattr(private_hr, "HR_CHEATSHEET_DIR", directory, raising=False)
    url = "/api/cheatsheets/hr-screening"
    owner, profile = await register(client, "owner@example.com")
    other, _ = await register(client, "other@example.com")
    sheet = {
        "stages": [{"id": 1, "title": "Synthetic section", "questions": [
            {**ANSWER, "id": 1, "priority": "frequent"},
        ]}],
        "notes": ["Synthetic note"],
    }
    record = {"owner_email": "owner@example.com", "owner_created_at": profile["created_at"], **sheet}
    path = directory / f"{profile['id']}.json"
    path.write_text(json.dumps(record))

    result = await client.get(url, headers=owner)
    assert result.status_code == 200
    assert result.json() == sheet
    assert result.headers["Cache-Control"] == "private, no-store"
    assert result.headers["Vary"] == "Authorization"
    assert (await client.get(url)).status_code in (401, 403)
    assert (await client.get(f"{url}?user_id={profile['id']}", headers=other)).json() is None

    settings = get_settings()
    legacy = jwt.encode({"sub": str(profile["id"])}, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    assert (await client.get(url, headers={"Authorization": f"Bearer {legacy}"})).json() is None

    path.write_text(json.dumps({**record, "owner_email": "other@example.com"}))
    assert (await client.get(url, headers=owner)).json() is None
    path.unlink()
    assert (await client.get(url, headers=owner)).json() is None


async def test_interview_resume_and_pdf_are_bound_to_owner_and_digest(client, tmp_path, monkeypatch):
    from hashlib import sha256

    monkeypatch.setattr(private_hr, "INTERVIEW_RESUME_DIR", tmp_path)
    owner, profile = await register(client, "owner@example.com")
    other, _ = await register(client, "other@example.com")
    url = "/api/cheatsheets/python-ai-interview/resume"
    pdf_url = f"{url}/pdf"
    cases = [{"page": 1, "title": "Synthetic case", "priority": "frequent",
              "questions": [ANSWER], "verify": "Synthetic verification note"}]
    pdf = b"%PDF-1.4\nSynthetic private document"
    path = tmp_path / f"{profile['id']}.json"
    pdf_path = path.with_suffix(".pdf")
    record = {"owner_email": "owner@example.com", "owner_created_at": profile["created_at"],
              "cases": cases, "pdf_sha256": sha256(pdf).hexdigest()}
    path.write_text(json.dumps(record))
    pdf_path.write_bytes(pdf)
    result = await client.get(url, headers=owner)
    assert result.status_code == 200
    assert result.json() == {"cases": cases, "pdf": True}
    assert result.headers["Cache-Control"] == "private, no-store"
    assert result.headers["Vary"] == "Authorization"
    result = await client.get(pdf_url, headers=owner)
    assert result.content == pdf
    assert result.headers["Content-Type"] == "application/pdf"
    assert result.headers["Content-Disposition"].startswith("inline;")
    assert result.headers["X-Content-Type-Options"] == "nosniff"
    assert result.headers["Cache-Control"] == "private, no-store"
    assert result.headers["Vary"] == "Authorization"

    settings = get_settings()
    stale = jwt.encode({"sub": str(profile["id"])}, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    for headers in (other, {"Authorization": f"Bearer {stale}"}):
        assert (await client.get(f"{url}?user_id={profile['id']}", headers=headers)).json() is None
        assert (await client.get(pdf_url, headers=headers)).status_code == 404
    for endpoint in (url, pdf_url):
        assert (await client.get(endpoint)).status_code in (401, 403)

    pdf_path.write_bytes(pdf + b"tampered")
    assert (await client.get(url, headers=owner)).json() == {"cases": cases, "pdf": False}
    assert (await client.get(pdf_url, headers=owner)).status_code == 404
    pdf_path.write_bytes(pdf)
    for invalid in (
        {**record, "owner_email": "other@example.com"},
        {**record, "owner_created_at": "2000-01-01T00:00:00"},
        {**record, "cases": [{**cases[0], "page": 9}]},
        {**record, "cases": cases * 2},
    ):
        path.write_text(json.dumps(invalid))
        assert (await client.get(url, headers=owner)).json() is None
        assert (await client.get(pdf_url, headers=owner)).status_code == 404


async def test_mentor_reads_live_interview_materials_with_a_direct_bound_grant(client, tmp_path, monkeypatch):
    from hashlib import sha256

    directories = (
        "INTERVIEW_SHARES_DIR", "HR_CHEATSHEET_DIR", "TECHNICAL_INTERVIEW_DIR",
        "AGENT_GUIDE_DIR", "RESUME_DIR", "INTERVIEW_RESUME_DIR", "PRIVATE_HR_DIR",
        "OPENSPEC_DIR",
    )
    for name in directories:
        directory = tmp_path / name
        directory.mkdir()
        monkeypatch.setattr(private_hr, name, directory)
    owner, profile = await register(client, "owner@example.com")
    mentor, mentor_profile = await register(client, "mentor@example.com")
    other, other_profile = await register(client, "other@example.com")
    binding = {"owner_email": profile["email"], "owner_created_at": profile["created_at"]}
    grant = {
        "owner_email": mentor_profile["email"],
        "owner_created_at": mentor_profile["created_at"],
        "source_user_id": profile["id"],
        "source_email": profile["email"],
        "source_created_at": profile["created_at"],
    }
    grant_path = private_hr.INTERVIEW_SHARES_DIR / f"{mentor_profile['id']}.json"
    grant_path.write_text(json.dumps(grant))
    pdf = b"%PDF-1.4\nSynthetic private export"
    digest = sha256(pdf).hexdigest()
    cases = [{
        "page": 1, "title": "Synthetic case", "priority": "frequent",
        "questions": [ANSWER], "verify": "Synthetic verification",
    }]
    section = {
        "id": "synthetic-case", "title": "Synthetic resume", "quote": "Synthetic quote",
        "panels": [{"title": "Synthetic panel", "text": "Synthetic text"}],
        "scenarios": [], "questions": [ANSWER], "terms": [],
    }
    records = {
        "HR_CHEATSHEET_DIR": {
            "stages": [{"id": 1, "title": "Synthetic stage", "questions": [
                {**ANSWER, "id": 1, "priority": "frequent"},
            ]}], "notes": [],
        },
        "TECHNICAL_INTERVIEW_DIR": {"answers": {"synthetic-question": ANSWER["answer"]}},
        "AGENT_GUIDE_DIR": {"sections": [{"heading": "Synthetic guide", "items": [ANSWER]}]},
        "RESUME_DIR": {"sections": [section], "pdf_sha256": digest},
        "INTERVIEW_RESUME_DIR": {"cases": cases, "pdf_sha256": digest},
        "PRIVATE_HR_DIR": {"lessons": {LESSON: {"self-intro": [ANSWER]}}},
        "OPENSPEC_DIR": {"original_sha256": digest},
    }
    for name, record in records.items():
        path = getattr(private_hr, name) / f"{profile['id']}.json"
        path.write_text(json.dumps({**binding, **record}))
    for name in ("RESUME_DIR", "INTERVIEW_RESUME_DIR", "OPENSPEC_DIR"):
        (getattr(private_hr, name) / f"{profile['id']}.pdf").write_bytes(pdf)

    urls = (
        "/api/cheatsheets/hr-screening", TECHNICAL_URL, AGENT_GUIDE_URL,
        "/api/cheatsheets/my-resume", "/api/cheatsheets/python-ai-interview/resume",
        PRIVATE_URL, "/api/cheatsheets/my-resume/pdf",
        "/api/cheatsheets/python-ai-interview/resume/pdf",
    )
    for url in urls:
        expected = await client.get(url, headers=owner)
        result = await client.get(url, headers=mentor)
        assert result.status_code == expected.status_code == 200
        assert result.content == expected.content
        assert result.headers["Cache-Control"] == "private, no-store"
        assert result.headers["Vary"] == "Authorization"
        assert (await client.get(url)).status_code in (401, 403)
        assert ANSWER["answer"] not in (await client.get(url, headers=other)).text
    assert (await client.get("/api/cheatsheets/my-openspec/pdf", headers=mentor)).status_code == 404
    assert (await client.get("/api/auth/me", headers=mentor)).json()["id"] == mentor_profile["id"]

    # A second grant on the source cannot make a mentor follow another account.
    source_grant = private_hr.INTERVIEW_SHARES_DIR / f"{profile['id']}.json"
    source_grant.write_text(json.dumps({
        **binding, "source_user_id": other_profile["id"],
        "source_email": other_profile["email"], "source_created_at": other_profile["created_at"],
    }))
    assert (await client.get(TECHNICAL_URL, headers=mentor)).json() == records["TECHNICAL_INTERVIEW_DIR"]["answers"]
    source_grant.unlink()

    # Each request reads the current source, and removing the grant revokes the view.
    path = private_hr.TECHNICAL_INTERVIEW_DIR / f"{profile['id']}.json"
    changed = {"synthetic-question": "Updated synthetic answer"}
    path.write_text(json.dumps({**binding, "answers": changed}))
    assert (await client.get(TECHNICAL_URL, headers=mentor)).json() == changed

    settings = get_settings()
    stale_token = jwt.encode(
        {"sub": str(mentor_profile["id"])}, settings.jwt_secret, algorithm=settings.jwt_algorithm,
    )
    stale_header = {"Authorization": f"Bearer {stale_token}"}
    assert (await client.get(TECHNICAL_URL, headers=stale_header)).json() == {}
    assert (await client.get("/api/cheatsheets/my-resume/pdf", headers=stale_header)).status_code == 404
    for invalid in (
        {**grant, "owner_email": "wrong@example.com"},
        {**grant, "owner_created_at": "2000-01-01T00:00:00"},
        {**grant, "source_email": "wrong@example.com"},
        {**grant, "source_created_at": "2000-01-01T00:00:00"},
        {**grant, "source_user_id": 999999},
        {**grant, "source_user_id": -1},
    ):
        grant_path.write_text(json.dumps(invalid))
        for url in urls:
            result = await client.get(url, headers=mentor)
            assert result.status_code in (200, 404)
            assert ANSWER["answer"] not in result.text
            assert "Updated synthetic answer" not in result.text
            if url.endswith("/pdf"):
                assert result.status_code == 404

    grant_path.unlink()
    assert (await client.get(TECHNICAL_URL, headers=mentor)).json() == {}
    assert (await client.get("/api/cheatsheets/my-resume/pdf", headers=mentor)).status_code == 404
