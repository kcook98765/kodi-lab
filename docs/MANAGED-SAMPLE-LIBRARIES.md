# Managed sample libraries

A sample pack supplies short synthetic playable files for add-on and skin
testing. Importing a pack makes its media available to the site. A working
profile needs an explicit pack selection and native library scan. Kodi keeps
its database, artwork, watched flags and playback resume state in that
profile.

## Set up an optional library

Open **Managed Kodi → Sample library**. Prepare a stopped working profile,
then choose **None**, **Realistic Small**, or **Offline test library**.
**Set up library** generates the selected pack locally the first time and
selects it for that stopped profile. Use **Additional sizes and storage**
for Medium, Large, the exact inventory and removal. First-run Essential
links to the same page.

Generation uses the packaged broker's existing FFmpeg. It needs no
developer checkout, metadata credential, private repository or internet
access. The optional Realistic Small, Medium and Large recipes contain
20/30, 75/175 and 250/750 movie/episode entries. All generated videos in
one tree share the same synthetic clip. Sealed imports store each path
as ordinary media, with exact logical totals in Storage & Maintenance.
The independent offline fixture uses fictional NFOs. It includes no
posters or provider data.

Start mounts selected media read-only. Follow **Finish setup in Kodi** on
Managed Kodi or ask an authorized agent to perform the same native steps.
For a realistic scan, explicitly allow network access before Start and
disable it after scanning and viewing artwork. **Check library** verifies
that the expected media was added, checks provider IDs when the paths
specify them, and checks representative cached art when available.
An incomplete scan and an unconfirmed check have separate results.
After restoring isolation, verify the cached library by browsing it.

