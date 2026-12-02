#!/usr/bin/env bash
# Original side of the MBABench 2.0 Harbor parity experiment: one run of the
# coding-agent pipeline over the 10 parity tasks, recorded under
# outputs/parity/run<N>/ (its own output root, so every run attempts every task).
#
#   GATEWAY_API_KEY=... parity/run_original.sh <run-number> [workers]
#
# TASK_IDS=31 narrows the run (the sanity check). Re-running a run number only
# re-attempts tasks without a successful row: pass TASK_IDS to re-run the
# infra failures of a run and nothing else.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUN="${1:?usage: parity/run_original.sh <run-number> [workers]}"
WORKERS="${2:-3}"
PARITY_TASKS="18,31,38,47,48,63,67,75,78,98"

export MBABENCH_OUTPUT_ROOT="$ROOT/outputs/parity/run$RUN"
cd "$ROOT"
exec uv run python -m coding_agent.run_sweep \
    --config coding-agents/run_configs/parity/claude_code_deepseek_v4_1_flash.yaml \
    --task-ids "${TASK_IDS:-$PARITY_TASKS}" \
    --workers "$WORKERS"
