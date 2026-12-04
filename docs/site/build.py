"""Stage the allowlisted documentation and validate the static site."""

import argparse
import os
import posixpath
import re
import shutil
import subprocess
import sys
from hashlib import sha256
from html.parser import HTMLParser
from importlib.metadata import distribution
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlsplit, urlunsplit

import markdown
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
VISUALS = Path("docs/images/kodi-lab-visuals")
APP_SOURCE = "c528051126110ee7a426e7fe76623a3224df3747"
GUIDES = (
    "index.md",
    "getting-started.md",
    "using-kodi-lab-without-ai.md",
    "development-only.md",
    "production-integration.md",
    "combined-use.md",
    "architecture.md",
    "security-and-privacy.md",
    "reference.md",
    "status.md",
    "technical-resources.md",
    "visual-identity.md",
)
DOCUMENTATION_REFERENCES = {
    Path("docs/CREDENTIAL-VAULT.md"),
    Path("docs/DEVELOPMENT-SETUP.md"),
    Path("docs/KODI-LOGS.md"),
    Path("docs/MANAGED-PUBLIC-REPOSITORY.md"),
    Path("docs/MANAGED-RECORDING.md"),
    Path("docs/MANAGED-V2-FRESH-INSTALL.md"),
    Path("docs/MCP-TOOLS-AND-PERMISSIONS.md"),
    Path("docs/MEDIA-REVIEW.md"),
    Path("docs/qualification/alpha-documentation-baseline.md"),
    Path("docs/MANAGED-MCP-WALKTHROUGH.md"),
    Path("docs/site/EDITORIAL-CHECKLIST.md"),
    Path("CONTRIBUTING.md"),
}
LINK = re.compile(r"\]\(([^)\s]+)\)")
FORBIDDEN = re.compile(
    r"/(?:home|Users)/[\w.-]+/|github_pat_[\w_]{20,}|\b192\.168\.\d+\.\d+"
    r"|\b(?:BEGIN .* PRIVATE KEY|private owner review)\b",
    re.IGNORECASE,
)


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.references = []
        self.missing_alt = 0
        self.remote_repository_widget = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a" and attrs.get("data-md-component") == "source":
            self.remote_repository_widget = True
        if attrs.get("id"):
            self.ids.add(attrs["id"])
        if tag == "a" and attrs.get("name"):
            self.ids.add(attrs["name"])
        if tag == "img" and "alt" not in attrs:
            self.missing_alt += 1
        if tag == "a" and attrs.get("href"):
            self.references.append((False, attrs["href"]))
        if tag in {"img", "script", "iframe"} and attrs.get("src"):
            self.references.append((True, attrs["src"]))
        if tag == "link" and attrs.get("rel") in {"stylesheet", "icon"}:
            self.references.append((True, attrs["href"]))


def read_page(text):
    page = Page()
    page.feed(text)
    return page


def source_map():
    files = {Path("docs/guide") / name: Path(name) for name in GUIDES}
    capture = Path("qualification/bridge-repository-omega-21.3.webp")
    files[Path("docs/images") / capture] = Path("assets") / capture
    for group in ("brand", "architecture"):
        manifest = ROOT / VISUALS / group / "SHA256SUMS"
        for line in manifest.read_text().splitlines():
            digest, raw_name = line.split(maxsplit=1)
            filename = raw_name.removeprefix("./")
            if not re.fullmatch(r"[a-z0-9-]+\.(svg|webp|png|ico)", filename):
                raise ValueError(f"Invalid visual asset path: {filename}")
            source = VISUALS / group / filename
            if sha256((ROOT / source).read_bytes()).hexdigest() != digest:
                raise ValueError(f"Unverified visual asset: {source}")
            files[source] = Path("assets/visuals") / group / filename
    return files


def rewrite_links(text, source, dest, files, repository, revision):
    def rewrite(match):
        raw = urlsplit(match[1])
        if raw.scheme or raw.netloc or not raw.path:
            return match[0]
        target = (ROOT / source.parent / unquote(raw.path)).resolve()
        if not target.is_relative_to(ROOT) or not target.is_file():
            raise ValueError(f"{source}: invalid repository link {match[1]}")
        relative = target.relative_to(ROOT)
        if relative in files:
            mapped = posixpath.relpath(files[relative], dest.parent)
            href = urlunsplit(("", "", mapped, raw.query, raw.fragment))
        else:
            reference_revision = APP_SOURCE
            if relative in DOCUMENTATION_REFERENCES or relative.is_relative_to(VISUALS):
                reference_revision = revision
            href = urlunsplit(
                urlsplit(
                    f"{repository}/blob/{reference_revision}/{relative.as_posix()}"
                )._replace(fragment=raw.fragment)
            )
        return f"]({href})"

    return LINK.sub(rewrite, text)


