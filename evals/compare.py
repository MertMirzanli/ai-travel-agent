"""Compares three ways to plan the same trips: one agent, the team of agents, and the team with
the lessons it wrote on OTHER trips. Nothing is saved to the database.

    python evals/compare.py learn     the team plans the LEARN trips and writes its lessons
    python evals/compare.py run       every arm plans the TEST trips
    python evals/compare.py judge     a second model grades the plans, without knowing the arm
    python evals/compare.py report    the statistics

All arms use the same small model, so a difference comes from the design and not from the model.
Every result is stored as soon as it is there (evals/compare/), and a command that is started
again only does what is missing, because the free quota can run out halfway."""
import datetime
import itertools
import json
import logging
import os
import random
import statistics
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "compare"
os.environ["LESSONS_FILE"] = str(OUT / "lessons.json")
sys.path[:0] = [str(HERE.parent), str(HERE)]

from langchain_core.messages import ToolMessage  # noqa: E402
from langchain_google_genai import ChatGoogleGenerativeAI  # noqa: E402

import agent  # noqa: E402
import lessons  # noqa: E402
from plan_check import outline_problems  # noqa: E402
from evaluate import JUDGE_MODEL, JUDGE_PROMPT, Grade, check  # noqa: E402

ROOM = 11  # requests one plan of the team may need; it starts when it can send them without waiting
START = datetime.date(2027, 4, 16)  # a Friday, so trips of four days have a Monday, when museums close
# destination, origin, days, budget, currency, travelers, interests, style, language
LEARN = [
    ("Madrid", "Istanbul", 4, 1500, "EUR", 2, ["Art", "Food"], "Balanced", "en"),
    ("Budapeşte", "Ankara", 4, 50000, "TRY", 2, ["History", "Nightlife"], "Budget", "tr"),
    ("Berlin", "İzmir", 4, 1400, "EUR", 1, ["Art", "History"], "Balanced", "tr"),
    ("Athens", "London", 4, 1300, "GBP", 2, ["History", "Food"], "Balanced", "en"),
    ("Kyoto", "Istanbul", 5, 3500, "EUR", 2, ["Culture", "Nature"], "Balanced", "en"),
    ("Gaziantep", "İstanbul", 3, 25000, "TRY", 2, ["Food", "History"], "Balanced", "tr"),
    ("Florence", "Paris", 4, 1500, "EUR", 2, ["Art", "Shopping"], "Luxury", "en"),
    ("Tiflis", "Ankara", 4, 40000, "TRY", 3, ["Food", "Nature"], "Budget", "tr"),
]
TEST = [
    ("Roma", "İstanbul", 4, 2500, "EUR", 3, ["Food", "History"], "Balanced", "tr"),
    ("Tokyo, Japan", "Istanbul", 5, 2000, "EUR", 1, ["Food", "Culture"], "Balanced", "en"),
    ("Antalya", "Ankara", 4, 40000, "TRY", 4, ["Nature", "Beach"], "Budget", "tr"),
    ("Paris", "İzmir", 4, 1000, "EUR", 2, ["Art", "Food"], "Luxury", "tr"),
    ("Marrakech", "London", 3, 1200, "GBP", 2, ["Shopping", "Food"], "Balanced", "en"),
    ("Prag", "İstanbul", 4, 60000, "TRY", 2, ["Nightlife", "History"], "Balanced", "tr"),
    ("Vienna", "Istanbul", 4, 1800, "EUR", 2, ["Art", "Culture"], "Balanced", "en"),
    ("Lizbon", "İstanbul", 4, 1600, "EUR", 2, ["Food", "Nature"], "Budget", "tr"),
    ("Amsterdam", "Berlin", 4, 1500, "EUR", 2, ["Art", "Nightlife"], "Balanced", "en"),
    ("Kapadokya", "İstanbul", 3, 35000, "TRY", 2, ["Nature", "History"], "Balanced", "tr"),
]
ARMS = {"single": (False, False), "team": (True, False), "team+lessons": (True, True)}  # team, lessons
JUDGED = ("single", "team+lessons")  # the judge's free quota is 20 requests a day
SCORES = tuple(Grade.model_fields)[:-1]

_run = threading.local()  # what the plan being made in this thread has used
_lock = threading.Lock()


def _record_usage() -> None:
    generate, turn, look = ChatGoogleGenerativeAI._agenerate, agent._run_agent_turn, agent._check_plan

    async def counting(self, *args, **kwargs):
        result = await generate(self, *args, **kwargs)
        usage = result.generations[0].message.usage_metadata or {}
        _run.calls.append([self.model, usage.get("input_tokens", 0), usage.get("output_tokens", 0)])
        return result

    async def remembering(*args, **kwargs):
        state = await turn(*args, **kwargs)
        _run.messages = state["messages"]
        return state

    def checking(state, problems_of, on_event):
        result = look(state, problems_of, on_event)
        if not state.get("draft"):
            _run.first = result.get("draft", {}).get("kinds", [])
        return result

    ChatGoogleGenerativeAI._agenerate = counting
    agent._run_agent_turn, agent._check_plan = remembering, checking


def _read(name: str) -> list[dict]:
    file = OUT / f"{name}.jsonl"
    return [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()] if file.exists() else []


def _append(name: str, row: dict) -> None:
    with _lock, (OUT / f"{name}.jsonl").open("a", encoding="utf-8") as file:
        file.write(json.dumps(row, ensure_ascii=False) + "\n")


