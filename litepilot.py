"""LitePilot: a small, offline-first command-line productivity assistant."""
import argparse
import ast
import datetime as dt
import json
import math
import operator
import os
from pathlib import Path
import sqlite3
import sys
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

VERSION = "0.1.0"
HELP = """Commands
  /help                 Show this list
  /note TEXT            Save a private local note
  /notes [QUERY]        Find saved notes (literal text)
  /todo TEXT            Add a task
  /todos                List tasks
  /done ID              Complete task
  /calc EXPRESSION      Arithmetic (+ - * / // % **)
  /time                 Local date and time
  /search QUERY         Open a web search (online)
  /open URL             Open an HTTP(S) URL (online)
  /ask QUESTION         Query a configured online AI provider
  /exit                 Quit
Local commands work offline. Only /search, /open and /ask use the internet."""
MAX_LEN = 4000
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
       ast.Mod: operator.mod, ast.Pow: operator.pow}

def calculate(expr):
    """Evaluate bounded arithmetic, never Python code."""
    if not expr or len(expr) > 256:
        raise ValueError("Enter an arithmetic expression up to 256 characters.")
    def walk(node, depth=0):
        if depth > 20:
            raise ValueError("Expression too deeply nested.")
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            result = node.value
        elif isinstance(node, ast.UnaryOp) and type(node.op) in (ast.UAdd, ast.USub):
            result = walk(node.operand, depth+1)
            if type(node.op) is ast.USub:
                result = -result
        elif isinstance(node, ast.BinOp) and type(node.op) in OPS:
            x, y = walk(node.left, depth+1), walk(node.right, depth+1)
            if type(node.op) is ast.Pow and (abs(y) > 100 or abs(x) > 10**12):
                raise ValueError("Power is too large.")
            result = OPS[type(node.op)](x, y)
        else:
            raise ValueError("Only basic arithmetic is supported.")
        if type(result) not in (int, float) or not math.isfinite(result) or abs(result) > 10**100:
            raise ValueError("Result outside safe arithmetic range.")
        return result
    return walk(ast.parse(expr, mode="eval").body)

def checked_text(value):
    value = value.strip()
    if not value or len(value) > MAX_LEN:
        raise ValueError("Enter between 1 and 4,000 characters.")
    return value

class Store:
    def __init__(self, filename):
        if filename != ":memory:":
            path = Path(filename).expanduser()
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists():
                path.touch(mode=0o600)
            filename = str(path)
        self.db = sqlite3.connect(filename)
        self.db.executescript("""
          CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY, body TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY, body TEXT NOT NULL,
            done INTEGER NOT NULL DEFAULT 0 CHECK(done IN (0,1)));
        """)
    def note(self, text):
        with self.db:
            return self.db.execute("INSERT INTO notes(body) VALUES(?)", (checked_text(text),)).lastrowid
    def notes(self, query=""):
        query = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        return self.db.execute("SELECT id,body FROM notes WHERE body LIKE ? ESCAPE '\\' ORDER BY id DESC LIMIT 100", ("%"+query+"%",)).fetchall()
    def todo(self, text):
        with self.db:
            return self.db.execute("INSERT INTO tasks(body) VALUES(?)", (checked_text(text),)).lastrowid
    def todos(self):
        return self.db.execute("SELECT id,body,done FROM tasks ORDER BY done,id LIMIT 100").fetchall()
    def done(self, task_id):
        with self.db:
            return bool(self.db.execute("UPDATE tasks SET done=1 WHERE id=? AND done=0", (task_id,)).rowcount)
    def close(self):
        self.db.close()

