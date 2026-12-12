# Prompt for Fable: build the new Rubenium from zero

> **How to use:** fill in the three `<<...>>` placeholders in section 0, then copy everything from
> "START OF PROMPT" to "END OF PROMPT" and paste it into Fable. Tick the extra features you want in section 12
> first (or leave them as they are and Fable builds the ★ ones).

---

## START OF PROMPT

You are building **Rubenium**, a brand new Windows 10 / 11 desktop app that sits beside your games: a polished,
fast, highly customisable gaming companion. You are starting from an **empty repository**. An older Rubenium exists
and you will study it, but you are **not** porting it. Think of the jump from the old app to this one as the jump
from GTA 5 to GTA 6: same spirit, everything rebuilt, everything better, faster and more professional.

Work autonomously, phase by phase (section 13), commit after each working step, and keep `docs/LOG.md` up to date
so another session can pick up where you stopped. Do not ask me questions you can answer yourself: make the sensible
choice, write it in `docs/DECISIONS.md` with one line of why, and keep going. Stop and ask only for things in
section 0 that are still empty or for anything that would cost money or touch production data.

---

### 0. Inputs from Ruben (filled in before pasting)

| Input | Value |
| --- | --- |
| New repository for the app | `<<NEW_REPO e.g. REMMETT-py/rubenium-next>>` |
| Old Rubenium (reference only, read-only) | `https://github.com/REMMETT-py/rubenium` |
| Rocket Swap source app to rebuild | `<<ROCKET_SWAP_REPO_URL>>` |
| Admin account username (gets moderation tools) | `<<ADMIN_USERNAME e.g. Ruben>>` |

If `ROCKET_SWAP_REPO_URL` is still a placeholder, build everything else and leave the Rocket Swap tab as the
polished "coming soon" shell described in section 8.

---

### 1. What the old Rubenium is (read it, learn from it, do not copy it)

The old repo is one Python file (`Rubenium.py`, about 95 000 lines, PyQt6) plus a Supabase backend. It started as a
gamer tool and later grew a huge online economy (coins, cases, casino, trading, karting, hoops, Ruben Royale).
**The new Rubenium is what Rubenium was before the online part**, rebuilt properly:

- A glowing ball that opened a gamer command centre: music from any app, synced lyrics, a crosshair overlay,
  screen colour settings, a timer, an app launcher, themes and Rocket League item swaps.
- Things worth studying in `Rubenium.py` (search for these names), to learn what worked and what to avoid:
  - `CrosshairOverlay`, `CrosshairPage`, `CrosshairPreview`, the `CROSSHAIR` dict: styles cross / T / dot /
    circle / image, length, gap, thickness, outline, opacity, centre dot, 6 save slots, monitor choice and offset,
    drawn in **physical pixels** so it is sharp on scaled screens.
  - `gamma_get` / `gamma_set`, `mag_set_matrix`, the `DISPLAY_PROFILE` dict and the NVIDIA vibrance code (NVAPI):
    brightness, contrast, gamma, shadows, red / green / blue, saturation, tint, vibrance. It writes a recovery file
    before changing the gamma and restores the screen on exit or crash, and has a panic hotkey
    (Ctrl+Alt+Shift+R) that puts the screen back to normal. **Keep those safety ideas.**
  - `LyricsService`, `LyricsView`: synced lyrics from LRCLIB (`lrclib.net/api`), cached on disk.
  - The music card: Windows media session (GlobalSystemMediaTransportControls) for title, artist, cover, position
    and play / pause / next / previous, plus the music app's own volume through `ISimpleAudioVolume`.
    The old "Compact Music Mode" folded and unfolded with animations. **Ruben does not want that any more** (see 5).
  - `TimerEngine`, `TimerOverlay`, `TimersPage`, `Hotkeys`: stopwatch with splits, countdown, global hotkeys.
  - `RocketSwaps`: Rocket League file swaps for Steam and Epic, backups of the original files, detection of game
    updates. Useful background for the Rocket Swap tab (section 8).
  - `DECISIONS.md`: past choices, including the username-only accounts on Supabase.
- Lessons to keep: never steal focus from a game, never open extra windows over a game by accident, everything
  click-through when it should be, quiet interface sounds by default, offline still works, single instance.
- Mistakes **not** to repeat: one giant file, features piled on features, menus that fold and unfold, settings
  scattered in odd places, online features mixed into everything.

You may copy **assets** from the old repo if they are good (icon source, sounds, logo) and **ideas**. Do not copy
code wholesale; rewrite it cleanly in the new stack. Nothing from the old database, accounts or saves carries over.

---

### 2. Stack (use this unless you find a hard blocker; record any change in DECISIONS.md)

- **Tauri 2** (latest stable 2.x) desktop shell, **Rust** for everything native, **React + TypeScript** (Vite) for
  the interface. Why: WebView2 is on every Windows 10 / 11 PC, the installer stays small (a few MB instead of a
  PyInstaller bundle), CSS / GPU animations make the "ultimate transitions" realistic, Rust gives fast, safe access
  to every Windows API the old app used, and Tauri has official plugins for updates, global shortcuts, autostart,
  single instance and window state.
