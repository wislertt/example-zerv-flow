<!-- managed by bakefile; run `bake mc view <path>` to see what you may edit -->

# Contributing

## Read first

- Read `CODING_STANDARDS.md` before writing code or reviewing a diff.
- Read `docs/agents/steering.md` before editing a Steering file or reviewing a diff to one.
- Read `docs/agents/pstack/comment-sicko.md` and `docs/agents/pstack/unslop.md` before reviewing a diff.
- Read `GLOSSARY-MAP.md` and the glossaries it lists before naming something new.
- Read `docs/adr/` before changing a decision already made.

## Setup and checks

- Install [mise](https://mise.jdx.dev/installing-mise.html), then the `bake` CLI: `mise trust` and `mise install` when the repo's mise config lists bakefile, else `mise use -g uv 'pipx:bakefile[extras=locked]'`. The alternative is `uv tool install "bakefile[locked]"`. [Set up a fresh clone](https://bakefile.wisl.dev/getting-started/installation#set-up-a-fresh-clone) has the details.
- Set up the repo: `bake setup-dev`, which needs only mise. `-s` also updates the machine's own packages (macOS only for now), and `-f` runs only the project steps, once the tools are installed.
- Quick automated checks (before you commit): `bake lint`.
- Automated checks (before you open a pull request): `bake test`. Leave `bake lint --all-tiers` to the pull request's CI. Run it locally only to reproduce a CI failure or when CI does not run it.
- Update tools and dependencies: `bake update`.
- Every other command: `bake --help`.

## Workflow

- Releases are cut from the `main` branch.
- CI runs these checks on a pull request: `ci-minimal-gate`, `test`, `lint`.
- CI gives each pull request a version with zerv.
- On a pull request from a fork, CI skips the generated jobs that deploy or write, such as `tag-pre-release`. A skipped job there is not a failure.
- A push to `main` runs CD: semantic-release cuts the next `vX.Y.Z` tag and a GitHub release when one is due.

## Tickets

A contribution needs no ticket. The maintainer's specs and tickets are in a private repo. Read `docs/agents/issue-tracker.md` before reading or writing one.

## More to read

- `README.md` explains the lease, the lock, the deploy labels and the version each branch gets.
- The `ci-minimal` label on a pull request skips its `test` and `lint` jobs, for a run that only tries the deploy flow.
- Commit titles follow [Conventional Commits](https://www.conventionalcommits.org/). Every type releases a patch, `feat` included: put `[MINOR]` or `[MAJOR]` in the title for a bigger release.
