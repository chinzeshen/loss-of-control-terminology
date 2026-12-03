"""Shared helpers for the AI steps: Claude client, JSON requests, answer cache, cost.

Every AI answer is stored with what produced it (model, prompt version, date,
token use) under a key made from *everything* that influenced it. A rerun reuses
the stored answer unless one of those inputs changed.
"""
import hashlib
import json
import os
from datetime import datetime, timezone

from .common import info

MODEL = "claude-opus-5-5"
PRICE_IN, PRICE_OUT = 4.00, 20.00  # USD per million tokens (Claude Opus 5.5)


def key(*parts):
    """Stable short hash of anything JSON-serialisable."""
    blob = json.dumps(parts, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def get_client():
    """Return an Anthropic client, or None (with a message) if no credentials are set."""
    if not (os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")):
        info("no Claude API key - new questions go to a task file for a Claude Code session to answer")
        return None
    import anthropic
    return anthropic.Anthropic()


class AIError(Exception):
    pass


class Usage:
    def __init__(self):
        self.calls = self.tokens_in = self.tokens_out = 0

    def add(self, resp):
        self.calls += 1
        self.tokens_in += resp.usage.input_tokens or 0
        self.tokens_out += resp.usage.output_tokens or 0

    def report(self):
        if self.calls:
            cost = (self.tokens_in * PRICE_IN + self.tokens_out * PRICE_OUT) / 1e6
            info(f"Claude calls this run: {self.calls}, ~{self.tokens_in:,} tokens in / "
                 f"{self.tokens_out:,} out, est. ${cost:.2f}")


def ask_json(client, usage, system, content, schema, effort, max_tokens=16000):
    """One request whose answer must match `schema`. Returns (parsed dict, model that answered)."""
    import anthropic
    try:
        resp = client.beta.messages.create(
            model=MODEL,
            max_tokens=max_tokens,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",  # if a safety filter declines, the API retries on a fallback model
            system=system,
            messages=[{"role": "user", "content": content}],
            output_config={"effort": effort,
                           "format": {"type": "json_schema", "schema": schema}},
        )
    except anthropic.RateLimitError as e:
        raise AIError(f"rate limited ({e.message})")
    except anthropic.APIStatusError as e:
        raise AIError(f"API error {e.status_code}: {e.message}")
    except anthropic.APIConnectionError:
        raise AIError("could not reach the Claude API")
    usage.add(resp)
    if resp.stop_reason == "refusal":
        raise AIError("request declined by safety filter (also on fallback)")
    if resp.stop_reason == "max_tokens":
        raise AIError("answer was cut off (max_tokens)")
    text = next((b.text for b in resp.content if b.type == "text"), None)
    if text is None:
        raise AIError("no text in answer")
    return json.loads(text), resp.model


def validate(value, schema, path="answer"):
    """Minimal check of `value` against the JSON schemas used in this pipeline. Returns error or None."""
    t = schema.get("type")
    if "enum" in schema and value not in schema["enum"]:
        return f"{path}: {value!r} is not one of the allowed values"
    if t == "string" and not isinstance(value, str):
        return f"{path}: expected text"
    if t == "array":
        if not isinstance(value, list):
            return f"{path}: expected a list"
        for i, v in enumerate(value):
            if err := validate(v, schema["items"], f"{path}[{i}]"):
                return err
    if t == "object":
        if not isinstance(value, dict):
            return f"{path}: expected an object"
        missing = [k for k in schema.get("required", []) if k not in value]
        extra = [k for k in value if k not in schema.get("properties", {})]
        if missing or extra:
            return f"{path}: missing {missing} / unexpected {extra}"
        for k, v in value.items():
            if err := validate(v, schema["properties"][k], f"{path}.{k}"):
                return err
    return None


class Handoff:
    """Task files that let a Claude Code session answer AI tasks instead of the API.

    pending_tasks.jsonl     written by the pipeline: one task per line (task_id, system, message, schema)
    incoming_answers.jsonl  written by the answering session: {"task_id", "answer", "model"}
    On the next run, incoming answers are validated against their task's schema and stored.
    """

    def __init__(self, folder):
        self.pending_path = folder / "pending_tasks.jsonl"
        self.incoming_path = folder / "incoming_answers.jsonl"
        self.tasks = []

    def ingest(self):
        """Return {task_id: (answer, model)} for valid incoming answers; report and drop the rest."""
        if not self.incoming_path.exists():
            return {}
        prev = {}
        if self.pending_path.exists():
            for line in self.pending_path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    t = json.loads(line)
                    prev[t["task_id"]] = t
        good, bad = {}, 0
        for n, line in enumerate(self.incoming_path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
                task = prev[rec["task_id"]]
            except (json.JSONDecodeError, KeyError) as e:
                info(f"REJECTED incoming line {n}: unreadable or unknown task ({type(e).__name__})")
                bad += 1
                continue
            if err := validate(rec.get("answer"), task["schema"]):
                info(f"REJECTED {rec['task_id']}: {err}")
                bad += 1
                continue
            good[rec["task_id"]] = (rec["answer"], rec.get("model") or "claude-code")
        info(f"ingested {len(good)} answer(s) from Claude Code"
             + (f", rejected {bad} (still pending)" if bad else ""))
        self.incoming_path.unlink()
        return good

    def add(self, task_id, system, message, schema):
        self.tasks.append({"task_id": task_id, "system": system, "message": message, "schema": schema})

    def write(self, folder_label):
        self.pending_path.parent.mkdir(parents=True, exist_ok=True)
        self.pending_path.write_text("".join(json.dumps(t, ensure_ascii=False) + "\n" for t in self.tasks),
                                     encoding="utf-8")
        if self.tasks:
            info(f"{len(self.tasks)} task(s) waiting for Claude Code: "
                 f"{folder_label}/pending_tasks.jsonl (see CLAUDE.md, 'Answering AI tasks')")


class AnswerStore:
    """Append-only JSONL of AI answers; the latest answer per key wins."""

    def __init__(self, path):
        self.path = path
        self.answers = {}
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    rec = json.loads(line)
                    self.answers[rec["key"]] = rec

    def get(self, k):
        return self.answers.get(k)

    def put(self, k, record):
        record = {"key": k, "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                  **record}
        self.answers[k] = record
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        return record