- Interface: **Motion** (framer-motion) for layout and shared-element animations, the **View Transitions API**
  (supported by WebView2) for page changes, **Tailwind CSS** with design tokens as CSS variables, **Radix UI**
  primitives for accessible sliders, tabs, menus and dialogs, **Zustand** for state, **TanStack Query** for server
  data. No heavy UI kit: every component is styled in the Rubenium theme.
- Native (Rust, `windows` crate): media sessions (GSMTC), per-app audio volume (Core Audio), gamma ramps
  (`SetDeviceGammaRamp`), Magnification API colour matrix, NVAPI vibrance (dynamic load, optional), monitors and DPI,
  layered click-through overlay windows, foreground process detection, global hotkeys.
- Backend: **Supabase, in a brand new Supabase project** (not the old Rubenium project): Auth, Postgres with Row
  Level Security, Realtime, Storage and Edge Functions. Use the official `@supabase/supabase-js` client in the app.
  The service-role key lives only in Edge Function secrets, never in the app or the repository.
- Packaging: Tauri bundler, **NSIS per-user installer** (no admin rights), the Tauri updater plugin with signed
  updates, GitHub Actions on `windows-latest` that builds, tests and publishes releases.
- Tooling: pnpm, ESLint + Prettier, `cargo clippy` + `rustfmt`, Vitest for the interface, `cargo test` for Rust,
  Playwright for end-to-end checks of the web layer.

Repository layout (keep files small and focused, no file over about 600 lines):

```
apps/desktop/src/            React app: app shell, tabs, components, theme, stores
apps/desktop/src-tauri/      Rust: commands, native modules (media, audio, display, overlay, hotkeys, games)
supabase/migrations/         SQL, numbered, each with a down file
supabase/functions/          Edge functions (only if needed)
docs/                        LOG.md, DECISIONS.md, ARCHITECTURE.md, RELEASING.md, PRIVACY.md
.github/workflows/           ci.yml, release.yml
```

---

### 3. Look and feel

- Sleek, dark, premium and calm: deep near-black background, soft glass panels, one accent colour with an optional
  second accent, crisp typography (Inter or similar, bundled), subtle glow only where it means something (active
  tab, playing track, on / off states). Professional first, flashy never.
- Everything is themeable: accent colours, accent from the album cover (optional), panel blur strength, corner
  radius, font size scale, interface scale, animation speed, reduce motion, UI sounds and their volume.
  Ship 6 to 8 well designed preset themes and a theme editor with live preview.
- **Animations:** simple and smooth. Only animate `transform` and `opacity`. Standard durations: 120 ms for
  small things, 220 ms for panels, 320 ms for page transitions, with one shared easing curve. Spring physics for
  drags. Everything respects "Reduce motion" (and the Windows setting).
- **Ultimate adaptive transitions between views:** when you change tab, the tab indicator glides to the new tab,
  shared elements (for example the album cover, a crosshair preview, an avatar) morph from where they were to
  where they go, content cross-fades with a short directional slide that follows the tab order (left / right),
  and the layout of panels animates its size instead of jumping. Going from the main menu to game mode, the cover
  and title fly from the music area into the mini player. Coming back reverses it. Interruptible: clicking fast
  never queues animations or leaves things half-drawn.
- Sound: very quiet, short interface sounds (default 20 %), all can be switched off.
- No emoji in the interface. Proper icon set (Lucide or a custom SVG set) used consistently.

**Design system (write it in `docs/DESIGN.md` and build it before any screen)**
- Tokens as CSS variables, never raw values in components: colours (background 0 to 4 elevation steps, surface,
  border, text primary / secondary / muted, accent 1, accent 2, success, warning, danger, info), spacing on a 4 px
  grid (4, 8, 12, 16, 24, 32, 48, 64), radii (6, 10, 14, 20, full), shadows (3 levels plus an accent glow), blur
  levels, z-index layers, and motion tokens (`--dur-xs 120ms`, `--dur-sm 180ms`, `--dur-md 220ms`,
  `--dur-lg 320ms`, one standard ease-out curve, one emphasised curve, one spring preset for drags).
- Typography scale: display, title, heading, body, label, caption, mono (for timers and stats, tabular numbers so
  digits never jiggle). Long titles shrink a step, then fade at the edge or marquee slowly on hover, never "...".
- Contrast: all text meets WCAG AA on every preset theme; the theme editor warns when a custom colour fails.
- Components, each with hover, pressed, focus, disabled, loading and error states: button (primary, secondary,
  ghost, danger, icon), toggle, checkbox, radio cards, segmented control, slider with value bubble, tick marks and
  double-click to reset, number input with drag-to-change, colour picker (wheel, hex, recent, eyedropper on the
  preview), dropdown, combobox with search, tabs with gliding indicator, side nav, card, list row, tooltip (300 ms
  delay), toast, modal, confirmation with hold-to-confirm for destructive actions, skeleton loaders, empty state
  with an illustration line and an action, keybind capture field, image cropper, progress bar, badge, avatar with
  presence dot, context menu.
