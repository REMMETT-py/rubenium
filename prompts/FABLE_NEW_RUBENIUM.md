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

---

### 11. Social tab (no friends, no games)

- **One live global chat** for all signed-in users (Supabase Realtime): smooth, fast, with the last messages
  loaded on open, infinite scroll back, timestamps, mentions highlighted, links shown as text (not opened
  automatically), message length limit, slow mode (one message every 2 s by default), a profanity filter and
  a block list (hide someone for yourself).
- Moderation: report a message; the admin account (`<<ADMIN_USERNAME>>`) can delete messages, mute or ban a user
  for a time, and pin a message. All admin actions are logged in a table only the admin can read.
- **Profiles:** profile picture and banner (PNG, JPG or WebP; size and dimension limits checked by the server;
  crop and position editor before upload), display name, short bio, an accent colour, and small info the user
  chooses to show: **what they are playing now** (detected game), what they are listening to (opt-in), country
  flag (opt-in), time on Rubenium, member since. Click a name in the chat to see the profile card.
- Online indicator and a list of who is online now (Realtime presence).
- **No** friends system, no direct messages, no games, no economy, no trading. Keep it professional and sleek.
- Privacy controls: hide what I play, hide what I listen to, appear offline.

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
   chat, profiles with uploads, presence, moderation, the Admin tab with reset codes, audit log and consent-based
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

### 15. Acceptance criteria (all must pass before calling it done)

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
- No friends, DMs, games or economy anywhere.
- Rocket Swap: the rebuilt features work, originals are backed up and restored (or the polished placeholder is in
  place if no link was given).
- The performance budget (section 14) is met and written down.
- Lint, type check, Rust and web tests all pass in CI; `docs/` explains architecture, releasing and privacy.

## END OF PROMPT
