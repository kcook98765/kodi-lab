# Kodi Lab visual identity

![Kodi Lab flask and wordmark against charcoal and orange/violet ribbons](v01-project-banner.webp)

**Kodi Lab**

Build. Test. Observe. Automate.

Open-source, self-hosted Kodi development and integration.

## Asset selection

| Asset | Use | Recommended alternative text |
| --- | --- | --- |
| [V01 banner source](v01-project-banner.svg) · [WebP](v01-project-banner.webp) | README and documentation landing pages. Keep the 16:9 frame. | Kodi Lab |
| [Flask mark](flask-mark.svg) | Full-size standalone mark. Use with the project name in surrounding text. | Kodi Lab flask and play symbol |
| [Dark lockup](wordmark-dark.svg) · [light lockup](wordmark-light.svg) | Use the matching opaque lockup on charcoal or warm-neutral backgrounds. | Kodi Lab |
| [Icon SVG](icon.svg) · [PNG](icon.png) | Square avatars and navigation icons. Use the simplified mark at 24–128 px. | Kodi Lab, or name the linked destination if the icon is a link |
| [Favicon source](favicon.svg) · [ICO](favicon.ico) | Browser or small icon use. ICO contains 16, 32 and 48 px sizes. | Supply the page title in the document |
| [V12 social preview source](v12-social-preview.svg) · [1280 × 640 PNG](v12-social-preview.png) | Repository link preview. Keep the full 2:1 frame where configurable. | Kodi Lab. Build. Test. Observe. Automate. Open-source, self-hosted Kodi development and integration. |

Use empty alternative text when adjacent accessible text already names a
decorative logo. Repeat the social preview text in surrounding prose when
using the image in a document. Leave at least one-quarter of the flask
body width clear around the mark in new compositions. Keep release metadata
in editable document text.

## Colors and typography

| Role | Dark surfaces | Light surfaces |
| --- | --- | --- |
| Base and ink | Charcoal `#12101E`, warm white `#FFF9F3` | Warm white `#FFF9F3`, plum ink `#21192F` |
| Secondary text | Lavender neutral `#DED5EB` | Muted plum `#564561` |
| Managed and human access | Soft orange `#FFAD60` | Burnt orange `#873C00` |
| Optional client and external integration | Soft violet `#D5A2FF` | Deep violet `#60228E` |
| Decorative gradient | `#FFAB16` → `#FF711C` → `#BD39ED` → `#651AFF` | Reserve the gradient for pictograms and artwork |

Use DejaVu Sans bold for headlines and regular for labels in editable plates.
The SVGs fall back to Arial and then to system sans-serif. The raster exports
preserve the rendered lettering. Use warm white or plum ink for ordinary
text. Use the accessible orange and violet accent values on the matching
surfaces. Accompany color with text, boundaries, line styles and pictograms.
Use solid connections for depicted routes and dashes for optional access or
boundary outlines, with adjacent prose stating what the line represents.

Use the shared 32 px grid and rounded line pictograms for monitors,
packages, layers, control and capture. The canonical flask uses one silhouette
and play triangle. The compact form uses solid liquid, a stronger outline
and fewer details so the triangle remains visible at favicon size.

## Future capture conventions

- **V13 tutorial plates.** Keep callouts editable and combine a number,
  leader and adjacent written explanation. Use orange for the action and
  violet for the result, with non-color labels. Place a genuine sanitized
  capture in the artwork. Keep title, caption and crop replaceable.
- **V14 video thumbnails.** Use a 1280 × 720 canvas with a readable title,
  a replaceable genuine Kodi capture and the canonical wordmark. Reserve
  clear space at the edges and around the lower-right playback overlay.
  Attribute guidance to the project.

## Source and export

Edit `../visual.py` for shared geometry and colors, and `../build_brand.py`
for the brand compositions. Generated SVGs remain editable as vectors and
text. Changes intended for regeneration belong in the builder. All asset
hashes are in [SHA256SUMS](SHA256SUMS).

In an isolated tooling directory, install Node 22 or later and run
`npm install --save-exact playwright@1.65.2` and
`npx playwright install chromium`. Use Python 3.12, Pillow 10.2.0 and
DejaVu Sans regular and bold 2.37. The qualified Linux environment used
Chromium for Testing 156.0.8078.4 and libwebp 1.3.2. Pin the Chromium
build, encoder and system fonts for byte-level reproduction. After intentional
changes, regenerate SHA256SUMS against the revised sources and exports. In the asset
directory (`docs/images/kodi-lab-visuals`), run:

```sh
export NODE_PATH=/absolute/path/to/isolated-tooling/node_modules
export KODI_LAB_VISUAL_CHROMIUM=/absolute/path/to/chrome
scratch="$(mktemp -d)"
python3 build_brand.py
node render.cjs "$scratch" brand
python3 optimize.py "$scratch" brand
(cd brand && sha256sum -c SHA256SUMS)
```

## Provenance and licensing

The original vector geometry and line icons were authored for Kodi Lab and
are proposed under the [repository MIT license](../../../../LICENSE). V01
uses the owner-selected generated concept for the gradient flask, orbit,
wordmark proportions, underline and ribbons. V12 follows the approved social
composition. The vector redraws carry no embedded pixels from the private
reference package, vendor icons, official Kodi logos or proprietary fonts.
The SVGs refer to locally installed font families and distribute no font
software. DejaVu Sans is derived from Bitstream Vera and licensed under the
[DejaVu Fonts terms](https://dejavu-fonts.github.io/License.html).

The original private references, review materials and their provenance
records stay with the owner. Owner approval covers the proposed exports in
this review. The historical public naming/trademark gate and corresponding
source/distribution obligations remain separately tracked. The artwork makes
no Kodi Foundation endorsement claim. [Historical gate](https://github.com/kcook98765/kodi-lab/issues/499)