- Build a hidden **component gallery page** (dev builds only) that shows every component in every state on every
  preset theme, and use it to check visual consistency.
- Micro-interactions: buttons press down 2 % on click, toggles slide with a tiny overshoot, sliders show the value
  while dragging, copy actions show a check mark, saved settings show a subtle "Saved" tick near the control.
- Icons at 16 / 20 / 24 px on the pixel grid; the app icon and tray icon in all Windows sizes (16 to 256) with
  light and dark tray variants.

---

### 4. The main menu (the heart of the app)

- One large window **centred on the current monitor, about 75 % of its width and height** (keep 16:10 to 16:9
  proportions, minimum 1100 x 700 logical pixels, maximum the monitor's work area). Frameless, rounded corners,
  its own shadow. It opens and closes with a smooth scale + fade.
- Open / close with a global hotkey (default `Right Shift` held for 400 ms, rebindable) and from the tray icon.
  Holding avoids opening it by accident in a game. Clicking outside can optionally hide it.
- The window can be **moved smoothly anywhere** by dragging the top bar (no jitter, no lag, follows the cursor
  exactly, works across monitors with different scaling) and remembers where it was. Double-click the top bar
  re-centres it.
- **Top bar**, left to right: Rubenium logo, the **main tabs**, a search box (command palette, `Ctrl+K`, that
  finds any setting or action), the account avatar, and at the **very top right a controller button** that
  enters game mode (section 5).
- Main tabs: **Home, Music, Lyrics, Crosshair, Display, Timers, Social, Rocket Swap, Tools** (the extra features
  from section 12 that Ruben keeps), **Settings**. Tabs can be reordered and hidden in Settings.
- Each tab fills the whole window: a slim left sub-navigation for its sections, a main area with the settings,
  and where it makes sense a **live preview panel** on the right. No empty halves of the screen: use the space
  for previews, helpful info and quick actions. Every setting has a clear label, a short hint and a reset button.
- **Home**: now playing (big cover, title, artist, progress), quick toggles (crosshair, display profile, overlays,
  timer), the current game detected and its profile, recent sessions, and shortcuts the user pins.
- **Settings**: General (start with Windows, hotkeys, language English first and French optional), Appearance
  (section 3), Game mode, Account, Privacy, Data (export / import all settings as a file), Updates, About.
- Keyboard: every control reachable by keyboard, visible focus ring, `Esc` closes dialogs and then the menu.

**App-wide behaviour (applies to every tab)**
- **First run:** a short, beautiful setup (5 steps at most, skippable): pick a theme and accent, the open hotkey,
  which music app to follow, crosshair on or off, then "Create an account / Sign in / Continue without account".
  A 4-step guided tour of the main menu can be replayed from Settings > Help.
- **States everywhere:** skeletons while loading (never spinners on whole pages), friendly empty states with one
  clear action, inline error messages with "Try again", and an offline banner that explains what still works.
  A tab that crashes shows a contained error card with Retry and "Copy details", never a blank window.
- **Undo:** changing a setting shows a small "Undo" in the toast for 5 s; every section has "Reset to default"
  with a preview of what will change.
- **Tray menu:** open Rubenium, game mode on / off, crosshair on / off, display profile submenu, play / pause,
  start / stop timer, sign out, quit. Left-click opens the menu, right-click shows the tray menu.
- **Notifications:** in-app toasts (bottom-right of the menu, or a small top-centre overlay in game mode only for
  things the user turned on: timer finished, mention in chat, update ready). Never Windows toasts during a game
  unless chosen. A notification centre lists the last 50.
- **Multi-monitor and DPI:** open on the monitor where the mouse is (or a chosen one); handle monitors being
  plugged / unplugged and scale changes live without blurry text or windows ending up off-screen.
- **Focus rules:** the menu takes focus only when the user opens it; closing it gives focus back to the previous
  window (the game). Overlays and the mini player use no-activate windows.
- **Search / command palette (`Ctrl+K`):** fuzzy search over every setting (jumps to it and highlights it for
  2 s), every action, every tab, saved crosshairs and profiles, recent songs.
- **Language:** all text in translation files (English first, French second); no hard-coded strings.
- **Help:** a "?" on each section opens a short side panel explaining it with a small looping preview.

---

### 5. Game mode and the mini player

- The controller button (top right) or a hotkey enters **game mode**: the main menu animates into the **mini
  music player** and hides. Overlays that are switched on (crosshair, timer, FPS and so on) appear.
- The mini player shows: **cover, title, artist, progress bar with time, volume**, and play / pause / previous /
  next. It is a small always-on-top window that **never takes focus from the game** and does not show in the
  taskbar or Alt+Tab.
- **No expanding and folding.** It has exactly one extra button: **expand**, which brings back the full main
  menu (and leaves game mode). Nothing else changes its size by itself.
- It can be **dragged smoothly anywhere** on any monitor (spring follow, optional snapping to screen edges and
  corners with a magnetic feel, turn snapping off in settings), and remembers its place per monitor layout.
- When a game has the mouse captured (aiming), the mini player and every overlay are click-through, so a click
  can never land on them by mistake. Optional "lock position".
- Opacity, size (S / M / L), corner radius and background blur are adjustable. It can auto-fade to a set opacity
  when the mouse is away.

**Music tab feature: build your player.** In Music > Mini player, the user picks what the mini player shows
(cover, title, artist, album, progress bar, times, volume slider, controls, current lyric line, music app icon)
with toggles and drag to reorder, and chooses a **horizontal** or **vertical** layout. A live preview of the
mini player updates instantly as they change it. Provide 3 or 4 good starting presets.

**More detail**
- Entering game mode: optional "only when a game is detected" automatic mode, plus a hotkey. Leaving it: the
  expand button, the hotkey, or the tray. The last state (game mode or menu) is remembered.
- Mini player interactions: hover shows the controls with a 120 ms fade (or always shown, setting); scroll on it
  changes the music app volume; click the progress bar to seek; right-click opens a small menu (layout, size,
  lock position, opacity, open full menu, leave game mode). No other menus pop out of it.
- Dragging: 60 to 240 Hz smooth, no lag behind the cursor, edge snapping with a light magnetic pull within 24 px
  and a soft glow on the target edge, keeps 8 px from screen edges, never ends off-screen after a monitor change.
- Content changes (new song) cross-fade the cover and slide the text; the window size never changes on its own,
  long titles marquee slowly or shrink.
- When nothing is playing: a calm "Nothing playing" state with a play button that opens the chosen music app.
- Performance: the mini player is its own small window that does no work while hidden and repaints only on
  changes and once a second for the time.

---

### 6. Music and lyrics

**Music tab**
- Reads whatever is playing on Windows (Spotify, Apple Music, YouTube Music in a browser, any app that uses the
  Windows media session). Pick which app to follow, or "whatever is playing".
- Big now-playing view: cover (high resolution when available), title, artist, album, seekable progress bar,
  controls, shuffle and repeat if the app exposes them, and the **music app's own volume** (Core Audio session
  volume and mute), so the game volume is not touched.
