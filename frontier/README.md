# Stars! Frontier

A real-time conquest experiment for one to four commanders. A match starts
with a Stars! galaxy and four capitals. Hold all four at once to win.
Unclaimed seats play automatically. New games use Expedition rules with
limited visibility. Use `--conquest` for the earlier open-map mode. Existing
campaigns resume with their original mode regardless of that switch.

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
during play and at victory. System Intel shows the last saved simulation time.
If saving fails, check the terminal and free disk space before quitting.

A running match reopens paused. Guests can reuse their seat links when the
address and port stay the same. Resume once everyone has returned. The
campaign includes the map, so seed and map options apply only to new games.
A rematch replaces the saved match. Use a new filename for a separate room.

Keep the file private because it contains all seat keys. Only load your own
trusted files and run one server per campaign file. This is a Frontier-only
format, independent of classic Stars! saves. The first checkpoint at startup
upgrades old saves to Conquest v5 or Expedition v2. Old forge bonuses
and unused global ore are discarded. Factories, local mineral inventories
and outstanding construction orders are preserved.
Back it up first if you need to return to the previous server. Version 1 worlds start with balanced production and base population,
and each house starts with zero research points. Later saves retain colony
and research progress. Pre-v4 colonies receive starting mines and stockpiles.
Existing fleet arrival times are preserved in simulation seconds.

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

## Expedition

Choose **Race** in the lobby. Gravity, temperature and radiation ideals
set your home environment. Other worlds lose one point of habitat per
two points of combined mismatch, down to 10%. Engineers add 20% production,
Scholars add 40% research, and Navigators double fuel recovery.

1. **Explore.** Your colonies scan 95 ly. Dim stars reveal only names and
   coordinates. Select one and launch a scout. The hull becomes a permanent
   beacon scanning 120 ly at the destination. Colored points with ship counts
   show enemy contacts inside scanner coverage. Their orders stay private.
2. **Settle.** Select an uninhabited world in range of your sensors.
   A colony mission consumes one hull, 5M people, 4 ironium and 4 germanium.
   Its landing kit starts two mines. If another house settles first you lose
   the expedition. A friendly arrival joins the colony instead.
3. **Supply.** Select your source, then Shift-click a friendly destination
   or use **Choose friendly destination**. Send one hull with 10 kt of a
   mineral or 5M people. The hull joins the destination fleet. One standing
   route per source retries every 12 simulation seconds while supplies last.
   A shipment already in flight is lost if the destination falls. Arriving
   population above local capacity is lost. Every launch needs one hull
   left on guard, one fuel per 10 ly plus one per 100 hulls, rounded up.
   Fuel regenerates at 2 units/s to a maximum of 200.
4. **Fight.** Choose **Shipyard** to set your standard combat loadout.
   Frigates travel at full speed. Cruisers have 25% more firepower, fly
   20% slower and require one ironium per five hulls launched. The current
   design defends your planets. Launched fleets keep their original design.
   Lasers counter armor and torpedoes counter shields. Each side choosing
   Kite adds one long-range exchange before close combat. Open **Battle
   reports** under the mission log to review both designs and round losses.
   These are automatic battles with one active blueprint per house.

## Play

Open **Score** in the top bar to see worlds and capitals by house. In
Expedition, opponent counts cover only scanned worlds.

The host can change the clock between ¼×, ½× (default) and 1×. Production,
research, movement and AI share that clock. The launch estimate and rally
countdown show real time at the selected pace. One travel year takes six
simulation seconds. As in Stars!, a fleet travels its warp factor squared
in light years per year. Warp 6 covers 36 ly in 12 real seconds at ½×.
Fleets already in flight keep their scheduled arrival on the simulation clock.

1. Start at your ringed capital. Drag the map to pan and scroll to zoom.
   Point at a system to inspect its garrison and defenses. **Home** centers on
   your original capital. **Fit** returns to the full map.
2. Click one of your worlds, then an enemy world. Adjust the
   fleet share and launch. Shift-click a friendly destination to reinforce.
   At least one ship stays behind. In Conquest, after SDI interception each ship cancels one defender. An
   attacker needs surviving ships to take a world. Defenders keep growing
   in transit, so allow a margin. Click a capture in the feed to locate it.
