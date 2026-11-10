#!/usr/bin/env python3
"""The Wired: interactive bits of the Ferxas profile README.

Modes
  issue  -> handles an opened issue (tic-tac-toe moves, guestbook signals).
            Reads ISSUE_TITLE and ISSUE_USER from the environment, never from argv,
            and only acts on titles that match a strict pattern.
  daily  -> rotates the "transmission of the day".

Writes the reply for the issue to $REPLY_FILE (if set) and prints ACTION=<handled|ignored>.
Only GitHub usernames (validated) and fixed strings ever reach the README.
"""
import datetime as dt
import json
import os
import random
import re
import sys
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
README = os.path.join(ROOT, "README.md")
STATE = os.path.join(ROOT, ".github", "wired", "state.json")
REPO = os.environ.get("GITHUB_REPOSITORY", "Ferxas/ferxas")
USER_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]

TRANSMISSIONS = [
    "you are not alone in the wired. someone is always reading.",
    "every commit is a memory the network refuses to forget.",
    "the boundary between the screen and the room is thinner tonight.",
    "close the world, open the next.",
    "if nobody remembers you, did you ever really exist?",
    "the wires hum louder when you stop listening.",
    "a process without a parent keeps running anyway.",
    "the network does not sleep. neither does this node.",
    "your packets were received. your silence was too.",
    "present day. present time. still compiling.",
    "there is no off switch. there is only another layer.",
    "the signal is weak but the connection is real.",
    "rewrite the protocol, not yourself.",
    "everything is connected. that is the problem and the answer.",
    "this transmission will self-update at midnight UTC.",
    "uptime is a kind of faith.",
    "the cursor blinks because it is waiting for you.",
    "we are all just nodes pretending to be people.",
    "the wired remembers the bugs you forgot.",
    "log off if you can. most of us can't.",
]


def load_state():
    if os.path.exists(STATE):
        with open(STATE, encoding="utf-8") as f:
            return json.load(f)
    return {
        "board": [""] * 9,
        "turn_count": 0,
        "game": 1,
        "stats": {"humans": 0, "wired": 0, "draws": 0},
        "last_moves": [],
        "signals": [],
        "signal_total": 0,
    }


def save_state(s):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(s, f, indent=2)


def winner(b):
    for a, c, d in LINES:
        if b[a] and b[a] == b[c] == b[d]:
            return b[a]
    if all(b):
        return "draw"
    return None


def minimax(b, player):
    w = winner(b)
    if w == "O":
        return 1, None
    if w == "X":
        return -1, None
    if w == "draw":
        return 0, None
    best = (-2, None) if player == "O" else (2, None)
    for i in range(9):
        if b[i]:
            continue
        b[i] = player
        score, _ = minimax(b, "X" if player == "O" else "O")
        b[i] = ""
        if (player == "O" and score > best[0]) or (player == "X" and score < best[0]):
            best = (score, i)
    return best


def wired_move(b, rng):
    free = [i for i in range(9) if not b[i]]
    if not free:
        return None
    # The Wired is strong but not perfect: 1 in 4 moves is pure noise.
    if rng.random() < 0.25:
        return rng.choice(free)
    return minimax(b[:], "O")[1]


def issue_link(title, body):
    q = urllib.parse.urlencode({"title": title, "body": body})
    return f"https://github.com/{REPO}/issues/new?{q}"


def render_game(s):
    b = s["board"]
    w = winner(b)
    rows = []
    for r in range(3):
        cells = []
        for c in range(3):
            i = r * 3 + c
            if b[i] == "X":
                cells.append('<td><img src="assets/ttt/x.svg" width="96" alt="X"/></td>')
            elif b[i] == "O":
                cells.append('<td><img src="assets/ttt/o.svg" width="96" alt="O"/></td>')
            elif w:
                cells.append(f'<td><img src="assets/ttt/empty-{i + 1}.svg" width="96" alt="{i + 1}"/></td>')
            else:
                link = issue_link(f"ttt|move|{i + 1}", "Just press **Submit new issue**. The Wired will answer in about a minute and update the board.")
                cells.append(f'<td><a href="{link}"><img src="assets/ttt/empty-{i + 1}.svg" width="96" alt="play {i + 1}"/></a></td>')
        rows.append("<tr>" + "".join(cells) + "</tr>")
    if w == "X":
        status = "<b>HUMAN WINS.</b> the Wired is rebooting in shame."
    elif w == "O":
        status = "<b>THE WIRED WINS.</b> resistance was statistically unlikely."
    elif w == "draw":
        status = "<b>DRAW.</b> nobody escapes, nobody wins."
    else:
        status = "your move, human. you are <b>✕</b>, the Wired is <b>◯</b>. click an empty cell."
    new_game = ""
    if w:
        new_game = f'<br/><br/><a href="{issue_link("ttt|new", "Press **Submit new issue** to start a new game.")}"><img src="https://img.shields.io/badge/▶_NEW_GAME-ff1f3d?style=for-the-badge&labelColor=000000" alt="new game"/></a>'
    st = s["stats"]
    last = " · ".join(f'<a href="https://github.com/{m["user"]}">@{m["user"]}</a> → {m["cell"]}' for m in s["last_moves"][:5]) or "nobody yet. be the first node."
    return (
        f'<div align="center">\n\n<sub>GAME #{s["game"]}</sub><br/>\n'
        f'<table align="center">{"".join(rows)}</table>\n\n{status}{new_game}\n\n'
        f'<sub>humans <b>{st["humans"]}</b> · the Wired <b>{st["wired"]}</b> · draws <b>{st["draws"]}</b></sub><br/>\n'
        f"<sub>last moves: {last}</sub>\n\n</div>"
    )


