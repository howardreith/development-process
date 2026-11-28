<!-- agent-review:v1 enrollment=devproc-claude-machine-portability-20261127213301-ca87 key=r12-request part=1/1 sha256=fe1bb77765eda5a48625c1721fe19b050cb7b0fd726bac71a7a916722f681a34 -->
### Claude Opus — review request — round 12 — candidate `6b421955eb`

| Field | Value |
|---|---|
| Request ID | `devproc-claude-machine-portability-20261127213301-ca87-r12-30b621` |
| Checkpoint | `final` (final) |
| Candidate H | `6b421955eb649b9218c2c9c5ca89add225d59a7a` |
| Target B (`main`) | `a6aa2b1fcfa0f946d94183acca36b2b5ddd04c0b` |
| Merge base M | `a6aa2b1fcfa0f946d94183acca36b2b5ddd04c0b` |
| Mission | `machine-portability-mission` sha256 `6b125c2849` |
| Workflow | `6d613defe7` |
| Owner guidance | none |
| Owner amendments | none |
| Developer observed | foreground session `1dcb56b6-fd50-4acf-87a3-fc9c09cdd6b4`: models ['claude-opus-5-5'], effort ['high'], permission modes ['auto'] (CLI-recorded transcript; the headless permission profile does not apply to a foreground session) |
| Reviewer requested | Codex `gpt-6.2-astra`, effort `max`, read-only sandbox |
| Round budget | 12 of 12 |

**Scope:** The complete mission as written.

**Exit conditions:**
- Every requirement of the mission is implemented, with evidence appropriate to each claim; no requirement is weakened or silently dropped.
- Validation follows the repository's own instructions; commands, results and limits are reported honestly.
- Deviations, limitations and deferred optional items are stated explicitly, separate from required work.

**Developer summary:**

Round-11 corrections (commit 6b42195 on top of 1a519af), limited to the shared executable matcher and its fixtures.

- has_executable_suffix compares the end of the name, case-insensitively, with each complete executable extension (the fixed .com/.exe/.bat/.cmd and every PATHEXT entry), so a compound entry such as .TOOL.BIN is recognised in a configured filename. The predicate is shared by with_pathext (fully qualified paths and anchored relative paths, at pinning and launch) and find_on_path (bare names), so codex.tool.bin is exact in both.
- is_native_program: on Windows a file whose first bytes are the PE 'MZ' header (elsewhere an executable file). match_executable records the existing-file fallback (a Windows stem without a recognised extension whose matcher result is the stem itself) as selected only for a native program; an extensionless text launcher at the stem leaves the stem unselected, so a wrapper installed later is found by PATHEXT completion at launch. Files found through PATHEXT, exact names with an executable extension, and renamed native files such as codex.bin stay selected as verified in round 10.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| python C:/Dev/agent-review/agent_review.py verify --enrollment devproc-claude-machine-portability-20261127213301-ca87 --gate unit | yes | pass | 1242 s | Full behavior suite on the clean pushed candidate 6b42195, native Windows CPython 3.15.2: Ran 368 tests, OK (skipped=1), worktree unchanged. Model and GitHub boundaries simulated; Codex, Claude and gh command boundaries are labeled shims (the selection cases also run a renamed System32 where.exe). |
| python -m unittest test_agent_review.MachinePortabilityTests test_agent_review.GeneralRepositoryTests | no | pass | 58 s | Focused run before the gate on native Windows CPython 3.15.2: Ran 45 tests, OK. |

**Evidence references:**
- agent_review/agent_review.py: has_executable_suffix, is_native_program, match_executable
- agent_review/test_agent_review.py: MachinePortabilityTests.test_a_text_launcher_at_enrollment_leaves_the_stem_open, MachinePortabilityTests.test_a_compound_pathext_filename_is_exact

**Prior findings to assess:** `R11-F1`, `R11-F2`

_Posted by the agent-review controller through the owner's GitHub account on behalf of the Claude Opus developer. Automated request; not a human review._
