"""Shared navigation keeps existing administration reachable and authenticated."""

from __future__ import annotations

import re
import shutil
import subprocess
from collections.abc import Mapping
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import pytest
from fastapi.testclient import TestClient

from kodi_lab.managed.broker import BrokerClient
from kodi_lab.managed.protocol import OperationReply
from tests.web.conftest import login


def test_entry_routes_link_to_the_fresh_managed_workflow(client: TestClient) -> None:
    login(client)
    assert client.get("/login", follow_redirects=False).headers["location"] == "/kodi"
    response = client.get("/")
    assert response.status_code == 200
    links = Links()
    links.feed(response.text)
    assert {"/kodi", "/managed-kodi", "/runtimes"} <= links.destinations
    assert "/managed-instances" not in links.destinations
    assert "app.js" not in response.text


def test_navigation_compatibility_and_keyboard_dom() -> None:
    node = shutil.which("node")
    assert node is not None, "Node is required for navigation behavior checks"
    subprocess.run(
        [node, str(Path(__file__).with_name("navigation_harness.cjs"))],
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    )


class Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.destinations: set[str] = set()
        self.ids: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "a" and attributes.get("href"):
            self.destinations.add(str(attributes["href"]))
        if attributes.get("id"):
            self.ids.add(str(attributes["id"]))


@pytest.mark.parametrize(
    "path", ["/kodi", "/managed-kodi", "/external-kodi", "/development", "/settings"]
)
def test_landing_pages_keep_existing_authentication(
    client: TestClient, path: str
) -> None:
    response = client.get(path, follow_redirects=False)
    assert response.status_code == (303 if path == "/kodi" else 401)
    if path == "/kodi":
        assert response.headers["location"] == "/login"
    login(client)
    response = client.get(path)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert "frame-ancestors" in response.headers["content-security-policy"]
    assert client.post(path).status_code == 405


@pytest.mark.parametrize(
    ("path", "active"),
    [
        ("/", "/kodi"),
        ("/kodi", "/kodi"),
        ("/managed-kodi", "/managed-kodi"),
        ("/external-kodi", "/external-kodi"),
        ("/add-kodi", "/external-kodi"),
        ("/production-targets", "/external-kodi"),
        ("/mcp-clients", "/mcp-clients"),
        ("/media-review", "/media-review"),
        ("/development", "/settings"),
        ("/external-targets", "/external-kodi"),
        ("/pair-kodi", "/external-kodi"),
        ("/runtimes", "/settings"),
        ("/development-sources", "/settings"),
        ("/agent-workspaces", "/settings"),
        ("/settings", "/settings"),
        ("/kodi-repository", "/settings"),
    ],
)
def test_shared_navigation_and_sign_out_on_existing_pages(
    client: TestClient, path: str, active: str
) -> None:
    csrf = login(client)
    response = client.get(path)
    assert response.status_code == 200
    html = response.text
    navigation = re.search(r'<nav id="admin-navigation".*?</nav>', html, re.S)
    assert navigation is not None
    assert re.findall(r'<a[^>]*href="([^"]+)"', navigation.group()) == [
        "/managed-kodi",
        "/external-kodi",
        "/mcp-clients",
        "/media-review",
        "/settings",
    ]
    header = html.split("</header>", 1)[0]
    assert re.findall(r'<a[^>]*href="([^"]+)" aria-current="page"', header) == [active]
    assert 'aria-controls="admin-navigation"' in html
    assert 'href="#main-content"' in html
    assert '<main id="main-content" tabindex="-1"' in html
    assert 'action="/logout"' in navigation.group()
    assert f'name="csrf_token" value="{csrf}"' in navigation.group()
    assert html.count("navigation.js") == 1
    assert html.count("<main ") == 1


def test_grouped_links_resolve_including_fragments(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = BrokerClient.request

    def request(
        broker: BrokerClient, actor: str, command: str, args: Mapping[str, str]
    ) -> OperationReply:
        if command != "runtime_retirement_review":
            return original(broker, actor, command, args)
        assert actor == "admin" and args["generation"] == "omega"
        return {
            "result": {"state": "available", "working_profile": False},
            "elapsed_seconds": 0,
        }

    monkeypatch.setattr(BrokerClient, "request", request)
    login(client)
    destinations: set[str] = set()
    for path in [
        "/",
        "/kodi",
        "/managed-kodi",
        "/external-kodi",
        "/production-targets",
        "/external-targets",
        "/development",
        "/settings",
    ]:
        links = Links()
        links.feed(client.get(path).text)
        destinations.update(urljoin(path, link) for link in links.destinations)
    assert {
        "/add-kodi?mode=home",
        "/production-targets",
        "/external-targets",
        "/mcp-clients",
        "/runtimes",
        "/kodi-repository",
        "/development-sources",
        "/agent-workspaces",
        "/production-targets#reviewed-bridge-builds",
    } <= destinations
    for destination in sorted(destinations):
        url = urlsplit(destination)
        assert not url.netloc
        response = client.get(url._replace(fragment="").geturl())
        assert response.status_code == 200, destination
        if url.fragment:
            links = Links()
            links.feed(response.text)
            assert url.fragment in links.ids, destination


def test_navigation_landing_priorities_and_unique_destinations(
    client: TestClient,
) -> None:
    login(client)
    for path in ["/development", "/settings"]:
        content = client.get(path).text.split("<main ", 1)[1]
        destinations = re.findall(r'<a[^>]+href="([^"]+)"', content)
        assert len(destinations) == len(set(destinations))
    development = client.get("/development").text
    primary, secondary = development.split('<details class="navigation-group">', 1)
    assert 'href="/managed-kodi"' in primary
    for destination in [
        "/development-sources",
        "/agent-workspaces",
    ]:
        assert f'href="{destination}"' in secondary
    settings = client.get("/settings").text
    assert "Access &amp; Security" in settings
    assert "Managed Kodi Maintenance" in settings
    assert "Repositories &amp; Historical Records" in settings
    assert settings.index(
        'href="/production-targets#global-mutation-control"'
    ) < settings.index('<details class="navigation-group">')
