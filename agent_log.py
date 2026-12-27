"""The record behind a plan, as HTML, in three layers: Gray Box is the trace of who ran when with
which tools, tokens and retries; White Box the decisions and the rules behind them; Evaluation how
good the plan is. Used by app.py and the web site. The last two come from audit.py."""
import html
import json

from i18n import translate
from plan_check import NO_PROBLEMS

SPECIALISTS = ("route", "guide", "budget")
TEAM = ("coordinator", *SPECIALISTS, "writer", "coach")  # the check is code, not an agent
FLOW = (("coordinator",), SPECIALISTS, ("writer",), ("check",), ("coach",))
# Three different questions: a run without errors can still give a plan nobody can travel with.
QUESTIONS = {"run": ("ran",), "plan": ("complete", "budget", "sources"), "trip": ("route", "affordable")}
MAX_REQUEST = 120
MAX_NAMES = 6


def add_change(steps: list[dict], new: list[dict], request: str) -> list[dict]:
    """The record after a change to the plan: what the team did stays readable above it."""
    number = max((step.get("change", 0) for step in steps), default=0) + 1
    return steps + [{**step, "change": number, "request": request} for step in new]


def _runs(steps: list[dict]) -> list[dict]:
    """One entry for each time an agent worked, with the tool calls it made."""
    runs, waiting = [], {}
    for step in steps:
        if step["node"] == "tool":
            waiting.setdefault(step.get("agent"), []).append(step)
        else:
            owner = step["node"] if step["node"] in SPECIALISTS else None
            runs.append({**step, "tools": waiting.pop(owner, [])})
    return runs


