"""Owner review uses exact private copies, distinct from capture storage."""

from __future__ import annotations

import hashlib
import io
import os
import re
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from kodi_lab.application import review_media
from kodi_lab.application.mcp_administration import FULL_LAB_CONTROL_PRESET_ID
from kodi_lab.application.review_media import HEADER, ReviewStore
from kodi_lab.mcp.authorization import McpAuthorizationService
from tests.web.conftest import ORIGIN, login

REVIEW = "application/vnd.kodi-lab.media-review"


@pytest.fixture(autouse=True)
def initialized_data_root(data_root: Path) -> None:
    data_root.mkdir(mode=0o700, exist_ok=True)


def make_png(color: str = "navy") -> bytes:
    with io.BytesIO() as output:
        Image.new("RGB", (48, 32), color).save(output, format="PNG")
        return output.getvalue()


def credential(client: TestClient, managed: bool = True) -> str:
    assert isinstance(client.app, FastAPI)
    service = client.app.state.kodi_lab.mcp_administration
    new = service.create_client(
        display_name=f"Media fixture {uuid4().hex[:10]}",
        preset_id=FULL_LAB_CONTROL_PRESET_ID,
        trusted_managed_lab=managed,
    )
    result = service.issue_credential(new.id)
    return str(result.token)


def headers(
    data: bytes, token: str, name: str, kind: str = "screenshot"
) -> dict[str, str]:
    return {
        "Content-Type": REVIEW,
        "X-Kodi-Lab-Media-SHA256": hashlib.sha256(data).hexdigest(),
        "X-Kodi-Lab-Media-Name": name,
        "X-Kodi-Lab-Media-Kind": kind,
        "Authorization": "Bearer " + token,
    }


def submit(client: TestClient, data: bytes, token: str, name: str) -> str:
    response = client.post("/mcp", headers=headers(data, token, name), content=data)
    assert response.status_code == 200, response.text
    result = response.json()["result"]
    assert result["size"] == len(data)
    assert result["sha256"] == hashlib.sha256(data).hexdigest()
    assert result["path"] == "/media-review/" + result["id"]
    return str(result["id"])


def confirm(client: TestClient, csrf: str, *ids: str) -> str:
    url = "/media-review/actions/preview"
    data = {"csrf_token": csrf, "selected": list(ids)}
    page = client.post(url, data=data, headers=ORIGIN).text
    match = re.search(r'name="token" value="([^"]+)"', page)
    assert match is not None, page
    return match[1]


def test_explicit_share_bindings_and_exact_dedup(client: TestClient) -> None:
    png = make_png()
    instance = credential(client)
    agent_two = credential(client)
    read_only = credential(client, False)
    for path in ("/media-review", "/api/media-review/" + "1" * 32 + "/content"):
        assert client.get(path).status_code == 401
        assert (
            client.get(
                path, headers={"Authorization": "Bearer " + instance}
            ).status_code
            == 401
        )
    assert (
        client.post("/mcp", content=png, headers=headers(png, "", "Image")).status_code
        == 401
    )
    assert (
        client.post(
            "/mcp", content=png, headers=headers(png, read_only, "Image")
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/media-review/actions/delete", data={"csrf_token": "fake", "token": "fake"}
        ).status_code
        == 401
    )
    first = submit(client, png, instance, "Example capture")
    assert submit(client, png, instance, "Retried selection") == first
    second = submit(client, png, agent_two, "Different issuer")
    assert second != first
    start = client.get(
        "/media-review/" + first,
        headers={"Accept": "text/html"},
        follow_redirects=False,
    )
    assert start.headers["location"] == "/login?review=" + first
    login(client)
    assert "Example capture" in client.get("/media-review/" + first).text
    assert client.get("/api/media-review/" + first + "/content").content == png


def test_confirm_exact_batch_with_session_and_same_origin(client: TestClient) -> None:
    png = make_png()
    issuer = credential(client)
    first, second, third = (
        submit(client, png, issuer, "First"),
        submit(client, png, credential(client), "Second"),
        submit(client, png, credential(client), "Third"),
    )
    csrf = login(client)
    selection = confirm(client, csrf, first, second)
    post = "/media-review/actions/delete"
    assert (
        client.post(post, data={"csrf_token": csrf, "token": selection}).status_code
        == 403
    )
    assert first in client.get("/media-review").text
    client.cookies.clear()
    new_csrf = login(client)
    assert (
        client.post(
            post, data={"csrf_token": new_csrf, "token": selection}, headers=ORIGIN
        ).status_code
        == 409
    )
    selection = confirm(client, new_csrf, first, second)
    assert (
        "Cancel"
        in client.post(
            "/media-review/actions/preview",
            headers=ORIGIN,
            data={"csrf_token": new_csrf, "one": first},
        ).text
    )
    assert (
        client.post(
            post,
            data={"csrf_token": new_csrf, "token": selection},
            headers=ORIGIN,
            follow_redirects=False,
        ).status_code
        == 303
    )
    assert client.get("/api/media-review/" + first + "/content").status_code == 404
    assert client.get("/api/media-review/" + second + "/content").status_code == 404
    assert client.get("/api/media-review/" + third + "/content").content == png
    assert (
        client.post(
            post, data={"csrf_token": new_csrf, "token": selection}, headers=ORIGIN
        ).status_code
        == 409
    )