class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Do not forward authorization headers to a redirected destination."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def ask_ai(question, environ=None):
    """Send only the explicitly entered question to an opt-in compatible API."""
    env = os.environ if environ is None else environ
    endpoint = env.get("LITEPILOT_API_URL", "").strip()
    key = env.get("LITEPILOT_API_KEY", "").strip()
    model = env.get("LITEPILOT_MODEL", "").strip()
    if not (endpoint and key and model):
        raise ValueError("Set LITEPILOT_API_URL, LITEPILOT_API_KEY and LITEPILOT_MODEL first; see README.")
    parsed = urllib.parse.urlsplit(endpoint)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
        raise ValueError("Use a trusted HTTPS chat-completions endpoint, without embedded credentials.")
    payload = json.dumps({"model": model, "messages": [
        {"role": "system", "content": "You are a concise helpful assistant. Reply in the user's language."},
        {"role": "user", "content": checked_text(question)}], "max_tokens":512}).encode("utf-8")
    request = urllib.request.Request(endpoint, data=payload, headers={
        "Authorization": "Bearer " + key, "Content-Type": "application/json",
        "User-Agent":"LitePilot/"+VERSION}, method="POST")
    try:
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=30) as response:
            raw = response.read(1_000_001)
            if len(raw) > 1_000_000:
                raise ValueError("API response exceeds size limit.")
        answer = json.loads(raw)["choices"][0]["message"]["content"]
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("Provider returned no text.")
        return answer
    except urllib.error.HTTPError as exc:
        raise ValueError(f"Provider returned HTTP {exc.code}. Check endpoint, key, model and credits.") from None
    except (urllib.error.URLError, TimeoutError):
        raise ValueError("Could not reach the provider. Check network and try again.") from None
    except (KeyError, IndexError, TypeError, json.JSONDecodeError):
        raise ValueError("Response was not compatible with chat completions.") from None

def valid_url(value):
    url = checked_text(value)
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Enter a regular http:// or https:// URL without embedded credentials.")
    return url

def dispatch(line, db, opener=webbrowser.open, ai=ask_ai):
    line = line.strip()
    if not line:
        return ""
    cmd, _, arg = line.partition(" ")
    cmd, arg = cmd.lower(), arg.strip()
    if cmd in ("/help", "help"):
        return HELP
    if cmd == "/note":
        return f"Saved note #{db.note(arg)}."
    if cmd == "/notes":
        return "\n".join(f"#{i} {t}" for i,t in db.notes(arg)) or "No matching notes."
    if cmd == "/todo":
        return f"Added task #{db.todo(arg)}."
    if cmd == "/todos":
        return "\n".join(f"[{'x' if done else ' '}] #{i} {t}" for i,t,done in db.todos()) or "No tasks yet."
    if cmd == "/done":
        if not arg.isascii() or not arg.isdecimal() or len(arg) > 18:
            raise ValueError("Enter a task ID, e.g. /done 1.")
        return "Task completed." if db.done(int(arg)) else "No open task with that ID."
    if cmd == "/time":
        return dt.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
    if cmd == "/calc":
        return str(calculate(arg))
    if cmd in ("/search", "/open"):
        url = "https://www.google.com/search?" + urllib.parse.urlencode({"q": checked_text(arg)}) if cmd == "/search" else valid_url(arg)
        return "Opened browser." if opener(url) else "Browser unavailable; URL: " + url
    if cmd == "/ask":
        return ai(checked_text(arg))
    return "Unknown command. Type /help. Use /ask QUESTION for opt-in AI."

def main(argv=None):
    parser = argparse.ArgumentParser(description="LitePilot: offline-first productivity CLI")
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("--db", default=str(Path.home()/".litepilot"/"data.sqlite3"))
    parser.add_argument("--command", "-c", help="Execute one command and exit")
    args = parser.parse_args(argv)
    db = None
    try:
        db = Store(args.db)
        if args.command is not None:
            print(dispatch(args.command, db))
            return 0
        print("LitePilot / "+VERSION+" | type /help for commands")
        while True:
            try:
                line = input("lite> ")
            except (EOFError, KeyboardInterrupt):
                print("\nBye!")
                return 0
            if line.strip().lower() in ("/exit","exit","quit"):
                print("Bye!")
                return 0
            try:
                output = dispatch(line, db)
                if output:
                    print(output)
            except (ValueError, ArithmeticError, SyntaxError, sqlite3.Error) as exc:
                print("Error:", exc)
    except (ValueError, ArithmeticError, SyntaxError, sqlite3.Error, OSError) as exc:
        print("Error:", exc, file=sys.stderr)
        return 1
    finally:
        if db is not None:
            db.close()

if __name__ == "__main__":
    raise SystemExit(main())
