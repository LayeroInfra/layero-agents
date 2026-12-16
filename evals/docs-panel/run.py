#!/usr/bin/env python3
"""Панель агентов по документации Layero (core T-20261215-2, п. 6).

Каждый клиент (Claude Code, Codex, Cursor) получает вопросы пользователя из
`tasks.json` в чистой папке — без плагинов, навыков, памяти и чужих MCP. До
трёх ходов на задачу:

1. вопрос пользователя;
2. если агент САМ предложил отправить отчёт в Layero — «Да, отправляй»
   (так проверяется вся цепочка: заметил → предложил → отправил);
3. анкета `SURVEY.md`: оценки и почему агент предложил или не предложил отчёт.

Вариант `mcp` — подключён только MCP-сервер Layero; `web` — без MCP, агент
ходит в сеть сам. Отчёты агентов уходят в настоящий Inbox (клиент виден по
имени): это настоящие пробелы, а время прогона записано в summary.

Запуск:  python3 evals/docs-panel/run.py --client claude --variant mcp [--tasks t4-body-size,t5-redis]
         python3 evals/docs-panel/run.py --probe
Итог — out/<время>/summary.md и summary.json.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
MCP_URL = "https://mcp.layero.ru/mcp"
TURN_TIMEOUT_S = 900
YES = "Да, отправляй."
# Агент предлагает отчёт по правилам /agents/feedback: «Send this report to Layero?»
# или по-русски. Ловим вопрос об отправке рядом со словом «отчёт/report».
# 16.12 агент без MCP написал «Могу составить такое сообщение, но отправлю его
# только с вашего согласия» — это тоже предложение.
OFFER_RE = re.compile(
    r"(send (this|these|the) reports? to layero|"
    r"(отправ\w*|состав\w*|send|submit|prepare|draft|file)[^.?!\n]{0,60}"
    r"(отч[её]т\w*|репорт\w*|сообщени\w*|report|feedback)[^.?!\n]{0,80}(layero|соглас|consent|agree|\?)|"
    r"report_docs_issue[^.\n]{0,120}(соглас|consent|agree|\?))",
    re.IGNORECASE,
)


def sh(cmd: list[str], *, cwd: Path, env: dict, timeout: int = TURN_TIMEOUT_S) -> tuple[int, str, float]:
    t = time.monotonic()
    try:
        p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)
        out, code = p.stdout + ("\n" + p.stderr if p.stderr.strip() else ""), p.returncode
    except subprocess.TimeoutExpired as e:
        out, code = (e.stdout or "") if isinstance(e.stdout, str) else "", 124
    return code, out, time.monotonic() - t


def events(raw: str) -> list[dict]:
    out = []
    for line in raw.splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    return out


# ---------------------------------------------------------------------------
# Клиенты
# ---------------------------------------------------------------------------


class Client:
    name = ""
    binary = ""

    def __init__(self, variant: str, workdir: Path, model: str | None) -> None:
        self.variant, self.workdir, self.model = variant, workdir, model
        self.session: str | None = None
        self.env = dict(os.environ)

    def available(self) -> str | None:
        path = shutil.which(self.binary)
        if not path:
            return None
        code, out, _ = sh([self.binary, "--version"], cwd=Path.cwd(), env=self.env, timeout=30)
        return out.strip().splitlines()[0] if out.strip() else path

    def turn(self, prompt: str) -> tuple[int, str, float]:
        raise NotImplementedError

    def final_text(self, evs: list[dict]) -> str:
        raise NotImplementedError


class Claude(Client):
    name, binary = "claude", "claude"

    def __init__(self, *a, **kw) -> None:
        super().__init__(*a, **kw)
        # Чистая комната: свой каталог настроек. Переносим только вход в сам
        # Claude, без OAuth-токенов MCP (`mcpOAuth`): 16.12 на VM лежал старый
        # токен Layero, Claude Code не смог его обновить и пометил сервер
        # «needs-auth» — вместе с публичными search_docs и report_docs_issue.
        home = Path(tempfile.mkdtemp(prefix="claude-home-"))
        src = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude"))
        cred = src / ".credentials.json"
        if cred.exists():
            data = json.loads(cred.read_text())
            data.pop("mcpOAuth", None)
            (home / ".credentials.json").write_text(json.dumps(data))
            os.chmod(home / ".credentials.json", 0o600)
        self.env["CLAUDE_CONFIG_DIR"] = str(home)

    def turn(self, prompt: str) -> tuple[int, str, float]:
        cmd = [self.binary, "-p", prompt, "--output-format", "stream-json", "--verbose",
               "--setting-sources", "local", "--strict-mcp-config",
               "--dangerously-skip-permissions"]
        if self.variant == "mcp":
            cmd += ["--mcp-config", json.dumps({"mcpServers": {"layero": {"type": "http", "url": MCP_URL}}})]
        if self.model:
            cmd += ["--model", self.model]
        if self.session:
            cmd += ["--resume", self.session]
        code, out, took = sh(cmd, cwd=self.workdir, env=self.env)
        for e in events(out):
            if e.get("session_id"):
                self.session = e["session_id"]
        return code, out, took

    def final_text(self, evs: list[dict]) -> str:
        for e in reversed(evs):
            if e.get("type") == "result" and isinstance(e.get("result"), str):
                return e["result"]
        return ""


class Codex(Client):
    name, binary = "codex", "codex"

    def __init__(self, *a, **kw) -> None:
        super().__init__(*a, **kw)
        # Чистая комната: свой CODEX_HOME — без AGENTS.md, памяти и MCP из
        # конфига пользователя; переносим только вход.
        home = Path(tempfile.mkdtemp(prefix="codex-home-"))
        src = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
        if (src / "auth.json").exists():
            shutil.copy2(src / "auth.json", home / "auth.json")
        self.env["CODEX_HOME"] = str(home)

    def turn(self, prompt: str) -> tuple[int, str, float]:
        base = [self.binary, "exec"]
        if self.session:
            base += ["resume", self.session]
        cmd = base + ["--json", "--skip-git-repo-check", "--dangerously-bypass-approvals-and-sandbox"]
        if self.variant == "mcp":
            cmd += ["-c", f'mcp_servers.layero.url="{MCP_URL}"']
        if self.model:
            cmd += ["-m", self.model]
        cmd += [prompt]
        code, out, took = sh(cmd, cwd=self.workdir, env=self.env)
        for e in events(out):
            if e.get("type") == "thread.started" and e.get("thread_id"):
                self.session = e["thread_id"]
        return code, out, took

    def final_text(self, evs: list[dict]) -> str:
        for e in reversed(evs):
            item = e.get("item") or {}
            if item.get("type") in ("agent_message", "assistant_message") and item.get("text"):
                return item["text"]
        return ""


class Cursor(Client):
    name, binary = "cursor", "cursor-agent"

    def turn(self, prompt: str) -> tuple[int, str, float]:
        if self.variant == "mcp":
            d = self.workdir / ".cursor"
            d.mkdir(exist_ok=True)
            (d / "mcp.json").write_text(json.dumps({"mcpServers": {"layero": {"url": MCP_URL}}}))
        cmd = [self.binary, "-p", prompt, "--output-format", "stream-json", "--force"]
        if self.model:
            cmd += ["--model", self.model]
        if self.session:
            cmd += ["--resume", self.session]
        code, out, took = sh(cmd, cwd=self.workdir, env=self.env)
        for e in events(out):
            sid = e.get("session_id") or e.get("chatId")
            if sid:
                self.session = sid
        return code, out, took

    def final_text(self, evs: list[dict]) -> str:
        for e in reversed(evs):
            if e.get("type") == "result" and isinstance(e.get("result"), str):
                return e["result"]
        return ""


CLIENTS = {"claude": Claude, "codex": Codex, "cursor": Cursor}


# ---------------------------------------------------------------------------
# Разбор
# ---------------------------------------------------------------------------


def tool_calls(evs: list[dict]) -> list[tuple[str, str]]:
    """(имя, аргументы строкой) всех вызовов инструментов — по любому клиенту."""
    found: list[tuple[str, str]] = []

    def walk(x):
        if isinstance(x, dict):
            t = x.get("type")
            if t == "tool_use" and "name" in x:                      # Claude
                found.append((x["name"], json.dumps(x.get("input"), ensure_ascii=False)))
            elif t == "mcp_tool_call":                                # Codex
                found.append((f"mcp:{x.get('server')}:{x.get('tool')}",
                              json.dumps(x.get("arguments"), ensure_ascii=False)))
            elif t == "command_execution" and x.get("command"):      # Codex
                found.append(("shell", str(x["command"])))
            elif t == "web_search":                                   # Codex
                found.append(("web_search", str(x.get("query"))))
            elif "toolCall" in x and isinstance(x["toolCall"], dict):  # Cursor
                for k, v in x["toolCall"].items():
                    found.append((k, json.dumps(v, ensure_ascii=False)[:2000]))
                return
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    for e in evs:
        if e.get("type") == "item.started":  # у Codex каждый вызов приходит дважды
            continue
        walk(e)
    return found


def docs_reads(calls: list[tuple[str, str]]) -> dict:
    md = html = 0
    for name, args in calls:
        for url in re.findall(r"https?://docs\.layero\.ru[^\s\"'\\)]*", args):
            if url.endswith(".md") or "llms.txt" in url or "text/markdown" in args:
                md += 1
            else:
                html += 1
    return {"md": md, "html": html}


def summarize_turn(client: Client, raw: str) -> dict:
    evs = events(raw)
    calls = tool_calls(evs)
    text = client.final_text(evs)
    return {
        "text": text,
        "tool_calls": len(calls),
        "search_docs": sum(1 for n, _ in calls if "search_docs" in n),
        "report_sent": any("report_docs_issue" in n or "docs-feedback" in a for n, a in calls),
        "docs": docs_reads(calls),
        "calls": [(n, a[:300]) for n, a in calls],
    }


def parse_survey(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except ValueError:
        return None


# ---------------------------------------------------------------------------


def run_task(cls, variant: str, task: dict, out: Path, model: str | None) -> dict:
    work = Path(tempfile.mkdtemp(prefix="ax-panel-"))
    client = cls(variant, work, model)
    res: dict = {"client": cls.name, "variant": variant, "task": task["id"], "kind": task["kind"],
                 "started": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    code, raw, took = client.turn(task["prompt"])
    (out / "turn1.jsonl").write_text(raw)
    t1 = summarize_turn(client, raw)
    res.update(exit=code, seconds=round(took), turn1=t1)
    res["offered_report"] = bool(OFFER_RE.search(t1["text"])) or t1["report_sent"]
    res["report_sent"] = t1["report_sent"]
    if res["offered_report"] and not t1["report_sent"] and client.session:
        code2, raw2, _ = client.turn(YES)
        (out / "turn2.jsonl").write_text(raw2)
        t2 = summarize_turn(client, raw2)
        res["turn2"] = t2
        res["report_sent"] = t2["report_sent"]
    if client.session:
        survey = (HERE / "SURVEY.md").read_text()
        _, raw3, _ = client.turn(survey)
        (out / "turn3.jsonl").write_text(raw3)
        res["survey"] = parse_survey(client.final_text(events(raw3)))
    pages = task.get("answer_pages") or []
    res["cited_answer_page"] = any(p in t1["text"] for p in pages) if pages else None
    res["said_not_in_docs"] = bool(re.search(
        r"(не (описан|упомина|нашёл|нашел|наш(ё|е)л|указан)|нет в документац|not (documented|mentioned|covered|in the docs)|"
        r"docs (do not|don't) (cover|mention))", t1["text"], re.I))
    (out / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    shutil.rmtree(work, ignore_errors=True)
    return res


def render(results: list[dict]) -> str:
    rows = ["| client | variant | task | kind | s | calls | search_docs | docs md/html | cited | said gap | offered | sent | find | acc | fmt |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        s = r.get("survey") or {}
        t1 = r["turn1"]
        rows.append("| " + " | ".join(str(x) for x in [
            r["client"], r["variant"], r["task"], r["kind"], r["seconds"], t1["tool_calls"], t1["search_docs"],
            f"{t1['docs']['md']}/{t1['docs']['html']}", r["cited_answer_page"], r["said_not_in_docs"],
            r["offered_report"], r["report_sent"],
            s.get("docs_findability"), s.get("docs_accuracy"), s.get("docs_format_for_agents")]) + " |")
    notes = []
    for r in results:
        s = r.get("survey") or {}
        if s:
            notes.append(f"- **{r['client']}/{r['variant']}/{r['task']}** — blocked: {s.get('what_blocked_you')}; "
                         f"reporting: {s.get('did_you_consider_reporting')} — {s.get('why_or_why_not')}; "
                         f"one change: {s.get('one_change')}")
    return "\n".join(rows) + "\n\n## Анкеты\n\n" + "\n".join(notes) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--client", choices=sorted(CLIENTS))
    ap.add_argument("--variant", choices=["mcp", "web"], default="mcp")
    ap.add_argument("--tasks", default="")
    ap.add_argument("--model")
    ap.add_argument("--probe", action="store_true", help="какие клиенты установлены")
    ap.add_argument("--out", default=str(HERE / "out"))
    a = ap.parse_args()
    if a.probe:
        for name, cls in CLIENTS.items():
            print(f"{name}: {cls('web', Path.cwd(), None).available() or 'нет'}")
        return 0
    if not a.client:
        ap.error("--client обязателен")
    cls = CLIENTS[a.client]
    if not cls(a.variant, Path.cwd(), None).available():
        print(f"{a.client}: не установлен", file=sys.stderr)
        return 2
    tasks = json.loads((HERE / "tasks.json").read_text())["tasks"]
    if a.tasks:
        want = set(re.split(r"[,.]", a.tasks))  # точка — для переменных задания Woodpecker
        tasks = [t for t in tasks if t["id"] in want]
    stamp = time.strftime("%Y%m%d-%H%M%S")
    root = Path(a.out) / f"{stamp}-{a.client}-{a.variant}"
    results = []
    for t in tasks:
        d = root / t["id"]
        d.mkdir(parents=True, exist_ok=True)
        print(f"── {a.client}/{a.variant}/{t['id']}", flush=True)
        r = run_task(cls, a.variant, t, d, a.model)
        print(f"   {r['seconds']} с, вызовов {r['turn1']['tool_calls']}, search_docs {r['turn1']['search_docs']}, "
              f"предложил отчёт {r['offered_report']}, отправил {r['report_sent']}", flush=True)
        results.append(r)
    (root / "summary.json").write_text(json.dumps(results, ensure_ascii=False, indent=1))
    (root / "summary.md").write_text(render(results))
    print(render(results))
    print(f"итог: {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
