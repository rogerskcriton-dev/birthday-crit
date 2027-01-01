# CRITON ROGERS – THE CELEBRATION WORLD

**Browser title:** Criton Rogers | Celebration World  
**Tagline:** Where Every Birthday Becomes a Memory and Every New Year Begins with Love.

## Included experience
- The opening screen offers exactly two choices: Birthday Wish or Happy New Year Wish.
- Both journeys ask whether the visitor knows Criton Rogers. If yes, the visitor is asked how; if not, a short introduction is shown.
- Visitor name and special-name recognition:
  - Sheila: friend from Saint Marks Secondary School, Kamengo; both started there; belated birthday greeting.
  - Kevin, Klein and Kagwa are treated as aliases for the same person. The website asks the visitor to confirm before showing the personal introduction. After confirmation it mentions programming, starting together at Saint Marks at O-level, the later A-level school change, and the recent birthday.
  - Rachael: two classes below Criton; she was in S4 while Criton was in S6 and sat S4 in 2026.
- Both occasions accept 4–12 visitor photos and use animated photos in the final celebration. Birthday also asks for date of birth and shows a belated-birthday apology when applicable.
- Six questions about Criton, music questions, song library, favourite-song selection, likes, comments, optional LRC timed lyrics, colour choice and contact details.
- New Year celebration has a long personalised poetic greeting, animated photos, flowers, confetti and optional selected song.
- Private creator dashboard: visitor records, photos, answers, contacts, occasion, birthday date, notes, hide/restore, CSV export, song upload/delete, song analytics and visitor feedback.

## Run on Android with Termux
1. Extract the ZIP.
2. Open Termux and run `termux-setup-storage` once, then allow access.
3. Change directory into the extracted `criton_celebration_world_v2` folder. For example:
   `cd ~/storage/shared/Download/criton_celebration_world_v2`
   Adjust the path if you extracted it somewhere else.
4. Set an administrator password:
   `export ADMIN_PASSWORD='choose-a-long-private-password'`
5. Start:
   `python server.py`
6. Visitor page: `http://127.0.0.1:8080/`
   Private dashboard: `http://127.0.0.1:8080/admin.html`

Keep Termux open while using the local server. Press Ctrl+C to stop it.

## Hosting and data persistence — read before public use
This rebuild uses SQLite and local file uploads. It does **not** silently claim to use Supabase. The earlier Supabase URL/key and `DATABASE_URL` settings are not used by this code. Ordinary Render ephemeral storage can lose SQLite records, uploaded photos and songs after restart/redeploy. Do not collect real visitor information on an ephemeral deployment. Before public launch, configure persistent database and object storage (or a suitable persistent disk), migrate the app's data layer, set `ADMIN_PASSWORD` in Render environment variables, and review privacy/security requirements. Never put a Supabase service-role/secret key in browser code or share it publicly.

The included Render blueprint starts the service but does not provision durable storage. Deployment is not performed by creating this ZIP.
