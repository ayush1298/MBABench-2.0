#!/usr/bin/env bash
# Grade one original-side parity run with the unmodified judge's answer check:
#
#   grade.py --all --nocall --det-checks off
#
# --nocall skips the LLM judge (no API key is used), --det-checks off skips the
# deterministic rubric checks, so only the harness answer check runs. It runs in
# JUDGE_IMAGE: the judge at this repository's base commit (d3fc95f) with
# LibreOffice 25.8.7, the version the judge is verified against. The parity run
# used the Harbor adapter's verifier image (src/mbabench-2-0 tests/Dockerfile),
# so both sides were graded by the same container.
#
#   JUDGE_IMAGE=<image> parity/grade_original.sh <run-number>
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUN="${1:?usage: parity/grade_original.sh <run-number>}"
IMAGE="${JUDGE_IMAGE:?set JUDGE_IMAGE to the judge image}"
OUT="$ROOT/outputs/parity/run$RUN"
mkdir -p "$OUT/grade_scratch"

docker run --rm \
    -v "$ROOT/data:/data:ro" \
    -v "$OUT:/out" \
    -v "$OUT/grade_scratch:/opt/mbabench/judge/scratch" \
    -e MBABENCH_DATA_ROOT=/data \
    -e MBABENCH_OUTPUT_ROOT=/out \
    -e OPENAI_API_KEY=unused-nocall \
    -w /opt/mbabench \
    "$IMAGE" \
    python3 judge/main_scripts/grade.py --all --nocall --det-checks off --model openai/gpt-5.6-sol

cd "$ROOT"
uv run python parity/collect_accuracy.py "$OUT"
