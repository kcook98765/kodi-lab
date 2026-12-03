# Build and stage the documentation site

The source of truth is [the guide set](guide/index.md). The site builds an
explicit selection of those pages and the approved brand and architecture
assets. Historical technical documents stay at their repository paths.
References outside the selection link to the exact application source where
possible. The build verifies the asset hashes and checks the rendered paths,
anchors, local assets and image alternative text.

## Build and preview

Use Python 3.12. The baseline uses MkDocs 1.6.1 (BSD-2-Clause) and Material
9.7.6 (MIT), with every dependency pinned and hashed in
[requirements.lock](site/requirements.lock). Material supplies the keyboard
navigation, color modes, copy controls and local search used in the staged
preview. Fonts, analytics and hosted search services are disabled. The
repository link opens GitHub on request. The theme's automatic repository
metadata requests are disabled. The search index stays on the preview origin. Generated output includes
`LICENSES.txt` for the site, theme and bundled icon sets. Review the
[theme maintenance horizon](https://squidfunk.github.io/mkdocs-material/changelog/)
before changing the pinned toolchain or scheduling a launch. The Markdown
guides and artwork do not depend on Material syntax.

Run from a clean checkout at the intended documentation revision. Choose
a new output directory in the existing preview workspace.

```sh
python3.12 -m venv .venv-docs
.venv-docs/bin/python -m pip install --require-hashes -r docs/site/requirements.lock
.venv-docs/bin/python docs/site/build.py --output /absolute/path/to/new-preview
.venv-docs/bin/python -m http.server --bind 127.0.0.1 --directory /absolute/path/to/new-preview 8765
```

Open `http://127.0.0.1:8765/`. The file view can show pages directly, while
client-side search requires the local HTTP preview. Use search and the theme
switcher, open each guide from the landing page, open one full-size diagram,
and test reading on a narrow screen. The build records the documentation
commit on the [Source status](guide/status.md) page, separate from the
application revision described by the guides.

CI builds the same staged output with read-only repository permissions.
Branch-local links, relative assets and fragments fail the build when broken.
External reference links are reviewed separately so transient remote services
cannot block the deterministic build. Use reviewed configuration references
and keep private source inputs outside the allowlist.

## Public publication process

The checked-in workflow only builds and verifies. Public Pages publication
has a separate owner gate, alongside release and historical naming decisions.
After explicit future authorization, stage the exact approved docs commit and
record its application and release compatibility. Confirm owner acceptance,
then configure **Settings → Pages → GitHub Actions** and a separately reviewed
operator-triggered deployment workflow using the protected `github-pages`
environment. Supply only the checked static output, with `index.html` at its
root. The workflow needs permission for Pages deployment and a short-lived
identity token on the deployment job. Leave checks read-only. Keep deployment
off PRs and ordinary source pushes. Follow the
[GitHub Pages publisher configuration](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site).

After a future authorized launch, check the anonymous site, search, image
paths and three journeys. Verify the exact commit against the staged build.
Retain the last approved site revision for rollback. If an incorrect or
unapproved site is exposed, stop deployment and withdraw it, then restore
only a separately verified approved revision.

## Naming and branding inventory

- Source name and short description for site chrome live in
  [site/mkdocs.yml](site/mkdocs.yml). Staged assets use the canonical mark and
  favicon under [brand](images/kodi-lab-visuals/brand/).
- The landing names and tagline are visible in [README](../README.md) and the
  [site home](guide/index.md). The source/release wording lives on
  [Source status](guide/status.md). Update both entry points and the staged
  banner if the name or approved tagline changes.
- The common SVG geometry, brand text and architecture labels live in
  `images/kodi-lab-visuals/visual.py`, `build_brand.py` and
  `build_architecture.py`. Use their [export procedure](images/kodi-lab-visuals/brand/README.md#source-and-export).
  Edit the source text, regenerate the SVGs and raster exports and refresh
  both manifests. The site reads those paths and manifests directly.
- The guides quote current product UI labels, Bridge/repository display names
  and public URLs. Treat those as product compatibility references. A rename
  of technical identifiers, URLs or package names needs its own migration and
  acceptance. Keep old documentation links or redirects where needed.
- Keep the XHTML/SVG titles, descriptions, alternative text, footer
  attribution and project notices in the name review. The public add-on
  repository and the optional Toolkit are independently named projects.
