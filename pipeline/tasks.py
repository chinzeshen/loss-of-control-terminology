"""Helper for a Claude Code session that answers AI tasks (when there is no API key).

  python -m pipeline.tasks status                 how many tasks are waiting per step
  python -m pipeline.tasks show 4 [--start 0] [--n 5]
                                                  print instructions + tasks of step 4 (or 5)
  python -m pipeline.tasks submit 4 answers.json  check answers and queue them for the next run

answers.json is a JSON list: [{"task_id": "...", "answer": {...}}, ...]
"""
import argparse
import json
import sys

from .ai import validate
from .common import CODING_DIR, ENRICH_DIR

FOLDERS = {"4": ENRICH_DIR, "5": CODING_DIR}


def load(step):
    path = FOLDERS[step] / "pending_tasks.jsonl"
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def queued(step):
    path = FOLDERS[step] / "incoming_answers.jsonl"
    if not path.exists():
        return set()
    return {json.loads(l)["task_id"] for l in path.read_text(encoding="utf-8").splitlines() if l.strip()}


def main():
    p = argparse.ArgumentParser(prog="python -m pipeline.tasks")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    s = sub.add_parser("show")
    s.add_argument("step", choices=FOLDERS)
    s.add_argument("--start", type=int, default=0)
    s.add_argument("--n", type=int, default=5)
    s.add_argument("--all-instructions", action="store_true",
                   help="print each task's instructions (step 5 instructions differ per task)")
    u = sub.add_parser("submit")
    u.add_argument("step", choices=FOLDERS)
    u.add_argument("file")
    u.add_argument("--model", default="claude-code", help="who answered, e.g. claude-code/claude-opus-5-5")
    a = p.parse_args()

    if a.cmd == "status":
        for step in FOLDERS:
            tasks, done = load(step), queued(step)
            open_ = [t for t in tasks if t["task_id"] not in done]
            print(f"step {step}: {len(tasks)} pending, {len(done)} answered and queued, {len(open_)} still open")
        return

    tasks = load(a.step)
    if a.cmd == "show":
        done = queued(a.step)
        open_ = [t for t in tasks if t["task_id"] not in done]
        chunk = open_[a.start:a.start + a.n]
        if not chunk:
            print("No open tasks.")
            return
        print(f"# {len(open_)} open task(s) in step {a.step}; showing {a.start + 1}-{a.start + len(chunk)}\n")
        print("## Answer format (JSON schema)\n" + json.dumps(chunk[0]["schema"]) + "\n")
        for i, t in enumerate(chunk):
            if i == 0 or a.all_instructions or t["system"] != chunk[i - 1]["system"]:
                print("## Instructions\n" + t["system"] + "\n")
            print(f"===== task_id: {t['task_id']}\n{t['message']}\n")
        return

    by_id = {t["task_id"]: t for t in tasks}
    answers = json.loads(open(a.file, encoding="utf-8").read())
    ok, out = 0, []
    for rec in answers:
        task = by_id.get(rec.get("task_id"))
        if task is None:
            print(f"REJECTED {rec.get('task_id')}: unknown task id")
            continue
        if err := validate(rec.get("answer"), task["schema"]):
            print(f"REJECTED {rec['task_id']}: {err}")
            continue
        out.append(json.dumps({"task_id": rec["task_id"], "answer": rec["answer"], "model": a.model},
                              ensure_ascii=False))
        ok += 1
    with (FOLDERS[a.step] / "incoming_answers.jsonl").open("a", encoding="utf-8") as f:
        f.write("".join(l + "\n" for l in out))
    print(f"queued {ok} of {len(answers)} answer(s); run `.venv/bin/python -m pipeline` to store them")
    sys.exit(0 if ok == len(answers) else 1)


if __name__ == "__main__":
    main()