def test_media_range_and_strict_upload_contract(client: TestClient) -> None:
    good = make_png()
    agent = credential(client)
    for payload, kind, name, code in [
        (b"<script>alert(1)</script>", "screenshot", "Spoof", 422),
        (good + b"junk" + good[-12:], "screenshot", "Trailing bytes", 422),
        (b"not a movie", "video", "Spoof video", 422),
        (good, "screenshot", "../secret", 400),
        (good, "screenshot", "a/b", 400),
    ]:
        result = client.post(
            "/mcp", content=payload, headers=headers(payload, agent, name, kind)
        )
        assert result.status_code == code, result.text
    size = headers(good, agent, "Oversize") | {"Content-Length": str(8 * 1024**2 + 1)}
    assert client.post("/mcp", content=good, headers=size).status_code == 413
    created = submit(client, good, agent, "Original")
    login(client)
    path = f"/api/media-review/{created}/content"
    response = client.get(path, headers={"Range": "bytes=2-9"})
    assert response.status_code == 206 and response.content == good[2:10]
    assert response.headers["content-range"] == f"bytes 2-9/{len(good)}"
    assert client.get(path, headers={"Range": "bytes=-5"}).content == good[-5:]
    assert client.get(path, headers={"Range": "bytes=0-1,4-5"}).status_code == 416
    full = client.get(path + "?download=true")
    assert full.headers["content-disposition"] == 'attachment; filename="Original.png"'
    assert full.headers["content-security-policy"] == "sandbox; default-src 'none'"
    assert full.content == good
    assert client.head(path).headers["content-length"] == str(len(good))


def test_filtered_page_survives_detail_and_deletion(client: TestClient) -> None:
    issuer = credential(client)
    identifiers = [
        submit(client, make_png(f"#{index:06x}"), issuer, f"Capture {index}")
        for index in range(14)
    ]
    csrf = login(client)
    index_url = "/media-review?show=screenshots&page=2"
    query = "?show=screenshots&page=2"
    escaped_query = "?show=screenshots&amp;page=2"
    detail_path = f"/media-review/{identifiers[0]}"
    index = client.get(index_url)
    assert detail_path + escaped_query in index.text
    detail = client.get(detail_path + query)
    assert "/media-review" + escaped_query in detail.text
    preview = "/media-review/actions/preview" + query
    delete = "/media-review/actions/delete" + query
    for identifier in identifiers[:2]:
        review = client.post(
            preview, data={"csrf_token": csrf, "one": identifier}, headers=ORIGIN
        )
        assert f'href="/media-review{escaped_query}">Cancel</a>' in review.text
        assert "/media-review/actions/delete" + escaped_query in review.text
        match = re.search(r'name="token" value="([^"]+)"', review.text)
        assert match is not None
        result = client.post(
            delete,
            data={"csrf_token": csrf, "token": match[1]},
            headers=ORIGIN,
            follow_redirects=False,
        )
        assert result.status_code == 303
        assert result.headers["location"] == index_url
    remaining = client.get(index_url)
    assert remaining.url.params["show"] == "screenshots"
    assert remaining.url.params["page"] == "1"
    assert "Capture 2" in remaining.text
    assert identifiers[0] not in remaining.text
    assert identifiers[1] not in remaining.text


