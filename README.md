# SAQSON BIRTHDAY V5 — Celebration upgrade

This is the upgraded general birthday experience. Each visitor enters their own name, date of birth and 4–12 photos, answers the birthday questions, previews the music library, and chooses exactly one favourite song.

## What changed in V5

- Visitors must listen to a short preview of every song before the favourite-song selection can continue.
- Visitors select one favourite song, not a multi-song playlist.
- The final celebration is a separate full-screen page with responsive animated photos, dancing characters, flowers, confetti and randomly ordered name-personalised poetic birthday lines.
- The chosen song attempts to autoplay and loops continuously. The celebration page has a small mute/unmute control and no download or pause control.
- Existing timed LRC lyrics display and follow the selected song when supplied by the host.
- The private dashboard has per-song preview counts, unique preview listeners and favourite-selection counts.
- The founder can hide visitors from the default dashboard view and restore them later; hiding does not delete their records.
- Render-compatible host/port configuration is included.

## Run locally in Termux (Android)

1. Extract this ZIP.
2. In Termux run `termux-setup-storage` once and allow access.
3. Change into the extracted `SAQSON_BIRTHDAY` folder. Example (adjust the folder name if Android extracted it differently):

   `cd ~/storage/shared/extract/SAQSON_BIRTHDAY_V5_CELEBRATION_CLOUD_READY/SAQSON_BIRTHDAY`

4. Set a private password (replace the example with your own):

   `export SAQSON_ADMIN_PASSWORD='choose-a-long-private-password'`

5. Start the server:

   `python server.py`

6. Open the visitor page at `http://127.0.0.1:8080/` and the private dashboard at `http://127.0.0.1:8080/admin.html`.

Keep Termux open while using the app. Press Ctrl+C to stop the server.

## Public hosting status — important

A Render Blueprint file (`render.yaml`) is included and the server reads Render's `PORT` environment variable. However, this build is **not yet connected to Supabase or another persistent cloud database/storage provider**. Visitor records are still stored in SQLite under `data/`, and uploaded photos and songs are still stored under `static/uploads/`. Render's free service has an ephemeral filesystem, so this version must not be used for real public visitor data on Render free: files and records can disappear after restarts, redeployments or service spin-down.

Before public launch, connect a persistent database and object storage (for example Supabase Postgres and Supabase Storage), migrate visitor records and media, and configure HTTPS, access controls, backups, upload limits and a privacy notice. Do not put a Supabase service-role key in browser JavaScript or share it in chat.

## Music and browser autoplay

The app requests automatic playback after the visitor submits the final form. Some mobile browsers block autoplay even after an earlier tap or network request; if that happens, the mute control changes to a prompt to tap once to start the sound. After playback begins, the song loops and the control only mutes/unmutes it.

Song statistics count preview starts and favourite selections. A unique listener is counted per visitor ID who started a preview. Statistics are local to this build until the database is migrated to cloud storage.


## Music experience update (V6)
- Visitors can listen to every song in full; there is no 18-second preview cutoff.
- Visitors can like songs and leave comments.
- Visitors choose one favourite song before continuing to the celebration.
- The celebration loops the selected song and provides a prominent play/pause control.
- The private dashboard reports song plays, listeners, favourite selections, likes and comments.
