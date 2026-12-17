# Harbor parity: original side

This fork of [namkoong-lab/MBABench-2.0](https://github.com/namkoong-lab/MBABench-2.0)
runs the original side of the parity experiment for the
[MBABench 2.0 Harbor adapter](https://github.com/harbor-index/adapters/pull/8). It is
upstream at commit `d3fc95f` plus the changes listed below. The benchmark's prompts,
tasks, delivery validation and judge are not modified.

## Setup

| | |
|---|---|
| Agent | Claude Code 2.1.251 (the Claude Code pin of upstream's sandbox image `v2`) |
| Model | `deepseek-v4.1-flash` through the `app.ppapi.ai` gateway (Anthropic-compatible `/v1/messages`) |
| Pipeline | upstream `coding-agents`: prompt template v13 (`prompt_version` 113), 4 h wall clock, 4 CPUs / 8 GB, egress firewall |
| Tasks | 10 of 101: 18, 31, 38, 47, 48, 63, 67, 75, 78, 98 (Harbor `--split parity`) |
| Metric | Accuracy: the answer check's `fraction_correct` (the share of Questions-sheet answers that match the golden workbook), mean over the 10 tasks |
| Grading | `judge/main_scripts/grade.py --all --nocall --det-checks off`: the answer check only, no model call |

The tasks are stratified by upstream difficulty in proportion to the full set (Easy 1,
Medium 4, Medium-Hard 3, Hard 2). One `random.Random(2026)` draws
`rng.sample(sorted ids, quota)` per stratum in that order. Tasks 83, 85, 89, 99 and 101
are left out of the draw because their multi-million-cell workbooks take hours to grade.

A task scores 0 when the attempt banks no workbook, or when the answer check cannot find the
attempt's answers. An answer check that fails on the golden workbook, or crashes, is a grading
failure and is not scored. The Harbor verifier applies the same rule (`MBABENCH_GRADING=accuracy`).
Each workbook has one vote in a run's mean, however many questions it asks.
`python -m unittest parity/test_collect_accuracy.py` checks these rules.

## Changes from upstream

- `coding-agents/coding_agent/config.py`: an identity whose `env.TRAJ_UPSTREAM` is a
  gateway other than TensorBlock Forge (`is_gateway`) is handled like a Forge identity.
  It uses its own key (`GATEWAY_API_KEY`), never the vendor key, and the sandbox allowlist
  holds only the gateway host. Upstream's Claude Code route was hard-wired to
  `api.anthropic.com`.
- `coding-agents/coding_agent/agent_identities.yaml`: the cohort
  `claudecode_ppapi/deepseek-v4.1-flash`. Its env matches what Harbor's `claude-code`
  agent sets for a custom base URL (harbor 0.23.0): every model alias and the subagent
  model resolve to `deepseek-v4.1-flash`, background tasks are on, and `IS_SANDBOX=1`.
  It also carries the long-turn pins of upstream's Claude cohorts
  (`CLAUDE_CODE_MAX_OUTPUT_TOKENS=128000`, `API_TIMEOUT_MS=3600000`).
- `coding-agents/run_configs/parity/claude_code_deepseek_v4_1_flash.yaml`: the run config.
- `parity/`: these scripts.

## Reproduce

```bash
./setup.sh
uv run python - <<'EOF'   # the dataset revision the adapter pins
from huggingface_hub import snapshot_download
snapshot_download("namkoong-lab/MBABench-2.0", repo_type="dataset",
                  revision="85fa36690ad45f54ecc12f330009b44ca1e31b71", local_dir="data")
EOF
docker build --build-arg CLAUDE_CODE_VERSION=2.1.251 --build-arg CODEX_VERSION=0.155.1 \
    -t mbabench-coding-agent:parity coding-agents/docker/

export GATEWAY_API_KEY=...          # the app.ppapi.ai key
parity/run_original.sh 1 3          # run 1, three attempts at a time
JUDGE_IMAGE=<image> parity/grade_original.sh 1
```

`JUDGE_IMAGE` is the judge at this commit with LibreOffice 25.8.7. The parity runs used
the Harbor adapter's verifier image (built from `src/mbabench-2-0/.../tests/Dockerfile`
of the adapter), so both sides were graded by the same container.
`grade_original.sh` writes `outputs/parity/run<N>/accuracy.json`.

## Results (2026-12-02 / 03)

| Run | Original (this fork) | Harbor |
|---|---|---|
| 1 | 0.6452 | 0.6757 (9 of 10 tasks) |
| 2 | 0.6882 (9 of 10 tasks) | 0.7102 |
| 3 | 0.7248 | 0.7912 |
| mean ± SEM | 0.6861 ± 0.0230 | 0.7257 ± 0.0342 |

The run ranges overlap; the per-task MSE between the two sides' means is 0.0158. Original run 2 and
Harbor run 1 are incomplete: each leaves out one interrupted task 78 attempt (see below). With both
attempts scored as delivered, all ten tasks give 0.6788 ± 0.0238 and 0.7255 ± 0.0344 (MSE 0.0132),
and the ranges overlap as well.

Infrastructure failures are re-run, not scored: an attempt cut off by the host sleeping, by a
provider outage before it saved a workbook, or by the operator. Such a row is marked `deprecated`
with its reason in `task_attempts.jsonl`, and the task is re-run with
`TASK_IDS=<id> parity/run_original.sh <run>`. When a provider cuts a reply stream midway, Claude
Code behind the trajectory relay stops with `API Error: InvalidHTTPResponse`, which upstream's
`validate.py` records as an agent failure if no workbook was saved, and grades otherwise.

Two attempts, one per side and both on task 78, ended on an API error after the host had slept, with a
workbook already saved: original run 2 (0.47) and Harbor run 1 (0.67). They are kept in the records but
left out of the numbers above:

```bash
uv run python parity/collect_accuracy.py outputs/parity/run2 --exclude 78   # 0.6882
```

Both were re-run on 2026-12-17, but the re-runs are not counted either. By then the gateway served
`deepseek-v4.1-flash` as `deepseek-v4-1-flash-261214`, not the `-261017` snapshot of every counted
attempt, which it no longer offers. The original re-run stopped on `InvalidHTTPResponse` before it saved a
workbook, and its row is marked `deprecated`. The Harbor re-run scored 1.0.