The built-in online catalog stores independently selected Wikidata
factual titles, dates, entity references and TMDb IDs. Playback media is
FFmpeg-generated. Kodi retrieves provider plots, cast and artwork locally
during authorized setup. Keep provider data in the local Kodi profile.
TMDb calls for source attribution for non-commercial use of its data and
images and a commercial license for commercial use. Review the terms and
applicable artwork rights before sharing provider-derived material. The
stock scraper workflow needs no personal TMDb or OMDb key.
[Wikidata licensing](https://www.wikidata.org/wiki/Wikidata:Licensing)
· [TMDb attribution](https://developer.themoviedb.org/docs/faq)

## Host generation and import

The existing tool can also make any built-in recipe in a new directory.
For example, run this from a reviewed checkout with FFmpeg installed.

```sh
python3 scripts/generate-alpha-sample.py --recipe small-3 "$PWD/realistic-small"
```

The online recipe uses Kodi's filename provider identifiers. Older scraper
versions that lack identifier support may need manual title matching.
The built-in pack IDs are reserved for the on-site generator. Use a fresh
custom pack ID if you seal a host-generated tree for manual import.
Choose and import that custom ID before populating a profile if you need
the same media pack on several sites. Keep its verified archive and
manifest digest for import at each destination.

## Generate and seal the offline Small pack

Use a checkout of the reviewed Kodi Lab revision and install its locked
development dependencies with `uv sync --locked --dev`. Install FFmpeg with
`libx264` and AAC encoding. Run these commands from the checkout on a filesystem
that supports hardlinks.

```sh
revision=$(git rev-parse HEAD)
python3 scripts/generate-alpha-sample.py "$PWD/small-2-media"
uv run --locked python scripts/build-sample-pack.py \
  "$PWD/small-2-media" small-2-offline "$revision" "$PWD/small-2-offline.zip"
sha256sum small-2-offline.zip
```

The generator makes 20 fictional movies and 30 episodes across five fictional
series. It reuses one 12-second FFmpeg test pattern and quiet sine tone.
Titles, descriptions and the generated NFOs are original fixtures. The pack
contains no third-party artwork, provider metadata or commercial media.
Keep the generator revision, FFmpeg build and ZIP checksum with the pack.
Encoding builds can produce different media digests and archive timestamps
can change the ZIP digest. Keep the exact ZIP for snapshot recovery.

The private Small, Medium and Large fixtures have separate identities. The
real-title manifests and larger archives are optional evaluation fixtures
with no public distribution for this Alpha. Core installation and managed
development work without a sample pack.

Use the saved installer to target the site’s configured Compose project.
From an administrator terminal, import by streaming the reviewed archive:

```sh
installation="$HOME/kodi-lab-install"
python3 "$installation/kodi-lab.py" compose --directory "$installation" -- \
  exec -T -u 1000:1000 broker python -m kodi_lab.managed.sample_media_admin \
  import ARCHIVE_SHA256 < OUTPUT.zip
```

Replace `ARCHIVE_SHA256` and `OUTPUT.zip` with the checksum and ZIP path
above. Confirm the exact pack ID, checksum, movie and episode counts,
variant and logical bytes in **Storage & Maintenance → Sample libraries**.
Store the verified ZIP outside the container for media recovery.

## Apply a pack to a working profile

Prepare and Stop the intended managed generation. Save any wanted checkpoint.
Choose the target generation under the intended sample pack in **Storage &
Maintenance**, then select it. Start via Managed Kodi. The selection applies
to that working profile, and the broker checks the shared pack identity before
mounting it read-only at `/kodi-lab-media/PACK-ID`. The managed page shows
whether the pack is selected or mounted. Mount readiness and library
population have separate outcomes.

The broker adds two source paths under Videos → Files beside existing
sources. In native Kodi, set content for Movies and TV. Choose Movies with
separate movie folders, and choose TV shows for TV. For offline use, select
**Local information only** as the provider for both. For an online scan use
the native scraper approved for the runtime and temporarily enable outbound
network access using the existing administrator setting if needed. Apply
changes and run the native scan. The pack never enables network access or
starts a scan on its own.

For agents, ask the administrator for a mounted sample pack and confirm the
managed status includes its native path. Use the ordinary authorized managed
Kodi navigation controls. Check native library counts against the pack
manifest and exercise playback on a synthetic clip. An online scan measures
provider matching. An offline scan measures reproduction with original local
NFOs. Retain the results under their actual variant.

## Reset, snapshot and replacement

For recovery, retain the managed volume with its exact registered pack
and snapshot, and retain the reviewed runtime image separately. A built-in
recipe can produce a different digest on another system. Snapshot Load
requires the recorded digest, and the manual importer does not accept
built-in pack IDs. Kodi Lab's named snapshot workflow restores within its
site. Sharing a custom media pack does not transfer a populated profile.
See [managed state and recovery](MANAGED-V2-FRESH-INSTALL.md#state-and-recovery).

Stop preserves the profile, database, artwork cache and pack selection. Reset
replaces the profile with a clean baseline and clears the selection. Save
before Reset to retain the database, artwork and pack reference. A saved
snapshot records its runtime image and exact sample-pack manifest identity.
Loading checks both and restores the pack reference, then mounts it on the
next Start.

To switch packs, save a checkpoint if desired, explicitly Reset, then select
the new version for the clean working profile. This keeps old library state
with its own media identity. Working and staged profiles, administrator and
agent snapshots, and container mounts protect a pack from removal. Review and
remove only an unreferenced pack in Storage & Maintenance. A different pack
version is a distinct import and uses a distinct stable path.

## Linux runtime qualification

The reviewed Matrix 19.5, Nexus 20.5 and Omega 21.3 lanes populated the
Small offline library with 20 movies, five shows and 30 episodes. Synthetic
playback returned to idle after Stop. Piers 22 RC2 loaded the same shared
paths and populated the database. Its preview player started the test
clip and exceeded the bounded idle check after Player.Stop. Normal
managed runtime Stop completed. Treat the Piers playback result as a
preview limitation.

The earlier Small online Omega scan matched all 20 movie and five show
provider IDs and all 30 episode keys. Managed import reuses the same media
bytes. Offline results measure original local NFO reproduction.