- Song history for this PC (local), with search.
- Optional "accent from cover": the theme accent follows the cover colours, smoothly.

**Lyrics tab**
- Synced lyrics from LRCLIB, cached on disk (size-limited, cleaned after 30 days). Plain lyrics when no synced
  ones exist, a clean empty state when there are none.
- Karaoke-style view: the current line large and bright, the next lines dimmer, smooth scrolling, click a line to
  seek. Font, size, alignment, colours and a timing offset (+/- in 100 ms steps) per song.
- Optional **lyrics overlay** in game mode: one or two lines, click-through, movable like the mini player.

**More detail**
- Cover art: decode once, cache by track, blurred and dimmed version as the Music tab background (optional),
  dominant colours extracted in a worker for "accent from cover".
- Smooth progress: interpolate the position locally between media session updates so the bar moves every frame
  and never jumps backwards; resync on seek, pause, track change.
- Handle apps that report no duration, adverts (optional "mute the music app during adverts"), several apps
  playing at once (pick the one that changed last, or the chosen one), and apps closing.
- Media keys: optional global hotkeys for play / pause, next, previous, volume up / down of the music app.
- Lyrics: a small search box to pick another lyrics result when the match is wrong (remembered for that song),
  romanisation / translation lines when LRCLIB provides them, a "lyrics not synced" badge, and full-screen
  "lyrics mode" with a big blurred cover background.
- Listening stats (local, and synced if signed in): top songs, artists and listening time this week / month.

---

### 7. Crosshair and Display

**Crosshair tab**
- Large live **preview** on a choice of backgrounds (dark, bright, a few game-like scenes, or a screenshot the
  user picks), zoomable to see single pixels.
- Styles: cross, T, dot, circle, cross + circle, and custom image (PNG). Length, gap, thickness, outline and its
  width and colour, centre dot and its size, opacity, colour picker with presets, rotation, per-arm toggles.
- Save slots (at least 12) with names, plus **share codes** (a short text code that encodes a crosshair, to copy
  and paste).
- Overlay: a native, layered, click-through, top-most window drawn in physical pixels at the exact centre of the
  chosen monitor, with X / Y offset. Shown only in game mode or always (setting). Works over borderless /
  windowed games. Say clearly in the interface that exclusive fullscreen games may hide overlays.
- Optional per-game crosshair (used by profiles, section 12).

**Display tab (monitor colour settings)**
- Per monitor, or "all monitors" at once: brightness, contrast, gamma, shadows boost, red / green / blue,
  colour strength (saturation), tint, and NVIDIA vibrance when available (AMD equivalent if it can be done
  safely). Hide controls the PC does not support, with a short explanation.
- A **preview** for each change: a sample image (and a test pattern) rendered with the same maths in the menu,
  side by side "before / after", plus "apply live" to see it on the real screen.
