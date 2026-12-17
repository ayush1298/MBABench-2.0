"""Per-task and mean Accuracy of one original-side parity run.

    uv run python parity/collect_accuracy.py outputs/parity/run<N>

Reads the run's attempt rows (attempts/<label>/task_attempts.jsonl) and the
answer_check.json files grade.py --nocall left in the run's
grade_scratch/grade_runs/<run>/<task>__attempt_<id>__.../. Writes
<run dir>/accuracy.json and prints a summary.

A task's accuracy is the answer check's fraction_correct (the share of the
Questions-sheet answers that match the golden workbook). It is 0 when the
attempt banked no workbook (agent failure, or a timeout before one was saved)
or when the answer check could not find the attempt's answers (side "attempt").
An answer check that fails on the golden workbook (side "golden") or crashes
(status "error") is a grading failure, not a score, and stops the script. That
is the rule of the Harbor verifier's MBABENCH_GRADING=accuracy mode. The run's
accuracy is the mean over the parity tasks: each workbook has one vote, however
many questions it asks.

--exclude names tasks whose attempt was interrupted by an infrastructure failure
and could not be re-run. They stay in the output, flagged, but are left out of
the run's accuracy; accuracy_all_tasks keeps the mean with them.

A parity task with no attempt row (infra_failure / needs_review are not
recorded) stops the script: re-run it, or list it in --zero to score it 0 (a
needs_review attempt delivered no solution.xlsx, which Harbor scores 0).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

PARITY_TASKS = (18, 31, 38, 47, 48, 63, 67, 75, 78, 98)
LABEL = "claudecode_ppapi/deepseek-v4.1-flash"
ATTEMPT_RE = re.compile(r"__attempt_(\d+)__")


def answer_checks(run_dir: Path) -> dict[int, dict]:
    """{attempt id: answer check}, the latest grade run winning."""
    found: dict[int, dict] = {}
    for path in sorted(run_dir.glob("grade_scratch/grade_runs/*/*/answer_check.json")):
        match = ATTEMPT_RE.search(path.parent.name)
        if match:
            found[int(match.group(1))] = json.loads(path.read_text(encoding="utf-8"))
    return found


def accuracy_of(check: dict) -> float | None:
    """fraction_correct, 0 when the attempt's answers could not be found, or None
    when the answer check itself failed (golden side, or a crash)."""
    fraction = check.get("fraction_correct")
    if check.get("status") == "ok" and fraction is not None:
        return float(fraction)
    if check.get("status") != "ok" and check.get("side") == "attempt":
        return 0.0
    return None


def mean_accuracy(per_task: list[float]) -> float:
    """Unweighted mean over tasks (answers are never pooled across workbooks)."""
    return sum(per_task) / len(per_task)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--tasks", type=int, nargs="+", default=list(PARITY_TASKS),
                        help="task ids of the run (default: the 10 parity tasks)")
    parser.add_argument("--zero", type=int, nargs="*", default=[],
                        help="parity tasks without an attempt row to score 0")
    parser.add_argument("--exclude", type=int, nargs="*", default=[],
                        help="tasks with an interrupted attempt to leave out of the mean")
    args = parser.parse_args()

    rows_file = args.run_dir.joinpath("attempts", *LABEL.split("/"), "task_attempts.jsonl")
    rows = [json.loads(line) for line in rows_file.read_text().splitlines() if line.strip()]
    by_task: dict[int, dict] = {}
    for row in rows:
        if not row.get("deprecated"):
            by_task[row["task_id"]] = row  # the latest row of a task wins
    checks = answer_checks(args.run_dir)

    tasks, problems = {}, []
    for task_id in args.tasks:
        row = by_task.get(task_id)
        if row is None:
            if task_id in args.zero:
                tasks[task_id] = {"accuracy": 0.0, "status": "no_row_scored_zero"}
            else:
                problems.append(f"task {task_id}: no attempt row")
            continue
        has_workbook = any(str(f).endswith(".xlsx") for f in row.get("attempt_files") or [])
        entry = {
            "attempt_id": row["id"],
            "agent_failed": row["agent_failed"],
            "agent_failed_reason": row["agent_failed_reason"],
            "time_taken_min": row["time_taken_min"],
            "cost": row["cost"],
        }
        if not has_workbook:
            entry.update(accuracy=0.0, status="no_workbook")
        elif row["id"] not in checks:
            problems.append(f"task {task_id}: attempt {row['id']} has no answer_check.json")
            continue
        else:
            check = checks[row["id"]]
            score = accuracy_of(check)
            if score is None:
                problems.append(
                    f"task {task_id}: answer check failed (status={check.get('status')}, "
                    f"side={check.get('side')}): {check.get('reason') or check.get('error')}")
                continue
            entry.update(
                accuracy=score,
                status=check.get("status"),
                n_questions=check.get("n_questions"),
                n_match=check.get("n_match"),
                reason=check.get("reason"),
            )
        tasks[task_id] = entry

    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    if unknown := set(args.exclude) - set(tasks):
        parser.error(f"--exclude: not in this run: {sorted(unknown)}")
    accuracy = mean_accuracy([t["accuracy"] for k, t in tasks.items() if k not in args.exclude])
    result = {"run_dir": str(args.run_dir), "label": LABEL, "accuracy": accuracy}
    if args.exclude:
        result["accuracy_all_tasks"] = mean_accuracy([t["accuracy"] for t in tasks.values()])
        result["excluded_tasks"] = sorted(args.exclude)
    result["tasks"] = {str(k): v for k, v in tasks.items()}
    (args.run_dir / "accuracy.json").write_text(json.dumps(result, indent=2) + "\n")
    for task_id, entry in tasks.items():
        note = "  excluded" if task_id in args.exclude else ""
        print(f"task {task_id:>3}: {entry['accuracy']:.4f}  {entry['status']}{note}")
    print(f"accuracy: {accuracy:.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