class _Record:
    """Writes the record of one plan, or of one change to it."""

    def __init__(self, steps: list[dict], language: str):
        self.language = language
        self.runs = _runs([step for step in steps if step["node"] != "audit"])
        self.audit = next((step["data"] for step in steps if step["node"] == "audit"), None)
        self.start = min(run["at"] for run in self.runs)
        self.total = max(max(run["at"] + run["elapsed_s"] for run in self.runs) - self.start, 0.1)
        self.tools = [tool for run in self.runs for tool in run["tools"]]

    def t(self, key: str, **values) -> str:
        """Escaped, because the values may come from a web page or the traveler."""
        return html.escape(translate(self.language, key, **values))

    def number(self, value: float) -> str:
        text = f"{value:,.0f}" if value >= 1000 or value == int(value) else f"{value:.1f}"
        return text.translate(str.maketrans(",.", ".,")) if self.language == "tr" else text

    def seconds(self, value: float) -> str:
        text = "<0.1" if value < 0.1 else f"{value:.1f}"
        return self.t("log_seconds", seconds=text.replace(".", ",") if self.language == "tr" else text)

    # ---- Gray Box

    def box(self, name: str) -> str:
        mine = [run for run in self.runs if run["node"] == name]
        tools = sum(len(run["tools"]) for run in mine)
        facts = [self.seconds(sum(run["elapsed_s"] for run in mine))] if mine else [self.t("log_idle")]
        if tools:
            facts.append(self.t("log_tool_count", count=tools))
        if len(mine) > 1:
            facts.append(self.t("log_times", count=len(mine)))
        return (f'<div class="log-agent{"" if mine else " idle"}"><b>{self.t("log_" + name)}</b>'
                f'<span>{self.t("log_role_" + name)}</span><small>{", ".join(facts)}</small></div>')

    def flow(self) -> str:
        return '<div class="log-flow">' + "".join(
            f'<div class="log-stage{" together" if len(stage) > 1 else ""}">'
            + (f'<em>{self.t("log_together")}</em>' if len(stage) > 1 else "")
            + "".join(self.box(name) for name in stage) + "</div>" for stage in FLOW) + "</div>"

    def totals(self) -> str:
        def total(key: str) -> int:
            return sum(run.get(key, 0) for run in self.runs)

        facts = (
            ("log_duration", self.seconds(self.total)), ("log_tool_calls", str(len(self.tools))),
            ("log_tokens", self.t("log_token_count", read=self.number(total("tokens_in")), written=self.number(total("tokens_out")))),
            ("log_retries", str(total("retries"))), ("log_errors", str(sum(bool(tool.get("failed")) for tool in self.tools))),
            ("log_backup", self.t("log_backup_count", count=total("backup")) if total("backup") else self.t("log_backup_no")),
        )
        return '<dl class="log-totals">' + "".join(f"<div><dt>{self.t(key)}</dt><dd>{value}</dd></div>" for key, value in facts) + "</dl>"

    def tool(self, step: dict) -> str:
        args = "".join(
            f"<dt>{html.escape(key)}</dt><dd>{html.escape(value if isinstance(value, str) else json.dumps(value, ensure_ascii=False))}</dd>"
            for key, value in step["args"].items() if value not in (None, "", []))
        return (f'<div class="log-tool"><p class="log-tool-name"><code>{html.escape(step["tool"])}</code>'
                f'<span>{self.seconds(step["elapsed_s"])}</span></p><dl><dt>{self.t("log_input")}</dt><dd><dl>{args}</dl></dd>'
                f'<dt>{self.t("log_output")}</dt><dd>{html.escape(step["result"])}</dd></dl></div>')

    def part(self, key: str, body: str) -> str:
        return f'<div class="log-part"><span class="log-label">{self.t(key)}</span><div>{body}</div></div>' if body else ""

    def row(self, run: dict) -> str:
        begin = run["at"] - self.start
        left = min(max(begin / self.total * 100, 0), 99)
        width = max(min(run["elapsed_s"] / self.total * 100, 100 - left), 1)
        detail = self.t("log_clean") if run["detail"] == NO_PROBLEMS else html.escape(run["detail"].replace("**", "").strip())
        tokens = run.get("tokens_in", 0) + run.get("tokens_out", 0)
        model = html.escape(run.get("model", "")) + (f' ({self.t("log_backup_used")})' if run.get("backup") else "")
        return (
            f'<details class="log-run"><summary><span class="log-name">{self.t("log_" + run["node"])}</span>'
            f'<span class="log-track"><i style="margin-left:{left:.1f}%;width:{width:.1f}%"></i></span>'
            f'<span class="log-time">{self.seconds(run["elapsed_s"])}</span></summary><div class="log-inside">'
            + self.part("log_when", self.t("log_from_to", start=self.number(round(begin, 1)), end=self.number(round(begin + run["elapsed_s"], 1))))
            + self.part("log_task", html.escape(run.get("task", "")))
            + self.part("log_tools", "".join(map(self.tool, run["tools"])))
            + self.part("log_found" if run["node"] == "check" else "log_report", "" if run["node"] == "agent" else detail)
            + self.part("log_model", model)
            + self.part("log_tokens", self.t("log_token_count", read=self.number(run["tokens_in"]), written=self.number(run["tokens_out"])) if tokens else "")
            + "</div></details>")

    def gray(self, team: bool) -> str:
        return self.layer("gray", self.totals() + (self.flow() if team else "")
                          + f'<p class="log-hint">{self.t("log_open")}</p>' + "".join(map(self.row, self.runs)))

    # ---- White Box

    def white(self, team: bool) -> str:
        data, answers = self.audit, []
        tools = "".join(f'<li><code>{html.escape(name)}</code> {self.t("why_" + name)}</li>' for name in data["tools"])
        answers.append(("ask_tools", self.t("why_team" if team else "why_single") + f"<ul>{tools}</ul>" if tools else self.t("why_no_tools")))

        budget = data["budget"]
        if budget:
            left = budget["remaining_budget"]
            answers.append(("ask_budget", self.t(
                "budget_over" if left < 0 else "budget_fits", total=self.number(budget["estimated_total"]),
                budget=self.number(budget["total_budget"]), left=self.number(abs(left)), currency=budget["currency"]) + " " + self.t("budget_rule")))
        else:
            answers.append(("ask_budget", self.t("budget_same")))

        dropped = "".join(f'<li>{html.escape(sight["name"])}: {self.t("dropped_" + sight["why"])}</li>' for sight in data["dropped"][:MAX_NAMES])
        eat = " " + self.t("dropped_food", offered=data["eat_offered"], used=data["eat_used"]) if data["eat_offered"] else ""
        answers.append(("ask_dropped", (f'{self.t("dropped_some")}<ul>{dropped}</ul>' if dropped else self.t("dropped_none")) + eat))

        failed = "".join(f'<li>{self.t("kind_" + kind)}: {self.t("still_open" if kind in data["open"] else "was_fixed")}</li>'
                         for kind in dict.fromkeys(data["failed"]) if kind)
        answers.append(("ask_failed", f"<ul>{failed}</ul>" if failed else self.t("failed_none")))
        if data.get("changed_days"):
            answers.append(("ask_days", self.t("days_kept", days=", ".join(map(str, data["changed_days"])))))
        answers.append(("ask_approval", self.t("approval_plan" if team else "approval_change")))
        return self.layer("white", '<dl class="log-answers">' + "".join(
            f"<div><dt>{self.t(key)}</dt><dd>{answer}</dd></div>" for key, answer in answers) + "</dl>")

    # ---- Evaluation & Quality

    def quality(self) -> str:
        data = self.audit
        passed, asked = sum(data["quality"].values()), len(data["quality"])
        budget = data["budget"] or {"remaining_budget": 0, "currency": ""}
        left = {"left": self.number(abs(budget["remaining_budget"])), "currency": budget["currency"]}
        notes = {
            "ran": self.t("quality_ran_note"), "affordable": self.t("quality_affordable_note", **left),
            "complete": self.t("quality_complete_note", days=data["days"]),
            "budget": self.t("quality_budget_note"),
            "route": self.t("quality_route_note", km=self.number(round(data["longest_km"], 1))) if data["longest_km"] is not None
            else self.t("quality_route_short"),
            "sources": self.t("quality_sources_note", found=data["found"], asked=data["asked"], eat=data["eat_used"]),
        }
        wrong = {"tools": ", ".join(data["broken"]), **left}

        def line(name: str) -> str:
            good = data["quality"][name]
            return (f'<p class="{"yes" if good else "no"}"><b>{"✓" if good else "✗"} {self.t("quality_" + name)}.</b> '
                    f'{notes[name] if good else self.t("quality_" + name + "_bad", **wrong)}</p>')

        rows = "".join(f'<div><dt>{self.t("question_" + question)}</dt><dd>{"".join(line(name) for name in names if name in data["quality"])}</dd></div>'
                       for question, names in QUESTIONS.items() if data["quality"].keys() & set(names))
        return self.layer("quality", f'<div class="log-score"><p><b>{passed}/{asked}</b><span>{self.t("quality_score")}</span></p>'
                          f'<dl class="log-answers">{rows}</dl></div><p class="log-hint">{self.t("quality_limit")}</p>')

    def layer(self, name: str, body: str) -> str:
        return (f'<div class="log-layer {name}"><h3>{self.t("layer_" + name)}</h3>'
                f'<p class="log-lede">{self.t("layer_" + name + "_note")}</p>{body}</div>')

    def layers(self, team: bool = False) -> str:
        return self.gray(team) + (self.white(team) + self.quality() if self.audit else "")