def render_signals(s):
    sig = s["signals"][:12]
    link = issue_link("signal|connect", "Press **Submit new issue** to send your signal. Your avatar will appear on the profile.")
    btn = f'<a href="{link}"><img src="https://img.shields.io/badge/📡_SEND_A_SIGNAL-00f0ff?style=for-the-badge&labelColor=000000" alt="send a signal"/></a>'
    if sig:
        faces = " ".join(
            f'<a href="https://github.com/{u}"><img src="https://github.com/{u}.png?size=80" width="48" height="48" alt="@{u}" title="@{u}"/></a>'
            for u in sig
        )
    else:
        faces = "<sub>no signals yet. the wired is quiet.</sub>"
    return (
        f'<div align="center">\n\n{btn}\n\n{faces}\n\n'
        f'<sub>{s["signal_total"]} nodes have connected so far</sub>\n\n</div>'
    )


def render_transmission():
    today = dt.datetime.now(dt.timezone.utc).date()
    idx = today.toordinal() % len(TRANSMISSIONS)
    no = today.toordinal() - dt.date(1998, 7, 6).toordinal()
    text = TRANSMISSIONS[idx]
    return (
        f'<div align="center">\n\n<code>📻 TRANSMISSION #{no} · {today.isoformat()}</code>\n\n'
        f"<b><i>“{text}”</i></b>\n\n<sub>a new transmission arrives every day at 00:00 UTC</sub>\n\n</div>"
    )


def replace_block(text, tag, content):
    pat = re.compile(rf"(<!--{tag}:START-->).*?(<!--{tag}:END-->)", re.S)
    if not pat.search(text):
        raise SystemExit(f"marker {tag} missing in README")
    return pat.sub(lambda m: f"{m.group(1)}\n{content}\n{m.group(2)}", text)


def write_readme(s):
    with open(README, encoding="utf-8") as f:
        text = f.read()
    text = replace_block(text, "TTT", render_game(s))
    text = replace_block(text, "SIGNALS", render_signals(s))
    text = replace_block(text, "TRANSMISSION", render_transmission())
    with open(README, "w", encoding="utf-8") as f:
        f.write(text)


def reply(msg):
    path = os.environ.get("REPLY_FILE")
    if path:
        with open(path, "w", encoding="utf-8") as f:
            f.write(msg)


def handle_issue(s):
    title = (os.environ.get("ISSUE_TITLE") or "").strip()
    user = (os.environ.get("ISSUE_USER") or "").strip()
    if not USER_RE.match(user):
        return "ignored"
    profile = f"https://github.com/{REPO.split('/')[0]}"

    m = re.fullmatch(r"ttt\|move\|([1-9])", title)
    if m:
        i = int(m.group(1)) - 1
        b = s["board"]
        if winner(b):
            reply(f"This game is already over. Start a new one from the [profile]({profile}).")
            return "handled"
        if b[i]:
            reply(f"Cell {i + 1} is already taken. Pick another one on the [profile]({profile}).")
            return "handled"
        b[i] = "X"
        s["last_moves"].insert(0, {"user": user, "cell": i + 1})
        s["last_moves"] = s["last_moves"][:10]
        w = winner(b)
        wired_cell = None
        if not w:
            rng = random.Random(f'{s["game"]}-{s["turn_count"]}-{user}')
            wired_cell = wired_move(b, rng)
            if wired_cell is not None:
                b[wired_cell] = "O"
            w = winner(b)
        s["turn_count"] += 1
        if w == "X":
            s["stats"]["humans"] += 1
            msg = f"✕ on cell {i + 1}. **You beat the Wired.** Glitch in the matrix logged."
        elif w == "O":
            s["stats"]["wired"] += 1
            msg = f"✕ on cell {i + 1}. ◯ answered on cell {wired_cell + 1}. **The Wired wins.**"
        elif w == "draw":
            s["stats"]["draws"] += 1
            msg = f"✕ on cell {i + 1}. **Draw.** Everyone is connected, nobody wins."
        else:
            msg = f"✕ on cell {i + 1}. ◯ answered on cell {wired_cell + 1}. Your move."
        reply(f"{msg}\n\nSee the board on the [profile]({profile}). Thanks for playing, @{user}.")
        return "handled"

    if title == "ttt|new":
        if not winner(s["board"]) and any(s["board"]):
            reply(f"A game is still running. Finish it on the [profile]({profile}).")
            return "handled"
        s["board"] = [""] * 9
        s["game"] += 1
        s["turn_count"] = 0
        reply(f"Game #{s['game']} started. Your move on the [profile]({profile}).")
        return "handled"

    if title == "signal|connect":
        if user in s["signals"]:
            s["signals"].remove(user)
        else:
            s["signal_total"] += 1
        s["signals"].insert(0, user)
        s["signals"] = s["signals"][:30]
        reply(f"Signal received, @{user}. Your node now appears on the [profile]({profile}). Welcome to the Wired.")
        return "handled"
    return "ignored"


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "daily"
    s = load_state()
    result = "handled"
    if mode == "issue":
        result = handle_issue(s)
    if result == "handled":
        save_state(s)
        write_readme(s)
    print(f"ACTION={result}")


if __name__ == "__main__":
    main()
