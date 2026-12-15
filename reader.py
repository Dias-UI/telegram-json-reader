import json, re, time, secrets, sys, subprocess, webbrowser, mimetypes, os
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit, parse_qs
from bisect import bisect_left

home = Path(__file__).resolve().parent
root = home.parent
chats = []
errors = []
recovered = 0
owners = set()
notes = []


def text(x):
    if isinstance(x, list):
        return "".join(map(text, x))
    if isinstance(x, dict):
        return text(x.get("text"))
    return str(x or "")


def parse(s):
    try:
        return json.loads(s), False
    except json.JSONDecodeError:
        m = re.search(r'"messages"\s*:\s*\[', s)
        if not m:
            raise
        d = json.loads(s[: m.end()] + "]}")
        i = m.end()
        dec = json.JSONDecoder()
        while True:
            i = re.compile(r"[\s,]*").match(s, i).end()
            try:
                o, i = dec.raw_decode(s, i)
            except ValueError:
                break
            if not isinstance(o, dict):
                break
            d["messages"].append(o)
        if not d["messages"]:
            raise
        return d, True


def load():
    global recovered
    chats.clear()
    errors.clear()
    notes.clear()
    owners.clear()
    recovered = 0
    for folder, dirs, files in os.walk(root):
        dirs[:] = [
            x
            for x in dirs
            if x
            not in (
                home.name,
                "photos",
                "files",
                "video_files",
                "stickers",
                "voice_messages",
                "round_video_messages",
                "animations",
                "profile_pictures",
                "chats",
            )
        ]
        for f in files:
            if not f.lower().endswith(".json"):
                continue
            p = Path(folder) / f
            src = str(p.relative_to(root))
            try:
                d, bad = parse(p.read_text(encoding="utf-8-sig"))
                if not isinstance(d, dict):
                    continue
                if bad:
                    recovered += 1
                    notes.append(
                        src
                        + " — unfinished JSON. Read "
                        + format(len(d["messages"]), ",")
                        + " complete messages; other backups are included."
                    )
                uid = d.get("personal_information", {}).get("user_id")
                if uid:
                    owners.add("user" + str(uid))
                for c in (
                    [d]
                    if "messages" in d
                    else [
                        x
                        for k in ("chats", "left_chats")
                        for x in d.get(k, {}).get("list", [])
                    ]
                ):
                    rows = []
                    for m in c["messages"]:
                        a = m.get("from") or m.get("actor") or "Telegram"
                        file = m.get("photo") or m.get("file") or ""
                        body = text(m.get("text")) or str(
                            m.get("action")
                            or m.get("media_type")
                            or (
                                "Photo"
                                if m.get("photo")
                                else "Attachment"
                                if file
                                else m.get("type", "Message")
                            )
                        ).replace("_", " ")
                        rows.append(
                            [
                                m.get("date", "")[:19],
                                a,
                                body,
                                m.get("from_id", ""),
                                file,
                                m.get("id"),
                                m.get("reply_to_message_id"),
                            ]
                        )
                    rows.sort(key=lambda r: r[0])
                    name = (
                        "Saved Messages"
                        if c.get("type") == "saved_messages"
                        else c.get("name")
                    )
                    if not name and c.get("type") == "personal_chat":
                        name = next(
                            (
                                r[1]
                                for r in reversed(rows)
                                if r[3] == "user" + str(c.get("id"))
                                and r[1] != "Telegram"
                            ),
                            None,
                        )
                    name = name or "Unnamed chat"
                    chats.append(
                        dict(
                            key=(c.get("type"), c.get("id"))
                            if c.get("id") is not None
                            else ("source", len(chats)),
                            rows=rows,
                            folder=p.parent,
                            meta=[
                                name,
                                src,
                                len(rows),
                                rows[-1][0] if rows else "",
                                rows[-1][2][:90] if rows else "",
                                bad,
                            ],
                        )
                    )
                del d
            except Exception as e:
                errors.append(src + " — " + str(e))
    groups = {}
    for chat in chats:
        groups.setdefault(chat["key"], []).append(chat)
    chats.clear()
    for group in groups.values():
        group.sort(key=lambda x: (len(x["rows"]), not x["meta"][5]), reverse=True)
        primary = group[0]
        if len(group) > 1:
            merged = {}
            files = {}
            for chat in group:
                for row in chat["rows"]:
                    key = row[5] if row[5] is not None else ("unknown", id(row))
                    old = merged.setdefault(key, row)
                    if not old[2] and row[2]:
                        old[2] = row[2]
                    f = row[4]
                    if f and not f.startswith("("):
                        files.setdefault(key, []).append((chat["folder"], f))
                        old[4] = files[key][0][1]
            rows = sorted(merged.values(), key=lambda x: x[0])
            primary["rows"] = rows
            primary["files"] = files
            primary["meta"][1:] = [
                " + ".join(x["meta"][1] for x in group),
                len(rows),
                rows[-1][0] if rows else "",
                rows[-1][2][:90] if rows else "",
                all(x["meta"][5] for x in group),
            ]
        chats.append(primary)
    chats.sort(key=lambda c: c["meta"][3], reverse=True)


def page(c, i, date=""):
    rows = chats[c]["rows"]
    n = len(rows)
    if date:
        i = min(n - 1, bisect_left(rows, date, key=lambda r: r[0]))
    if i < 0:
        i = n - 1
    start = max(0, min(i - 45, n - 100))
    result = []
    for j, r in enumerate(rows[start : start + 100], start):
        dt, a, b, u, f, mid, reply = r
        result.append([dt, a, b, u in owners, Path(f).name if f else "", reply, j])
    return dict(rows=result, target=i)