- Named display profiles (for example "Valorant", "Night", "Movie"), quick switch from Home and the tray.
- Safety: write a recovery file before changing anything, restore the original screen on exit, on crash at the
  next start, and with a panic hotkey (default `Ctrl+Alt+Shift+R`). A "revert in 15 s unless you keep it" prompt
  for big changes.

**More detail**
- Crosshair editor: undo / redo, compare with the saved version, import from a PNG with automatic trim, and
  import / export of codes from popular games' crosshair formats where the format is public (for example
  Valorant-style codes), clearly labelled as approximate.
- Dynamic options: a different colour or style when a hotkey is held (for example scoped), hide the crosshair
  with a hotkey, and blink-free changes (the overlay swaps the drawing without flicker).
- Overlay correctness: exact centre on even and odd resolutions, sub-pixel offsets explained, follows the game's
  monitor when per-game profiles are on.
- Display: smooth transitions between profiles (fade the gamma ramp over 300 ms instead of a hard jump), a
  hotkey to cycle profiles, an optional per-game automatic profile, a night-light style warm preset, and a
  calibration helper page (black level and gamma test patterns).

---

### 8. Rocket Swap tab

- Rebuild the app at **`<<ROCKET_SWAP_REPO_URL>>`** inside this tab: first read that repository fully and write a
  short summary in `docs/ROCKET_SWAP.md` (what it does, how, its licence, what is worth keeping). Then rebuild
  its features as a **simplified, more appealing version in the Rubenium theme**, everything stacked inside the
  Rocket Swap tab (its own sub-navigation if it needs several sections).
- Respect that project's licence. If the licence does not allow reuse, rebuild the idea from scratch without
  copying its code, and credit the author in About.
- If it modifies game files: back up every original file before replacing it, restore everything with one button,
  detect game updates (Steam and Epic installs), and show a clear notice that modding a game's files can go
  against its rules and is at the user's own risk. The old `RocketSwaps` class in the old repo shows the safe
  approach that worked before.
- Until the link is provided: a polished placeholder tab ("Rocket Swap is coming") in the final style, so the
  layout is ready.

---

### 9. Timers

- Several timers at once: stopwatch with laps / splits, countdown, and repeating interval timers (useful for
  respawns, cooldowns, breaks). Each has a name, colour and sound.
- Global hotkeys to start / pause, split and reset the selected timer (defaults like the old Ctrl+F1 / F2 / F3,
  rebindable).
- Optional timer overlay in game mode (click-through, movable, size and style options).
- Best times and recent runs saved per timer.

**More detail**
- Timers keep running when the menu is closed and survive an app restart (start time saved).
- Each timer can show in the mini player area, the overlay, or nowhere; the overlay can show several timers.
- Alerts: sound (pick from a quiet set or a custom file), a flash of the overlay, and an optional voice-free
  beep countdown for the last 3 seconds.
- Presets: "5 min break", "Pomodoro 25 / 5", and user presets; export / import with the rest of the settings.

---

### 10. Accounts and online saves

- **A completely new account system**: nobody's old account, save or progress carries over. Everyone creates a
  new account.
- Sign up with **username + password** (no e-mail needed). Usernames 3 to 16 letters, numbers and underscores,
  unique ignoring capitals, checked by the database as well as the app. Passwords at least 8 characters, with a
  strength meter. Supabase needs an e-mail, so map the username to an internal address
  (`<username>@users.rubenium.app`, never shown, never mailed; "Confirm email" off), as the old app did.
  Users can add an optional recovery e-mail in Settings > Account (verified before it is used). Without one,
  password recovery goes through support (section 11b).
- Log in, stay logged in (the session token kept in the Windows Credential Manager, not in a plain file), log out,
  change password, delete account (type the username, then confirm), and see active sessions if practical.
- Rubenium works fully **without an account and offline**; an account adds online saves and Social.
- **Online saves per account:** every setting, theme, crosshair slot, display profile (values only), mini player
  layout, timers and game profiles sync to the account. Local first: changes apply instantly and sync in the
  background; when two PCs change the same thing, the newest change of that section wins. Show sync status
  (synced / syncing / offline) in the account menu. Schema-versioned JSON so old saves still load.
- Security: Row Level Security on every table, only the publishable key in the app, server-side checks for
  anything that matters, rate limits for sign-up, log-in, chat and uploads.

**Data model (new Supabase project; write the full schema in migrations with comments)**
- `profiles` (id = auth user id, username, display_name, bio, accent, avatar_path, banner_path, country, role,
  created_at, last_seen_at, app_version, os_version), `settings_sync` (user_id, section, data jsonb, version,
  updated_at), `chat_messages` (id, user_id, body, created_at, deleted_at, deleted_by), `chat_reports`,
  `blocks` (user_id, blocked_id), `privacy` (user_id and the sharing switches), `game_sessions` and
  `listening_stats` (opt-in aggregates), `moderation` (mutes / bans with reason and end time),
  `admin_audit_log` (insert-only), `reset_codes` (hash, user_id, expires_at, used_at), `support_shares`
  (session log only, no images).
