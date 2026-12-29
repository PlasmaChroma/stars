# Stars! Frontier

A real-time conquest experiment for one to four commanders. A match starts
with a Stars! galaxy and four capitals. Hold all four at once to win.
Unclaimed seats play automatically. All ships and systems are visible.

## Run from the repository root

Build the native host with `make host`, then run the following with Python
3.10 or newer. No Python packages or frontend build are required.

```sh
python3 frontier/server.py
```

Open the **private command link** printed in the terminal in a modern
desktop browser. Press **Start match** to play solo. Leave the server
running. Ctrl+C ends the match and discards its state.

- Use `--seed 951` to generate another galaxy (1 to 32767).
- Use `--host PATH` to point to another build of stars-host. On Windows,
  run `py frontier/server.py --host path/to/stars-host.exe`.
- Use `--map path/to/game.map` to start on the geography of an existing
  tab-separated Stars! map report. This skips native generation. A report
  supplies names and coordinates only. Frontier assigns fresh empires.
- Run `python3 -m unittest discover -s frontier` to check the rules and lobby.

## Save and resume a campaign

```sh
python3 frontier/server.py --campaign orion.frontier
```

Use the same command to resume. With this option Ctrl+C saves and exits.
The server also saves after orders, when guests join, every five seconds
during play and at victory. Dominion shows the last saved simulation time.
If saving fails, check the terminal and free disk space before quitting.

A running match reopens paused. Guests can reuse their seat links when the
address and port stay the same. Resume once everyone has returned. The
campaign includes the map, so seed and map options apply only to new games.
A rematch replaces the saved match. Use a new filename for a separate room.

Keep the file private because it contains all seat keys. Only load your own
trusted files and run one server per campaign file. This is a Frontier-only
format, independent of classic Stars! saves.

## Invite friends

On a trusted private LAN, bind to the host computer's specific LAN address,
for example `python3 frontier/server.py --bind 192.168.1.20`. Open the
printed link yourself and use **Invite** to share the guest link. Guests
take seats in arrival order before the host starts. A guest's address
changes to a private seat link on joining. Keep it to reconnect or refresh.
Opening the original guest link again claims another seat.

Only the host can start, pause, resume and request a rematch. The simulation
continues if a tab closes. Seats persist through rematches. Start a fresh room to clear seats. This prototype uses plain HTTP and bearer links.
Keep it off the public internet. It has no accounts, encryption or disconnected player replacement.

## Play

1. Start at your ringed capital. Drag the map to pan and scroll to zoom.
   Point at a system to inspect its garrison and ore. **Home** centers on
   your original capital. **Fit** returns to the full map.
2. Click one of your worlds, then an independent or enemy world. Adjust the
   fleet share and launch. Shift-click a friendly destination to reinforce.
   At least one ship stays behind. Each ship cancels one defender. An
   attacker needs surviving ships to take a world. Defenders keep growing
   in transit, so allow a margin. Click a capture in the feed to locate it.
3. Colonies produce 0.35 ships per second and capitals produce 0.9.
   Every world contributes its ore rating per five seconds to your treasury.
   Spend 30 ore on a forge for another 0.45 ships per second and 6 ly/s
   launch speed over the base 24 ly/s. Each world can hold two forges.
4. Select a friendly system and choose **Rally here** to concentrate forces.
   Every 12 seconds, each other non-capital colony with at least 12 ships
   sends half its fleet there. Select the same world to cancel. Losing the
   rally point cancels future shipments. Fleets already en route keep moving.

## Relationship to the original engine

The launcher runs the existing host's game creation and map export in a
temporary directory with the repository's humanoid race fixture. It never
reads a player's private orders or writes to a campaign. The web client
sends orders to one server, which checks seat ownership, advances the match
at roughly ten ticks per second and returns snapshots. Clients poll every
300 ms and interpolate fleet positions.

Classic turns sequence movement, production, waypoints and other operations
in `FGenerateTurn` in `turn.c`. Frontier has its own economy, AI and combat
in `game.py`. It does not run classic turns in a timer, read a saved empire,
or implement classic ship designs, diplomacy, research or fog of war.
Classic regression fixtures cover the unchanged C engine. Frontier's tests
exercise the new rules independently.