def status(steps: list[dict], language: str) -> str:
    """What was checked, in one line for the traveler: no agents, no tools."""
    audits = [step["data"] for step in steps if step["node"] == "audit"]
    if not audits:
        return ""
    def t(key: str, **values) -> str:
        return html.escape(translate(language, key, **values))

    # A change does not look everything up again. What it left out still holds.
    looked = next((data for data in reversed(audits) if data["asked"]), None)
    budget = next((data for data in reversed(audits) if "budget" in data["quality"]), None)
    good, bad = [], []
    if budget and budget["quality"]["budget"]:
        good.append(t("status_budget"))
    if looked:
        good.append(t("status_places", found=looked["found"], asked=looked["asked"]))
        unknown = looked["asked"] - looked.get("hours", 0)
        if "hours" not in looked:
            pass  # a plan from before the hours were counted, still open in a browser
        elif unknown > 0:
            bad.append(t("status_hours" if looked["hours"] else "status_no_hours", count=unknown))
        else:
            good.append(t("status_all_hours"))
    problems = set(audits[-1]["open"]) | (set(looked["open"]) & {"closed", "far", "no_food", "unknown_place"} if looked else set())
    bad += [t("quality_route_bad" if kind == "far" else "kind_" + kind) for kind in sorted(problems)]
    if audits[-1]["broken"]:
        bad.append(t("status_broken"))
    return ('<ul class="plan-status">' + "".join(f"<li>{text}</li>" for text in good)
            + "".join(f'<li class="open">{text}</li>' for text in bad) + "</ul>")


def render(steps: list[dict], language: str) -> str:
    """The whole record, or nothing for a plan that has none."""
    steps = [step for step in steps if step["node"] in ("tool", "audit") or "at" in step]  # not those of an older version
    first = [step for step in steps if not step.get("change")]
    parts, facts, team = [], "", False
    if any("at" in step and step["node"] != "tool" for step in first):
        record = _Record(first, language)
        team = any(run["node"] == "coordinator" for run in record.runs)
        agents = len({run["node"] for run in record.runs} & set(TEAM))
        quality = record.audit["quality"].values() if record.audit else []
        facts = record.t("log_facts", agents=agents if team else 1, tools=len(record.tools), passed=sum(quality), asked=len(quality))
        parts.append('<p class="log-lede">'
                     f'{record.t("log_summary", agents=agents) if team else record.t("log_single")}</p>' + record.layers(team))
    for number in sorted({step["change"] for step in steps if step.get("change")}):
        change = [step for step in steps if step.get("change") == number]
        record, request = _Record(change, language), change[0]["request"]
        name = f"“{request}”" if len(request) <= MAX_REQUEST else translate(language, "log_friends")
        parts.append(f'<details class="log-change"><summary>{record.t("log_change", request=name)}</summary>'
                     f'<p class="log-lede">{record.t("log_single")}</p>{record.layers()}</details>')
    return (f'<section class="agent-log"><details class="log-all"><summary><b>{translate(language, "log_title" if team else "log_title_single")}</b>'
            f'<span>{facts}</span></summary>{"".join(parts)}</details></section>') if parts else ""