def _plan(file: str, arm: str, trip: tuple) -> None:
    destination, origin, days, budget, currency, travelers, interests, style, language = trip
    time.sleep(agent.BACKUP_LIMIT.wait_for(ROOM if agent.TEAM else 5))  # so waiting is not counted as working
    _run.calls, _run.first, started = [], [], time.monotonic()
    try:
        result = agent.generate_travel_plan(destination, days, budget, interests, style, currency, origin, START,
                                            travelers=travelers, language=language)
    except Exception as exc:  # noqa: BLE001 - one failed trip must not lose the others
        print(arm, destination, "FAILED", str(exc)[:200], flush=True)
        return
    checks = check(_run.messages, result.plan, trip)
    row = {
        "arm": arm, "destination": destination, "seconds": round(time.monotonic() - started, 1), "calls": _run.calls,
        "first_problems": _run.first, "outline_problems": [p.kind for p in outline_problems(_run.messages)], "checks": checks, "plan": result.plan, "request": _run.messages[1].content,
        "language": language, "tools": [[m.name, m.content] for m in _run.messages if isinstance(m, ToolMessage)],
    }
    _append(file, row)
    print(arm, destination, row["seconds"], len(_run.calls), row["outline_problems"], _run.first, [k for k, ok in checks.items() if not ok], flush=True)


def _plan_all(file: str, arm: str, trips: list[tuple]) -> None:
    done = {(row["arm"], row["destination"]) for row in _read(file)}
    for trip in trips:
        if (arm, trip[0]) not in done:
            _plan(file, arm, trip)


def learn() -> None:
    lessons.START = {}  # the experiment learns from nothing
    _plan_all("learn", "team", LEARN)
    print(json.dumps(lessons.load(), ensure_ascii=False, indent=1))


def run() -> None:
    learned = lessons.load()
    lessons.record = lambda *args: None  # the TEST trips teach nothing
    for arm, (agent.TEAM, with_lessons) in ARMS.items():
        lessons.load = lambda known=learned if with_lessons else {}: known
        _plan_all("test", arm, TEST)


def judge() -> None:
    model = ChatGoogleGenerativeAI(model=JUDGE_MODEL, max_retries=1, timeout=180).with_structured_output(Grade)
    done = {(row["arm"], row["destination"]) for row in _read("grades")}

    def grade(row: dict) -> None:
        try:
            result = model.invoke(JUDGE_PROMPT.format(
                request=row["request"], language=agent.LANGUAGE_NAMES[row["language"]], plan=row["plan"],
                tools="\n\n".join(f"{name}: {content}" for name, content in row["tools"]))).model_dump()
        except Exception as exc:  # noqa: BLE001
            print(row["arm"], row["destination"], "FAILED", str(exc)[:200], flush=True)
            return
        _append("grades", {"arm": row["arm"], "destination": row["destination"], **result})
        print(row["arm"], row["destination"], [result[name] for name in SCORES], flush=True)

    # Trip by trip, so that a quota that runs out leaves complete pairs.
    order = {trip[0]: i for i, trip in enumerate(TEST)}
    rows = [row for row in _read("test") if row["arm"] in JUDGED and (row["arm"], row["destination"]) not in done]
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(grade, sorted(rows, key=lambda row: order[row["destination"]])))


def p_value(differences: list[float]) -> float:
    """Exact paired permutation test, two-sided: how often random signs give a mean at least as far from zero."""
    seen = abs(sum(differences))
    signs = list(itertools.product((1, -1), repeat=len(differences)))
    return sum(abs(sum(s * d for s, d in zip(sign, differences))) >= seen - 1e-9 for sign in signs) / len(signs)


def interval(differences: list[float], rounds: int = 10000) -> tuple[float, float]:
    """95% bootstrap interval of the mean difference."""
    rng = random.Random(1)
    means = sorted(statistics.mean(rng.choices(differences, k=len(differences))) for _ in range(rounds))
    return means[int(rounds * .025)], means[int(rounds * .975)]


def report() -> None:
    rows = {(row["arm"], row["destination"]): row for row in _read("test")}
    grades = {(row["arm"], row["destination"]): row for row in _read("grades")}
    metrics = {
        "problems in the first look-up": (rows, lambda r: len(r["outline_problems"])),
        "problems in the first draft": (rows, lambda r: len(r["first_problems"])),
        "checks passed (of 7)": (rows, lambda r: sum(r["checks"].values())),
        "seconds": (rows, lambda r: r["seconds"]),
        "model calls": (rows, lambda r: len(r["calls"])),
        "input tokens": (rows, lambda r: sum(call[1] for call in r["calls"])),
        "output tokens": (rows, lambda r: sum(call[2] for call in r["calls"])),
        **{f"judge: {name}": (grades, lambda r, name=name: r[name]) for name in SCORES},
        "judge: mean": (grades, lambda r: statistics.mean(r[name] for name in SCORES)),
    }
    for a, b in (("single", "team"), ("single", "team+lessons"), ("team", "team+lessons")):
        print(f"\n{a} -> {b}")
        for name, (source, value) in metrics.items():
            pairs = [(value(source[a, trip[0]]), value(source[b, trip[0]])) for trip in TEST
                     if (a, trip[0]) in source and (b, trip[0]) in source]
            if len(pairs) < 2:
                continue
            differences = [y - x for x, y in pairs]
            low, high = interval(differences)
            print(f"  {name}: {statistics.mean(x for x, _ in pairs):.2f} -> {statistics.mean(y for _, y in pairs):.2f}, "
                  f"difference {statistics.mean(differences):+.2f} [{low:+.2f}, {high:+.2f}], p={p_value(differences):.3f}, n={len(pairs)}")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    logging.disable(logging.WARNING)
    agent._stories = lambda destination: []
    agent.MODEL = agent.BACKUP_MODEL
    _record_usage()
    {"learn": learn, "run": run, "judge": judge, "report": report}[sys.argv[1]]()