3. At 100M people with balanced production, unmodified colonies can produce 0.07 ships per simulation second and capitals 0.18 if supplied.
   Queue factories to increase local work capacity. Each active factory
   adds 0.4 work per simulation second before modifiers.
4. Select a friendly system and choose **Rally here** to concentrate forces.
   Every 12 seconds, each other non-capital colony with at least 12 ships
   sends half its fleet there. Select the same world to cancel. Losing the
   rally point cancels future shipments. Fleets already en route keep moving.

## Planetary production

In **System Intel**, the habitability bar shows how well the planet suits
your race in Expedition. Expand it to compare white planet diamonds with
green race ideals for gravity, temperature and radiation. Each mineral bar
uses a fixed 0–100% scale. The adjacent stock figure is the amount stored
on your colony in kilotons. A dash means the stock is unavailable.

On your colony, click **Mines**, **Factories** or **Defenses** to queue one
installation. Counts show built units over the current build limit, with
pending orders after the plus sign. Solid bars show active installations,
gray shows unstaffed units and stripes show pending orders. Open
**Production** to see the full queue, costs and cancellation controls.

Select a world and open **Production**. The three percentages are local
mineral concentrations. A staffed mine on a 60% ironium deposit produces
0.6 kt per simulation second before policy modifiers. Mining doubles
extraction and Shipyard halves it. Deposits do not deplete yet. Each colony spends
its own ironium, boranium and germanium.

Queue up to 20 installations. The first job gets all work and waits for
local minerals if necessary. Click its × to cancel and lose partial work.
Minerals are consumed on completion. A capture clears outstanding jobs but
preserves minerals and industrial installations.

| Item | Work | Local cost | Effect |
|---|---:|---|---|
| Mine | 5 | None | Extracts all three minerals |
| Factory | 10 | 4 kt germanium | Adds 0.4 base work/s |
| SDI | 15 | 5 kt of each | Intercepts up to three attacking ships once |
| Ship | 25 | 2 kt ironium and 1 kt boranium | Automatic when the queue is empty |

Colonies staff one mine and one factory per 5 million people, with a minimum
of two each. Every world can build ten SDI batteries. Each 10 million
people or fraction thereof can staff one battery. Queued builds reserve
construction slots. If population falls,
existing installations stay built and any over the staffing limit go idle
until the workforce recovers. The ship output shown
in the council is potential capacity before construction and shortages.
Installation costs follow the standard Stars! settings. Work rates, combat,
and the generic ship recipe are Frontier adaptations.

## Economy and research

Open **Empire** to rank colonies by population or output. Click a row to
center the map there. The game keeps running while the council is open.

Capitals start at 100 million people. Other worlds begin empty in Expedition and at 10 million in Conquest. Once you
control a world, its population grows by up to a million per second. A 60%
habitat grows by 0.6 million per second to a base limit of 60 million.
Population in millions determines the workforce multiplier for base
production (0.5 + population / 200). Every 200 million people generate one
research point (RP) per second.

Choose a policy in System Intel. You can change it at any time during play.
Mining doubles extraction and halves work. Shipyard increases work by
50% and halves extraction. Science triples RP and halves work. Captures reset
policy to balanced and cap population at the new owner's capacity.

Spend RP in **Empire**. Each branch has three levels costing 24, 80 and 200
RP respectively. Bonuses add per level across the empire.

- Propulsion raises warp by one (6 through 9) to future launches. Existing fleets keep their ETA.
- Industry adds 15% to ship production.
- Biology raises each population limit by 15 million and growth by 25%.

## Relationship to the original engine

The launcher runs the existing host's game creation and map export in a
temporary directory with the repository's humanoid race fixture. It never
reads a player's private orders or writes to a campaign. The web client
sends orders to one server, which checks seat ownership, advances the match
at roughly ten ticks per second and returns snapshots. Clients poll every
300 ms and interpolate fleet positions.

Classic turns sequence movement, production, waypoints and other operations
in `FGenerateTurn` in `turn.c`. Frontier has its own economy, AI and combat
in `game.py` and `expedition.py`. The new rules adapt concepts from the
original game. Classic empires, exact ship designs and diplomacy are outside
this mode.
Classic regression fixtures cover the unchanged C engine. Frontier's tests
exercise the new rules independently.
