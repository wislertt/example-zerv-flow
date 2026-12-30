<!-- managed by bakefile; run `bake mc view <path>` to see what you may edit -->

# AGENTS.md

example-zerv-flow is a working example of zerv-flow: pull request labels borrow a deploy environment, and a lock per environment makes contention fail. Its deploys ship nothing: `bake deploy` prints what it would ship and records a deploy event, and `bake check-deploy` runs the small Rust app on the same machine.

## Commands

- Quick automated checks (before you commit): `bake lint`.
- Automated checks (before you open a pull request): `bake test`. Leave `bake lint --all-tiers` to the pull request's CI. Run it locally only to reproduce a CI failure or when CI does not run it.
- Read `CONTRIBUTING.md` before running any other command.

## Read before

- Read `CODING_STANDARDS.md` before writing code or reviewing a diff.
- Read `docs/agents/steering.md` before editing a Steering file.
- Read "How it works" and "Deployment Assumptions for This Repo" in `README.md` before changing a deploy label, an environment, a lock or a version format.
- Read `.claude/skills/zerv-e2e/SKILL.md` before testing a zerv change through this repo's workflows.

## Rules

- Change a managed workflow through `bakefile.py` or the file's editable blocks, then run `bake mc sync`.
- Add every label and ruleset the repo keeps to `.github/settings.yml`: the Settings app deletes from GitHub the ones that file leaves out.

## Agent skills

- **Issue tracker**: new specs and tickets go in agent-home, the maintainer's private repo. Read `docs/agents/issue-tracker.md` before reading or writing a spec or ticket.
- **Triage labels**: canonical names, unchanged. Read `docs/agents/triage-labels.md` before labelling a ticket.
- **Domain docs**: multi-context. Read `docs/agents/domain.md` before naming a new class, command, option or step, or exploring code.
- **Debrief**: every session that changes the repo writes one before it reports its work done, unless it has no fact to report. Read `docs/agents/debrief.md` before writing it.
- **Retro**: read "Running a retro" in `docs/agents/steering.md` before acting on "run retro", and follow it. When the `retro` skill is installed, first open its skill file and do its step 1 (load `writing-for-agents`). "Running a retro" replaces its steps 2 to 4. Without the skill, follow "Running a retro" alone.
