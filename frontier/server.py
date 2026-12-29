"""One private Frontier match per process, for solo or trusted LAN play."""

import argparse
import csv
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile
import threading
import time
import sys

from game import Game, HOUSES, settle
import production
from expedition import Expedition

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
HOST = ROOT / "dist/host-release/bin/stars-host"


def read_map(path):
    with path.open(encoding="cp1252", newline="") as src:
        rows = csv.reader(src, delimiter="\t")
        next(rows)
        return [(int(x), int(y), name) for _, x, y, name in rows]


def generate(host, seed):
    # Only run the native loader on bundled inputs, never client uploads.
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        shutil.copyfile(ROOT / "tests/scaffold/fixtures/newgame/tiny/humanoid.r1",
                        work / "human.r1")
        definition = (f"Frontier\n1 1 1 {seed}\n0 0 0 0 0 1 0\n1\nhuman.r1\n"
                      + "0\n" * 8 + "game.xy\n")
        (work / "game.def").write_text(definition)
        for flags in ([f"-s{seed}", "-a", "game.def"], ["-dm", "game.m1"]):
            subprocess.run([host, *flags], cwd=work, check=True, timeout=30)
        return read_map(work / "game.map")


class Room:
    def __init__(self, rows, campaign=None, rules=Game):
        self.rows = rows
        self.game = rules(rows)
        self.invite = secrets.token_urlsafe(18)
        self.keys = [secrets.token_urlsafe(24)]
        self.lock = threading.Lock()
        self.campaign = campaign
        self.save_error = False
        self.saved_at = 0
        self.last_save = time.monotonic()

    @classmethod
    def restore(cls, path):
        data = json.loads(path.read_text(encoding="utf8"))
        if data["format"] not in ("frontier-1", "frontier-2", "frontier-3", "frontier-4", "frontier-5", "expedition-1", "expedition-2"):
            raise ValueError("Unsupported campaign format")
        state = data["game"]
        rows = [(p["x"], p["y"], p["name"]) for p in state["worlds"]]
        room = cls(rows, path, Expedition if data["format"].startswith("expedition-") else Game)
        if data["format"] == "frontier-1":
            for p in state["worlds"]:
                settle(p)
            state.update(tech=room.game.tech, science=room.game.science)
        if data["format"] in ("frontier-1", "frontier-2"):
            state["pace"] = room.game.pace
        if data["format"] in ("frontier-2", "frontier-3"):
            for p in state["worlds"]:
                production.initialize(p)
        if data["format"] not in ("frontier-5", "expedition-2"):
            # Retire the separate forge economy without changing local inventory.
            state.pop("stock", None)
            for p in state["worlds"]:
                p.pop("level", None)
                p.pop("ore", None)
        if (state.keys() != vars(room.game).keys() or
                state["pace"] not in (.25, .5, 1) or
                not 1 <= len(data["keys"]) == state["humans"] <= len(HOUSES) or
                state["homes"] != room.game.homes or
                state["phase"] not in ("lobby", "paused", "live", "over")):
            raise ValueError("Inconsistent campaign")
        vars(room.game).update(state)
        room.keys = data["keys"]
        room.invite = data["invite"]
        room.saved_at = room.game.time
        if room.game.phase == "live":
            room.game.phase = "paused"
        return room

    def checkpoint(self):
        # Called under the room lock. Never truncate the previous checkpoint.
        if not self.campaign:
            return
        temp = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf8", delete=False,
                                             dir=self.campaign.parent) as out:
                temp = Path(out.name)
                json.dump(dict(format="expedition-2" if isinstance(self.game, Expedition) else "frontier-5",
                               keys=self.keys, invite=self.invite,
                               game=vars(self.game)), out, allow_nan=False)
                out.flush()
                os.fsync(out.fileno())
            temp.replace(self.campaign)
            self.saved_at = self.game.time
            self.last_save = time.monotonic()
            self.save_error = False
        except OSError as err:
            if not self.save_error:
                print(f"Campaign save failed: {err}", file=sys.stderr)
            self.save_error = True
        finally:
            if temp:
                temp.unlink(missing_ok=True)


    def request(self, key, data):
        with self.lock:
            game = self.game
            if key == self.invite and data == {"action": "join"}:
                if game.phase != "lobby" or game.humans >= len(HOUSES):
                    raise ValueError("Lobby full or already started")
                key = secrets.token_urlsafe(24)
                self.keys.append(key)
                game.humans += 1
            if key not in self.keys:
                raise ValueError("Open your private command link")
            seat = self.keys.index(key)
            if data.get("action") == "reset" and seat == 0 and game.phase == "over":
                self.game = game = type(game)(self.rows)
                game.humans = len(self.keys)
            elif data.get("action") not in ("state", "join"):
                game.order(seat, data.get("action"), data.get("source"),
                           data.get("target"), data.get("share"))
            if data.get("action") != "state":
                self.checkpoint()
            return json.dumps(dict(game.snapshot(seat), seat=seat, key=key,
                                   saved=self.saved_at if self.campaign else None,
                                   saveError=self.save_error,
                                   invite=self.invite if seat == 0 else None)).encode()

    def run(self):
        while True:
            time.sleep(.1 / self.game.pace)
            with self.lock:
                live = self.game.phase == "live"
                self.game.tick(.1)
                if live and (time.monotonic() - self.last_save >= 5 or self.game.phase == "over"):
                    self.checkpoint()


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(4)

    def log_message(self, *args):
        pass

    def reply(self, body, mime, status=200):
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        assets = {"/": ("index.html", "text/html"), "/game.js": ("game.js", "text/javascript"),
                  "/style.css": ("style.css", "text/css")}
        if self.path not in assets:
            return self.send_error(404)
        name, mime = assets[self.path]
        self.reply((HERE / name).read_bytes(), mime)

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if self.path != "/command" or not 0 < length <= 512:
                raise ValueError("Invalid request")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("Expected an order")
            result = self.server.room.request(self.headers.get("X-Key"), data)
        except ValueError as err:
            return self.reply(json.dumps(dict(error=str(err))).encode(), "application/json", 400)
        self.reply(result, "application/json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--host", type=Path, default=HOST.with_suffix(".exe") if os.name == "nt" else HOST)
    parser.add_argument("--map", type=Path, help="Stars! -dm report")
    parser.add_argument("--seed", type=int, default=12345)
    parser.add_argument("--campaign", type=Path, help="Create or resume a private .frontier file")
    parser.add_argument("--conquest", action="store_true", help="Start with the previous open-map rules")
    args = parser.parse_args()
    if not 1 <= args.seed <= 32767:
        parser.error("seed must be 1..32767")
    if args.campaign and args.campaign.suffix != ".frontier":
        parser.error("Campaign filenames must end in .frontier")
    if args.campaign and args.campaign.exists():
        try:
            room = Room.restore(args.campaign)
        except (ValueError, KeyError, TypeError, OSError, IndexError) as err:
            parser.error(f"Cannot resume campaign: {err}")
    else:
        rows = read_map(args.map) if args.map else generate(args.host.resolve(), args.seed)
        if len(set((x, y) for x, y, _ in rows)) < 4:
            parser.error("Need at least four distinct worlds")
        room = Room(rows, args.campaign, Game if args.conquest else Expedition)
    with ThreadingHTTPServer((args.bind, args.port), Handler) as server:
        server.room = room
        room.checkpoint()
        if room.save_error:
            parser.error("Cannot write campaign")
        threading.Thread(target=room.run, daemon=True).start()
        print(f"Private command link: http://{args.bind}:{server.server_port}/#key={room.keys[0]}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            with room.lock:
                room.checkpoint()
