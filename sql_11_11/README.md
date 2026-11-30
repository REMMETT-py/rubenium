# Rubenium 11.11: the SQL, in order

Run these in the Supabase SQL editor, one file at a time, in this order. Each one is safe to run twice.

| # | File | What it does |
|---|------|--------------|
| 0 | `00_backup.sql` | Keeps a copy of every function 11.11 changes (needed by the undo). Run it first. |
| 1 | `01_kart_bot_times.sql` | New reference times for every karting bot level (natural lower bots, garage setups for Expert and up). |
| 2 | `02_hoops_checkpoint.sql` | Hoops ranked checkpoint at Master 1 (and the admin rating sets it). |
| 3 | `03_ranked_quests.sql` | Ranked quests (1 hourly, 2 daily, 3 weekly for Hoops and Karting); Karting and Hoops quests leave the Quests tab. |
| 4 | `04_garage.sql` | The garage setups, kept on the account and checked by the server. |
| 5 | `05_lobbies.sql` | Karting rooms: kick, padlock, invite friends (Hoops rooms: padlock and invites). |
| 6 | `06_spectate.sql` | Watching ranked games live (the eye on the ranked pages). |
| 7 | `07_achievements.sql` | Trophies for every game that had none. |
| 8 | `08_admin_balance.sql` | Admin > Balance. |

If a file stops with "... is not the 11.10 version: nothing was changed, send this error to Claude", nothing was
changed by that file: send the message.

Undo (only if something goes badly wrong): `rollback/undo_11_11.sql`. It puts back the functions exactly as
`00_backup.sql` copied them and the old bot times, and removes what 11.11 added.

The app works before the SQL is run: the new parts say they are waiting for the server update (quests, balance), or
simply do nothing yet (watching live, saving the garage on the account, kicking and the padlock).
