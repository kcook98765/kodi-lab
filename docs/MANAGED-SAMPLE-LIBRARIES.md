# Managed sample libraries

A sample pack supplies short synthetic playable files for add-on and skin
testing. Importing a pack makes its media available to the site. A working
profile needs an explicit pack selection and native library scan. Kodi keeps
its database, artwork, watched flags and playback resume state in that
profile.

## Import the reviewed Small pack

Use the private sample-library repository. Keep its exact source commit and
generate or recover the desired pack. The online variant contains only the
synthetic MP4s and expected-title references in the source repository. The
offline variant carries the pack's own original, reproducible NFOs. Use the
native scraper workflow on the online variant and Local information only on
the offline variant.

From a source checkout with the Lab development environment, seal the media
directory using `uv run python scripts/build-sample-pack.py MEDIA small-1 REV
OUTPUT.zip`. Use `small-1-offline` for the offline directory. Retain the ZIP's
SHA-256 and the exact sample-library source commit. The reported checksum binds
the whole archive. Its versioned manifest also hashes each MP4 and NFO.

Use the normal installed deployment bundle and its configured Compose project.
From an administrator terminal, import by streaming the reviewed archive:

```sh
docker compose --profile lab -f compose.release.yaml exec -T -u 1000:1000 broker \
  python -m kodi_lab.managed.sample_media_admin import ARCHIVE_SHA256 < OUTPUT.zip
```

Confirm the exact pack ID, checksum, movie count, episode count, variant and
logical bytes in **Storage & Maintenance → Sample libraries**. Store the
verified ZIP outside the container. It is the recovery input for restoring
media independently of snapshots.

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