- Storage buckets `avatars` and `banners` with policies: a user writes only their own folder, everyone signed in
  reads.
- Write RLS tests in `tests/db/` that prove a normal user cannot read or write other users' private rows or any
  admin table, and run them in CI against a local Supabase.

---

### 11. Social tab (no friends, no games)

**Live chat**
- **One live global chat** for all signed-in users (Supabase Realtime): smooth, fast, with the last 50 messages
  loaded on open, infinite scroll back, grouped messages from the same person within 2 minutes, timestamps on
  hover, mentions (`@name`) highlighted and notified, links shown as text (not opened automatically), message
  length limit (500), slow mode (one message every 2 s by default, admins can change it), a profanity filter,
  a block list (hide someone for yourself), "new messages" jump button, and typing indicators (throttled).
- Optimistic sending (the message appears at once, then confirms or shows "Failed, retry"), nothing lost when the
  connection drops (reconnect and fetch the gap).
- Moderation: report a message; admins act from the Admin tab (section 11b) or directly from the chat.

**Profiles**
- Profile picture and banner (PNG, JPG or WebP; size and dimension limits checked by the server; crop and position
  editor before upload; images re-encoded and resized server-side or on upload so nobody downloads a 10 MB file),
  display name, short bio, an accent colour, and small info the user chooses to show: country flag (opt-in), time
  on Rubenium, member since, top artists this week (opt-in), most played games this week (opt-in).
- Click a name or avatar anywhere to open the **profile card**: banner, avatar with presence dot, name, bio, and
  the live activity below.

**Live activity: what people are listening to and playing**
- Every signed-in user who allows it shares a live status:
  - **Listening:** cover, title, artist, a live progress bar and time, and the music app it comes from.
  - **Playing:** the game's name and icon / cover art and **for how long** ("Playing Rocket League for 1 h 12 min"),
    counting up live from the session start time.
  - Both at once when both are true; "Online" or "Away" when neither.
- **Track preview:** on a listening status, a small play button plays a **30-second preview** of that song when a
  legal preview source has one (for example the iTunes Search API's `previewUrl`; Spotify's preview URLs are no
  longer available to new apps). Play only on click, one preview at a time, its own volume, fade in / out, and a
  link "Open in my music app" that searches the song there. No preview button when none is found.
- Where it shows: an **"Online now" panel** beside the chat (avatars with a small cover or game icon, sorted by
  activity), a hover card on any name, and the profile card. Status changes animate in (cover cross-fade, the
  game chip slides in).
- How it works: Supabase Realtime **presence** for who is online; the status is sent only when it changes (track
  change, play / pause, game start / stop) with timestamps, and each client computes progress and "for how long"
  locally, so nothing is sent every second. Stale statuses clear after 90 s without a heartbeat.
- **Privacy, per user, in Settings > Privacy and on the first sign-in:** share what I listen to (on / off), share
  what I play (on / off), show how long I've been playing (on / off), hide specific games or apps (list), appear
  offline, and a "pause sharing for 1 hour" quick toggle in the tray and the account menu. The first sign-in asks
  with a clear choice screen; nothing is shared before the user chooses. Turning a switch off removes the status
  for everyone straight away.

**Not in Social:** no friends system, no direct messages, no games, no economy, no trading. Keep it professional,
sleek and calm.

---

### 11b. Admin tab (admins only)

- Visible only to accounts with the admin role (`<<ADMIN_USERNAME>>` at first; admins can grant or remove the role
  for others, which is logged). **Hiding the tab is not the protection:** every admin read and write goes through
  Row Level Security policies that check an `is_admin()` function, or through Edge Functions that check the
  caller's role on the server. A normal account calling the same endpoints gets nothing.
- **Accounts:** list with search, filters (online now, new this week, banned, muted, reported) and sorting.
- **Account details:** profile (picture, banner, bio), username history, sign-up time, last seen, last app version
  and Windows version, current status and what they are playing, time on Rubenium, their chat messages, reports
  made by and against them, past moderation actions, and their synced settings (read-only view).
- **Actions:** mute or ban for a set time or permanently (with a reason the user sees), unban, delete messages,
  force log-out of all sessions, reset profile picture / banner, delete account (typed confirmation). Every action
  is confirmed and has a reason field.
- **Audit log:** every admin action (who, what, on whom, when, reason) is written by the server to a table that
  admins can read but nobody can edit or delete. A filterable view of it in the tab.
- **Password recovery support:** admins never see, set by hand or store anyone's password, and passwords are never
  stored in plain text anywhere. For a user who lost their password, the admin generates a **one-time reset code**
  (Edge Function, valid 15 minutes, single use, stored only as a hash). The admin gives the code to the user, who
  enters it on the log-in screen ("Have a reset code?") and chooses a new password; all their other sessions are
  signed out. If the user has a verified recovery e-mail, the admin can instead send the standard reset e-mail.