def stage(source, revision):
    files = source_map()
    config = yaml.safe_load((HERE / "mkdocs.yml").read_text())
    config["extra"] = {"documentation_revision": revision}
    config_path = source / "mkdocs.yml"
    config_path.write_text(yaml.safe_dump(config, sort_keys=False))
    shutil.copytree(HERE / "overrides", source / "overrides")
    content = source / "content"
    for src, dst in files.items():
        dest = content / dst
        dest.parent.mkdir(parents=True, exist_ok=True)
        if src.suffix != ".md":
            shutil.copyfile(ROOT / src, dest)
            continue
        text = (ROOT / src).read_text()
        if FORBIDDEN.search(text):
            raise ValueError(f"{src}: private or review-only content detected")
        text = rewrite_links(text, src, dst, files, config["repo_url"], revision)
        if dst == Path("technical-resources.md"):
            text += f"\nDocumentation source revision for this build is `{revision}`.\n"
        dest.write_text(text)
    for name in ("guide.css", "guide.js"):
        shutil.copyfile(HERE / name, content / "assets" / name)
    return config_path


def validate_repository_readme():
    page = read_page(markdown.markdown((ROOT / "README.md").read_text()))
    if page.missing_alt:
        raise ValueError("README contains an image without alt text")
    for _asset, reference in page.references:
        path = urlsplit(reference)
        if path.scheme or path.netloc or not path.path:
            continue
        target = (ROOT / unquote(path.path)).resolve()
        if not target.is_relative_to(ROOT) or not target.is_file():
            raise ValueError(f"README broken link: {reference}")
        if target.suffix == ".md" and path.fragment:
            html = markdown.markdown(target.read_text(), extensions=["toc"])
            if unquote(path.fragment) not in read_page(html).ids:
                raise ValueError(f"README broken anchor: {reference}")


def write_licenses(output):
    sections = [("Kodi Lab source and artwork", ROOT / "LICENSE")]
    for package in ("mkdocs", "mkdocs-material"):
        installed = distribution(package)
        license_file = next(
            file
            for file in installed.files or ()
            if file.name == "LICENSE" and ".dist-info/licenses" in str(file)
        )
        sections.append((f"{package} {installed.version}", license_file.locate()))
    material = distribution("mkdocs-material")
    for name in ("material", "fontawesome", "octicons", "simple"):
        icon_dir = material.locate_file(f"material/templates/.icons/{name}")
        notice = next(icon_dir.glob("LICENSE*"))
        sections.append((f"Material theme icons: {name}", notice))
    (output / "LICENSES.txt").write_text(
        "\n\n".join(
            f"{title}\n{'=' * len(title)}\n{path.read_text().strip()}"
            for title, path in sections
        )
        + "\n"
    )


def validate_output(output):
    pages = {file: read_page(file.read_text()) for file in output.glob("*.html")}
    checked = 0
    for file, page in pages.items():
        if page.missing_alt:
            raise ValueError(f"{file.name}: image without alt text")
        if page.remote_repository_widget:
            raise ValueError(f"{file.name}: automatic repository metadata requests")
        for asset, reference in page.references:
            url = urlsplit(reference)
            if url.scheme or url.netloc:
                if asset:
                    raise ValueError(f"{file.name}: remote asset {reference}")
                continue
            target = (file.parent / unquote(url.path)).resolve() if url.path else file
            if target == output:
                target = output / "index.html"
            if not target.is_relative_to(output) or not target.is_file():
                raise ValueError(f"{file.name}: invalid output link {reference}")
            if (
                target in pages
                and url.fragment
                and url.fragment not in pages[target].ids
            ):
                raise ValueError(f"{file.name}: invalid output anchor {reference}")
            checked += 1
    for file in output.rglob("*"):
        relative = file.relative_to(output)
        if file.is_symlink() or any(part.startswith(".") for part in relative.parts):
            raise ValueError(f"Unexpected output path: {relative}")
        if (
            file.is_file()
            and file.name not in {"sitemap.xml.gz", "LICENSES.txt"}
            and file.suffix
            not in {
                ".html",
                ".xml",
                ".svg",
                ".css",
                ".js",
                ".json",
                ".map",
                ".png",
                ".webp",
                ".ico",
            }
        ):
            raise ValueError(f"Unexpected output type: {relative}")
        if file.suffix in {".html", ".json"} and FORBIDDEN.search(file.read_text()):
            raise ValueError(f"Private content in output: {relative}")
    print(f"Validated {len(pages)} rendered pages and {checked} local links/assets.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, required=True, help="new output directory"
    )
    options = parser.parse_args()
    output = options.output.resolve()
    if options.output.exists() or options.output.is_symlink():
        parser.error("Choose a new output directory.")
    if not output.parent.is_dir():
        parser.error("Create its parent directory first.")
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    epoch = subprocess.check_output(
        ["git", "show", "-s", "--format=%ct", revision], cwd=ROOT, text=True
    ).strip()
    validate_repository_readme()
    with TemporaryDirectory(prefix="kodi-lab-docs-") as work:
        source = Path(work).resolve()
        config = stage(source, revision)
        rendered = source / "site"
        subprocess.run(
            [sys.executable, "-m", "mkdocs", "build", "--strict", "-f", str(config)],
            check=True,
            env={**os.environ, "SOURCE_DATE_EPOCH": epoch},
        )
        write_licenses(rendered)
        validate_output(rendered)
        shutil.copytree(rendered, output)
    print("Built", output)


if __name__ == "__main__":
    main()
