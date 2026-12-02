# Local lab workflow

- Work from this repository root on Linux/WSL. Use the existing Python 3.12
  environment and uv; preserve the dependency versions in the supplied requirements.

  ```bash
  uv venv --python /usr/bin/python3 .venv
  uv pip install --python .venv/bin/python -r lab/config/requirements.txt
  uv run --no-project python lab/tools/check_frozen.py
  uv run --no-project python lab/tools/test_lab.py lab/tests/autograder -k m1 -v
  ```

- Implement the assigned milestones in `lab/src/template.py`, preserving signatures
  and return contracts. Keep the supplied engine, data, tests, manifest, guide assets
  and original assignment documentation intact. Never update hashes to accept changes.
- The user has authorized AI assistance for code, documentation and report drafting
  under the coach's permission. Keep one concise, accurate tool/purpose disclosure in
  the report's self-assessment section; leave conversational and approval history out
  of the submitted report. Never invent results, personal actions or measurements.
- Use professional, neutral, concise Vietnamese for the report and explanations.
  Keep the report natural and readable as an individual student's submission.
  Focus on what was implemented, the observed results and their meaning. Put
  reproduction commands and commit/file details in the evidence index rather
  than scattering them through the narrative. Do not split authorship per task.
  Keep raw hashes, commit IDs and code listings out of the main report narrative;
  use descriptive links to evidence and explain comparisons in natural prose.
  Retain API names and lab terms. Explain implementation in prose, use tables for
  comparisons, and link claims directly to code and generated evidence. Keep setup
  and reproduction commands in `lab/results/README.md` when useful.
- The student's confirmed name is Nguyễn Đức Khương Lam, MSSV 2A202604020.
  Use `report/individual/2A202604020_NguyenDucKhuongLam.md` and the supplied
  seven-section report structure. Mark unfinished milestones and unknown information
  accurately. Distinguish test results from rubric points and official grading.
- Preserve existing raw JSON and logs. Save additional review runs under new names;
  keep initial failures separate from later results. Generated output is evidence,
  not prose to edit. Shell pipelines saving logs must preserve failure exit codes.
- Use the supplied test runner for milestone checks. Supplemental checks may be
  reproduced inline from the results README; do not modify or add grading tests.
  M3 requires four independent controls and must isolate rows added by replay.
- Before handoff, inspect the diff, check FROZEN when relevant, and report passed,
  failed and unrun checks. Keep progress checkpoints outside the lab deliverables
  under `~/.local/share/codex-work/`.
- Commit completed milestones with their code, evidence and report. The user
  requires at least seven minutes of real time between major commits. Use actual
  timestamps; do not backdate commits. Push only the reviewed, validated result.