- **Screen sharing for support (consent only):** a user can start **"Share my screen with support"** from
  Settings > Help, or accept an admin's request shown as a clear prompt naming the admin ("Ruben wants to see
  your screen to help you. Allow / Decline"). Nothing starts without that click. While sharing, a bright
  always-visible banner shows "Your screen is being shared with support" with a **Stop** button; the user can stop
  at any time and it stops by itself after 30 minutes or when the app closes. The admin sees a live, low frame rate
  view in the Admin tab (peer-to-peer WebRTC with Supabase Realtime for signalling, or a similar direct approach).
  **Nothing is recorded or stored**, the user picks which monitor to share, and there is **no silent, hidden or
  background screen capture of any kind**, and no way for an admin to turn sharing on remotely. Each session
  (start, end, who) is written to the audit log.
- **Reports and chat:** the queue of reported messages with one-click actions, and the pinned message editor.
- **Overview:** total accounts, online now, sign-ups per day, messages per day.
- Mention the support screen sharing and what admins can see in `docs/PRIVACY.md` and in the sign-up terms.

---

### 12. Extra gaming features (suggestions: Ruben ticks the ones to build)

Build the ticked ones in phase 7. If none are ticked, build the ★ ones. All of them live in the **Tools** tab
(each one with its own section) unless noted.

- [ ] ★ **Game detection + per-game profiles:** detect the running game (process list and Steam / Epic / Xbox /
  Battle.net / Riot libraries) and switch crosshair, display profile, overlays and mini player layout
  automatically. Shown on Home and in Social ("Playing ...").