def search(q, c, skip=0):
    out = []
    q = q.casefold()
    for k in [c] if c >= 0 else range(len(chats)):
        rows = chats[k]["rows"]
        for i in reversed(range(len(rows))):
            dt, a, b, u, f, *_ = rows[i]
            pos = b.casefold().find(q)
            if pos < 0 and q not in a.casefold() and q not in f.casefold():
                continue
            if skip:
                skip -= 1
                continue
            out.append([k, i, dt, a, b[max(0, pos - 45) : max(0, pos) + 90]])
            if len(out) == 51:
                return out
    return out


token = "/" + secrets.token_urlsafe(24) + "/"
last = time.monotonic()


def attachment(c, i):
    if c < 0 or i < 0:
        raise ValueError()
    chat = chats[c]
    row = chat["rows"][i]
    for base, f in chat.get("files", {}).get(row[5], [(chat["folder"], row[4])]):
        rel = Path(f)
        if not f or rel.anchor or ".." in rel.parts or ":" in f:
            continue
        path = (base / rel).resolve()
        if (
            path.is_relative_to(base.resolve())
            and path.is_relative_to(root.resolve())
            and path.is_file()
        ):
            return path
    raise ValueError()


def open_native(c, i):
    path = attachment(c, i)
    if path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp", ".gif", ".pdf"}:
        raise ValueError()
    os.startfile(path)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        host = "127.0.0.1:" + str(self.server.server_port)
        if (
            self.headers.get("Host") != host
            or self.headers.get("Origin") != "http://" + host
        ):
            return self.send_error(403)
        if self.path.startswith(token + "open?"):
            try:
                q = parse_qs(urlsplit(self.path).query)
                open_native(int(q["c"][0]), int(q["i"][0]))
            except (OSError, ValueError, KeyError, IndexError, OverflowError):
                return self.send_error(400)
            self.send_response(204)
            self.end_headers()
            return
        if (
            self.path != token + "theme"
            or self.headers.get("Origin")
            != "http://127.0.0.1:" + str(self.server.server_port)
            or self.headers.get("Content-Length") != "1"
        ):
            return self.send_error(403)
        (home / "theme.txt").write_text(
            "dark" if self.rfile.read(1) == b"1" else "light"
        )
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        global last
        url = urlsplit(self.path)
        if not url.path.startswith(token) or self.headers.get(
            "Host"
        ) != "127.0.0.1:" + str(self.server.server_port):
            return self.send_error(404)
        last = time.monotonic()
        op = url.path[len(token) :]
        args = parse_qs(url.query)
        g = lambda k, d="": args.get(k, [d])[0]
        try:
            c = int(g("c", "-1"))
            i = int(g("i", "-1"))
            mime = "application/json"
            stream = None
            if not op:
                data = (
                    (home / "reader.html")
                    .read_bytes()
                    .replace(
                        b"__MODE__",
                        b"dark"
                        if (home / "theme.txt").exists()
                        and (home / "theme.txt").read_text().strip() == "dark"
                        else b"light",
                    )
                )
                mime = "text/html; charset=utf-8"
            elif op == "media":
                try:
                    path = attachment(c, i)
                except ValueError:
                    return self.send_error(404)
                if (
                    path.suffix.lower()
                    not in ".jpg .png .jpeg .webp .gif .mp4 .webm .ogg .opus .m4a .mp3 .pdf .wav .xlsb .xlsx .xls .docx .doc .pptx .zip .csv .txt".split()
                ):
                    return self.send_error(404)
                mime = mimetypes.guess_type(path.name)[0] or ""
                stream = path.open("rb")
                mime = mime or "application/octet-stream"
            else:
                if op == "list":
                    obj = [[x["meta"] for x in chats], notes + errors]
                elif op == "page":
                    obj = page(c, i, g("date"))
                elif op == "search":
                    obj = search(g("q"), c, int(g("skip", "0")))
                elif op == "reply":
                    obj = next(
                        (j for j, r in enumerate(chats[c]["rows"]) if r[5] == i), -1
                    )
                elif op == "ping":
                    obj = True
                else:
                    return self.send_error(404)
                data = json.dumps(obj).encode()
            self.send_response(200)
            if (
                stream
                and path.suffix.lower()
                in ".xlsb .xlsx .xls .docx .doc .pptx .zip .csv .txt".split()
            ):
                from urllib.parse import quote

                self.send_header(
                    "Content-Disposition",
                    "attachment; filename*=UTF-8''" + quote(path.name),
                )
            self.send_header("Content-Type", mime)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'",
            )
            self.send_header(
                "Content-Length", str(path.stat().st_size if stream else len(data))
            )
            self.end_headers()
            if stream:
                import shutil

                with stream:
                    shutil.copyfileobj(stream, self.wfile)
            else:
                self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except Exception:
            self.send_error(400)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.timeout = 3
    last = time.monotonic()
    url = "http://127.0.0.1:" + str(server.server_port) + token
    edge = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
    if "--test" in sys.argv:
        print(url, flush=True)
    elif edge.exists():
        subprocess.Popen([str(edge), "--app=" + url])
    else:
        webbrowser.open(url)
    load()
    while time.monotonic() - last < 300:
        server.handle_request()