def test_interruption_and_last_moment_revocation(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    good = make_png()
    agent = credential(client)
    short = headers(good, agent, "Incomplete") | {"Content-Length": str(len(good) + 1)}
    assert client.post("/mcp", content=good, headers=short).status_code == 400
    checks = iter([5, None])
    monkeypatch.setattr(
        McpAuthorizationService,
        "managed_lab_authority_revision",
        lambda *_: next(checks),
    )
    assert (
        client.post(
            "/mcp", content=good, headers=headers(good, agent, "Withdrawn")
        ).status_code
        == 403
    )
    login(client)
    assert "No review copies yet" in client.get("/media-review").text


def test_capacity_and_admission_are_non_destructive(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    good = make_png()
    agent = credential(client)
    copied = submit(client, good, agent, "Keep")
    monkeypatch.setattr(review_media, "SLOT_LIMIT", 1)
    other = credential(client)
    blocked = client.post("/mcp", content=good, headers=headers(good, other, "Full"))
    assert blocked.status_code == 409 and blocked.json()["code"] == "review_capacity"
    monkeypatch.setattr(
        os,
        "fstatvfs",
        lambda *_: SimpleNamespace(f_frsize=4096, f_bavail=1),
    )
    blocked = client.post("/mcp", content=good, headers=headers(good, other, "Disk"))
    assert blocked.status_code == 507
    login(client)
    assert client.get(f"/api/media-review/{copied}/content").content == good


def test_atomic_store_restart_open_reader_and_exact_delete(tmp_path: Path) -> None:
    import os
    from uuid import uuid4

    good = make_png()
    store = ReviewStore(tmp_path)
    with store.directory(create=True) as directory, store.locked(directory):
        with store.stage(directory, len(good)) as file:
            file.write(good)
        assert store.entries(directory) == []
        with store.stage(directory, len(good)) as file:
            file.write(good)
            asset = store.commit(
                directory,
                file,
                issuer=uuid4(),
                digest=hashlib.sha256(good).hexdigest(),
                size=len(good),
                name="Fixture",
                kind="screenshot",
                check_authority=lambda: None,
            )
    restarted = ReviewStore(tmp_path)
    assert restarted.list() == [asset]
    with restarted.directory() as directory:
        _, reader = restarted.open(directory, asset.id)
        with reader:
            info = os.fstat(reader.fileno())
            restarted.remove({asset.id: (asset.sha256, info.st_dev, info.st_ino)})
            reader.seek(HEADER)
            assert reader.read() == good
    assert restarted.list() == []


def test_delete_form_is_bounded_and_handles_non_ascii(client: TestClient) -> None:
    csrf = login(client)
    path = "/media-review/actions/delete"
    form = ORIGIN | {"Content-Type": "application/x-www-form-urlencoded"}
    oversized = b"csrf_token=" + csrf.encode() + b"&token=" + b"x" * 8192
    assert (
        client.post(
            path, content=iter([oversized[:4096], oversized[4096:]]), headers=form
        ).status_code
        == 413
    )
    assert (
        client.post(path, content="csrf_token=%C3%A9&token=x", headers=form).status_code
        == 403
    )
    assert (
        client.post(
            path, data={"csrf_token": [csrf, csrf], "token": "x"}, headers=ORIGIN
        ).status_code
        == 403
    )
    client.cookies.clear()
    assert client.post(path, content=oversized, headers=form).status_code == 401


def test_retention_policy_preserves_protected_media(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    agent = credential(client)
    protected = submit(client, make_png("red"), agent, "Protected")
    oldest = submit(client, make_png("blue"), agent, "Replace me")
    csrf = login(client)
    assert (
        client.post(
            f"/media-review/{protected}/protection",
            data={"csrf_token": csrf, "pinned": "yes"},
            headers=ORIGIN,
            follow_redirects=False,
        ).status_code
        == 303
    )
    monkeypatch.setattr(review_media, "SLOT_LIMIT", 2)
    assert (
        client.post(
            "/storage-maintenance/media-review/policy",
            data={"csrf_token": csrf, "hours": "0", "at_capacity": "yes"},
            headers=ORIGIN,
            follow_redirects=False,
        ).status_code
        == 303
    )
    invalid = b"not an image"
    assert (
        client.post(
            "/mcp",
            content=invalid,
            headers=headers(invalid, agent, "Invalid"),
        ).status_code
        == 422
    )
    assert client.get(f"/api/media-review/{oldest}/content").status_code == 200
    submit(client, make_png("green"), agent, "Replacement")
    assert client.get(f"/api/media-review/{protected}/content").status_code == 200
    assert client.get(f"/api/media-review/{oldest}/content").status_code == 404


def test_expiry_and_manual_delete_defer_active_review_read(tmp_path: Path) -> None:
    import fcntl
    from datetime import UTC, datetime

    from kodi_lab.application.review_media import ReviewStorageError
    from kodi_lab.media_retention import RetentionPolicy

    store = ReviewStore(tmp_path)
    data = make_png()
    with (
        store.directory(create=True) as directory,
        store.locked(directory),
        store.stage(directory, len(data)) as file,
    ):
        file.write(data)
        asset = store.commit(
            directory,
            file,
            issuer=uuid4(),
            digest=hashlib.sha256(data).hexdigest(),
            size=len(data),
            name="Still",
            kind="screenshot",
            check_authority=lambda: None,
        )
    assert asset.submitted_at < datetime.now(UTC)
    store.set_policy(RetentionPolicy(hours=1, at_capacity=False))
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            "kodi_lab.application.review_media.time.time",
            lambda: asset.submitted_at.timestamp() + 4000,
        )
        with store.directory() as directory:
            _, reader = store.open(directory, asset.id, lock=fcntl.LOCK_SH)
        with reader:
            info = os.fstat(reader.fileno())
            with pytest.raises(ReviewStorageError, match="review_asset_in_use"):
                store.remove({asset.id: (asset.sha256, info.st_dev, info.st_ino)})
            store.expire()
            assert store.list() == [asset]
        store.expire()
    assert store.list() == []