- [ ] ★ **Performance overlay:** FPS, 1 % lows and frame time (via Intel PresentMon's capture service or ETW),
  plus CPU and GPU usage, temperatures and VRAM / RAM. Click-through, fully customisable (which stats, size,
  colours, position, horizontal / vertical), very low overhead.
- [ ] ★ **Session tracker:** time played per game, session history, daily / weekly charts, longest session.
  Local, synced to the account if signed in.
- [ ] ★ **Hotkey manager:** one place to see and rebind every Rubenium hotkey, with conflict warnings.
- [ ] ★ **Game launcher:** every installed game in one grid with cover art, launch in one click, favourites.
- [ ] **Audio quick switch:** change the output device (speakers / headset) and microphone with a hotkey; a
  global mic mute hotkey with a small on-screen indicator.
- [ ] **Network monitor:** ping, jitter and packet loss to a chosen server or the game's server, as an overlay.
- [ ] **Focus mode:** when a game starts, turn on Windows "Do not disturb", pause chosen background apps'
  notifications, and switch to a chosen power plan; everything restored after.
- [ ] **Resolution / refresh-rate switcher:** quick presets per monitor, applied with the same safe "revert in
  15 s" prompt.
- [ ] **Game notes:** notes and checklists per game (loadouts, keybinds, strategies), with a small overlay view.
- [ ] **Sensitivity converter:** convert mouse sensitivity between games (with eDPI and cm/360).
- [ ] **Break reminders:** water / stretch / eye breaks after X minutes of play, as a gentle overlay toast.
- [ ] **Screenshot and clip folder shortcuts:** open the latest screenshot / clip from Steam, Xbox Game Bar,
  NVIDIA or OBS folders; no recording built in.
- [ ] **Crosshair and theme sharing in Social:** share a crosshair or theme code in the chat as a card others can
  apply in one click.
- [ ] **Command palette actions:** run any action (switch profile, start a timer, toggle overlay) from `Ctrl+K`.

---

### 13. Build plan (phases)

Finish each phase, test it, commit, update `docs/LOG.md`, then move on.

1. **Foundation:** repo, Tauri 2 + React + TS app, lint / test / CI, design tokens and theme system, component
   library (buttons, toggles, sliders, tabs, inputs, colour picker, cards, dialogs, toasts), the 75 % centred
   main window with top bar and tab transitions, tray icon, single instance, autostart, hotkey to open,
   command palette skeleton, settings storage (local, schema-versioned).
2. **Music + Lyrics:** native media session and app volume module in Rust, Music tab, Lyrics tab, lyrics cache.
3. **Game mode + mini player:** controller button, the morph transition, mini player window (drag, snap,
   click-through, never steals focus), "build your player" with horizontal / vertical and live preview.
4. **Crosshair + Display:** native overlay window, crosshair editor and preview, slots and share codes; display
   engine with gamma / magnification / vibrance, previews, profiles, recovery and panic key.
5. **Timers.**
6. **Accounts, online saves, Social, Admin:** new Supabase project and migrations, sign up / log in, sync,
   chat, profiles with uploads, live listening / playing presence with track previews and privacy switches,
   moderation, the Admin tab with reset codes, audit log and consent-based
   support screen sharing.
7. **Extras** from section 12, then **Rocket Swap** (section 8).
8. **Polish and performance pass:** animation timing, empty states, error states, accessibility, the
   performance budget below, installer, updater, release workflow, docs.

### 14. Performance budget (fully optimised)

- Cold start to visible main menu under 1.5 s on a mid-range PC; game mode switch under 300 ms.
- In game mode with the mini player and crosshair on: **CPU under 1 %** of one core on average, RAM under
  150 MB total, no GPU spikes. The main menu's web view is hidden and throttled while in game mode.
- Overlays (crosshair, performance, timer) drawn natively in Rust (layered windows), updated only when something
  changes (performance overlay at most 4 times a second, configurable).
- Interface animations at the monitor's refresh rate with no dropped frames on a 144 Hz screen; no layout
  thrashing; lists virtualised; images lazy-loaded and cached.
- Network: Realtime only while Social is open or presence is on; batched sync with backoff; nothing polls every
  second.
- Measure these and write the numbers in `docs/PERFORMANCE.md`.

### 15. Engineering quality

- TypeScript `strict`, no `any` without a comment; Rust with `clippy -D warnings`; every native call returns a
  typed result, errors are mapped to clear messages, nothing panics in the app.
- Logs: rotating log files in `%LOCALAPPDATA%\Rubenium\logs` (5 x 2 MB), a "Copy diagnostics" button that
  copies app version, Windows version, monitors, enabled features and the last log lines (no personal data).
- Crash safety: a crash handler that restores the display and removes overlays; a crash report the user can
  choose to send (opt-in), with a short description box.
- Settings: one typed schema with defaults and migrations; corrupt files fall back to the last good backup
  (keep 3).
- Security: Tauri capabilities limited to what each window needs, a strict Content Security Policy, no remote
  code, all user text escaped, uploads checked by type and size, secrets never in the repo.
- Updates: check on start and every 6 hours, download in the background, install on next start or with one click;
  release notes shown in a "What's new" panel once after an update.
- Accessibility: keyboard navigation, screen reader labels on controls, reduce motion, text scale up to 150 %
  without broken layouts.

### 16. Test plan

- Unit tests for the maths (gamma ramps, colour matrix, crosshair geometry, timer logic, sync merging, share
  codes), component tests for every control, end-to-end tests that click through every tab and every setting
  on the web layer, and RLS / Edge Function tests for the database.
- A **click-everything self-test** (dev command) that opens every tab, toggles every control and checks for
  console errors and layout overflow at 1280 x 720, 1920 x 1080 and 2560 x 1440 at 100 %, 125 % and 150 % scale.
- A written manual test checklist in `docs/TESTING.md` for things that need a real PC: overlays over a borderless
  game, gamma restore after killing the process, two monitors with different scaling, Spotify and a browser
  player, two accounts chatting on two PCs, presence and track preview, an update from the previous version.

---

### 17. Acceptance criteria (all must pass before calling it done)

- The installer installs per user without admin rights, the app starts with Windows if chosen, updates itself
  from signed GitHub releases, and uninstalls cleanly.
- The main menu opens centred at about 75 % of the current monitor, every tab is full and useful, tab changes
  use the shared transitions, and dragging the window is smooth on mixed-DPI multi-monitor setups.
- The controller button turns the menu into the mini player with the morph animation; the mini player shows the
  chosen parts in horizontal or vertical layout, never takes focus from a game, is click-through while the game
  aims, drags smoothly anywhere, and its one expand button brings the full menu back.
- Music shows the right track, cover, progress and controls for Spotify and a browser player; app volume changes
  only the music app. Synced lyrics follow the song within 100 ms with the offset applied.
- The crosshair preview matches the overlay pixel for pixel; slots and share codes round-trip.
- Display changes preview correctly, apply live, and are always restored on exit, after a forced kill (next
  start) and with the panic key.
- Timers keep exact time with the menu closed, hotkeys work in game, overlay shows.
- A new user can sign up with username + password, log in on a second PC and get all their settings; offline use
  works without an account. No old account can log in.
- Social chat delivers messages to another PC within 1 s, slow mode and filters work, profile pictures and
  banners upload with server-side checks, "Playing ..." shows the detected game, admin moderation works.
- The Admin tab works only for admin accounts: a normal account calling the admin endpoints or tables directly
  gets nothing (tested). Every admin action appears in the audit log. A reset code lets a user set a new password
  once and expires; no password is ever visible to anyone. Screen sharing only starts after the user clicks
  Allow or starts it themselves, shows the banner the whole time, stops instantly with Stop, and records nothing.
- In Social, another user sees my listening status (cover, title, artist, live progress) and "Playing <game>
  for <time>" within 2 s of a change; the 30-second preview plays on click when one exists; turning sharing off
  removes my status for everyone within 2 s; nothing is shared before I choose on first sign-in.
- The click-everything self-test passes with no console errors or overflow at every listed size and scale.
- No friends, DMs, games or economy anywhere.
- Rocket Swap: the rebuilt features work, originals are backed up and restored (or the polished placeholder is in
  place if no link was given).
- The performance budget (section 14) is met and written down.
- Lint, type check, Rust and web tests all pass in CI; `docs/` explains architecture, releasing and privacy.

## END OF PROMPT
