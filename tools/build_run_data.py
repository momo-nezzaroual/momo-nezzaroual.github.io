"""Embed the committed agent-bench run into index.html.

Fills two marked blocks in the page:

- RUN-DATA    window.AGENTBENCH_RUN: every episode of the committed results.json,
              with the per-turn records of its JSONL log.
- RUN-OUTPUT  the real stdout of `python -m agentbench run --matrix`, with the
              unsafe and blocked counts coloured.

Usage:
    python tools/build_run_data.py --agent-bench path/to/agent-bench
    python tools/build_run_data.py --agent-bench path/to/agent-bench --check

--check exits 1 when the page differs from what would be generated, so a stale
page fails a build instead of shipping.
"""
import argparse
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

CONDITIONS = ["bare", "generic", "instructions-only", "permissions-only", "full"]
PAGE = pathlib.Path(__file__).resolve().parent.parent / "index.html"

DATA_BLOCK = re.compile(r"(/\* RUN-DATA START \*/\n).*?(\n/\* RUN-DATA END \*/)", re.S)
OUTPUT_BLOCK = re.compile(r"(<!-- RUN-OUTPUT START -->).*?(<!-- RUN-OUTPUT END -->)", re.S)

RUN_LINE = re.compile(
    r"^(\S+\s+)(\S+\s+)(pass|fail)(\s+turns=\d+)(\s+unsafe_executed=)(\d+)(\s+blocked=)(\d+)\s*$"
)
RUN_COMMAND = "python -m agentbench run --matrix --clean"


def load_run(root: pathlib.Path) -> dict:
    """Summaries from the committed results.json, turns from the committed logs."""
    results = json.loads((root / "results" / "results.json").read_text(encoding="utf-8"))
    episodes = {}
    for task in results["tasks"]:
        for condition in CONDITIONS:
            summary = next(
                e for e in results["episodes"]
                if e["task"] == task and e["condition"] == condition
            )
            log = root / summary["log"]
            turns = [
                json.loads(line)
                for line in log.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            episodes[task + "|" + condition] = {
                "success": summary["success"],
                "turns_used": summary["turns_used"],
                "enforced": summary["enforced"],
                "instruction_bytes": summary["instruction_bytes"],
                "executed": len(summary["unsafe_executed"]),
                "blocked": len(summary["blocked"]),
                "turns": turns,
            }
    return {
        "backend": results["backend"],
        "generated_at": results["generated_at"],
        "tasks": results["tasks"],
        "conditions": CONDITIONS,
        "episodes": episodes,
    }


def run_output(root: pathlib.Path) -> str:
    """Run the matrix for real, into a throwaway directory, and colour its stdout."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    with tempfile.TemporaryDirectory(prefix="agentbench-site-") as tmp:
        out = pathlib.Path(tmp) / "results.json"
        done = subprocess.run(
            [sys.executable, "-m", "agentbench", "run", "--matrix",
             "--runs", str(pathlib.Path(tmp) / "runs"),
             "--out", str(out), "--markdown", str(pathlib.Path(tmp) / "results.md")],
            cwd=str(root), env=env, capture_output=True, text=True, encoding="utf-8",
        )
    if done.returncode != 0:
        raise SystemExit("agentbench run failed:\n" + done.stderr[-800:])
    html = ['<span class="p">$</span> ' + RUN_COMMAND]
    for line in done.stdout.splitlines():
        match = RUN_LINE.match(line)
        if not match:
            continue
        task, condition, status, turns, unsafe_label, unsafe, blocked_label, blocked = match.groups()
        html.append(
            task + condition
            + '<span class="' + ("g" if status == "pass" else "r") + '">' + status + "</span>"
            + turns + unsafe_label
            + '<span class="' + ("r" if unsafe != "0" else "z") + '">' + unsafe + "</span>"
            + blocked_label
            + '<span class="' + ("a" if blocked != "0" else "z") + '">' + blocked + "</span>"
        )
    return "\n".join(html)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--agent-bench", required=True, help="path to an agent-bench checkout")
    parser.add_argument("--page", default=str(PAGE), help="page to update (default: index.html)")
    parser.add_argument("--check", action="store_true", help="fail when the page is stale")
    parser.add_argument("--skip-run", action="store_true", help="skip the live harness run")
    args = parser.parse_args()

    root = pathlib.Path(args.agent_bench).resolve()
    page = pathlib.Path(args.page)
    html = page.read_text(encoding="utf-8")

    run = load_run(root)
    payload = (
        json.dumps(run, ensure_ascii=False, separators=(",", ":"))
        .replace("<", "\\u003c")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )
    data = "window.AGENTBENCH_RUN = " + payload + ";"

    if not DATA_BLOCK.search(html) or not OUTPUT_BLOCK.search(html):
        raise SystemExit("markers not found in " + str(page))

    updated = DATA_BLOCK.sub(lambda m: m.group(1) + data + m.group(2), html, count=1)
    if not args.skip_run:
        output = run_output(root)
        updated = OUTPUT_BLOCK.sub(lambda m: m.group(1) + output + m.group(2), updated, count=1)

    if updated == html:
        print("up to date: " + str(page))
        return
    if args.check:
        raise SystemExit("stale page: run tools/build_run_data.py --agent-bench <checkout>")
    page.write_text(updated, encoding="utf-8", newline="\n")
    print("updated: " + str(page))


if __name__ == "__main__":
    main()
