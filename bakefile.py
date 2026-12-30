# /// script
# requires-python = ">=3.14"
# dependencies = [
#     "bakefile[lib]>=0.0.160",
# ]
#
# # Debug with local bakefile in editable mode
# # [tool.uv.sources]
# # bakefile = { path = "../bakefile", editable = true }
# ///

import json
import os
import socket
import subprocess
import time
from pathlib import Path
from urllib.request import urlopen

from bake import Step, Steps, command, console
from bakelib import (
    BaseEnv,
    BaseFactory,
    BaseVersionedDeployableSpace,
    CiStep,
    EnvBakebook,
    LocalMarkdownTrackerFactory,
    PreCommitSpace,
    RenovateSpace,
    RootDeployEventsSpace,
    RustSpace,
    SecurityGitHubActionsSpace,
    TestStep,
    TestSteps,
    TokenPermission,
    UnitDeployEventsSpace,
    ZervFlowFactory,
    ZervFlowGitHubSettingsSpace,
    get_bakebook,
)
from bakelib.managed_content import ManagedFile
from bakelib.spaces.github_actions import (
    ZERV_CHECK_DEPLOY_ENV_LABELS,
    ZERV_CHECK_DEPLOY_LABEL,
    ZERV_FLOW,
    ZervFlowJob,
    ZervFlowJobs,
)

CI_MINIMAL_GATE = """\
name: ci-minimal-gate
runs-on: ubuntu-26.04
timeout-minutes: 30
permissions:
    pull-requests: read # read the ci-minimal label of the pull request
outputs:
    minimal: ${{ steps.check.outputs.minimal }}
steps:
    - name: check-ci-minimal-label
      id: check
      env:
          GH_TOKEN: ${{ github.token }}
          GH_REPO: ${{ github.repository }}
          PR_NUMBER: ${{ github.event.pull_request.number }}
      shell: bash
      run: |
          labels=""
          if [ -n "$PR_NUMBER" ]; then
              labels=$(gh pr view "$PR_NUMBER" --json labels -q '.labels[].name')
          fi
          if grep -qx 'ci-minimal' <<< "$labels"; then
              echo "minimal=true" >> "$GITHUB_OUTPUT"
          else
              echo "minimal=false" >> "$GITHUB_OUTPUT"
          fi
"""

# the ci-minimal label is read at job time, so a run started before it was added still sees it
CI_MINIMAL_CONDITION = """\
needs: ci-minimal-gate
if: ${{ needs.ci-minimal-gate.outputs.minimal != 'true' }}
"""

CI_STEPS = {
    # bakelib's rust lint runs cargo +nightly fmt and clippy
    "install-nightly-toolchain": CiStep(
        hook="after_install",
        workflows=frozenset({"lint"}),
        text="""\
- name: install-nightly-toolchain
  run: rustup toolchain install nightly --profile minimal --component rustfmt --component clippy
""",
    ),
    # https://github.com/rust-lang/rustup/issues/3104
    "verify-rust-toolchain": CiStep(
        hook="after_install",
        workflows=frozenset({"test"}),
        text="""\
- name: verify-rust-toolchain
  run: |
      if ! cargo --version &>/dev/null; then
        TOOLCHAIN=$(rustup show active-toolchain | head -1 | cut -d' ' -f1)
        rustup toolchain uninstall "$TOOLCHAIN" || true
        rustup toolchain install "$TOOLCHAIN" --no-self-update
      fi
      cargo --version
""",
    ),
    "upload-coverage-reports-to-codecov": CiStep(
        hook="after_test",
        workflows=frozenset({"test"}),
        permissions={
            "id-token": TokenPermission("write", "upload coverage to Codecov by OIDC")
        },
        text="""\
- name: upload-coverage-reports-to-codecov
  if: ${{ runner.os == 'Linux' }}
  uses: codecov/codecov-action@84b928902c8a96b3233d9019a0c1384c2a593d32 # v7.2.0
  with:
      fail_ci_if_error: true
      use_oidc: true
      verbose: true
""",
    ),
    "sonarqube-scan": CiStep(
        hook="after_test",
        workflows=frozenset({"test"}),
        permissions={
            "id-token": TokenPermission("write", "SonarQube Cloud secretless analysis")
        },
        text="""\
- name: sonarqube-auth
  id: sonarqube-auth
  if: ${{ runner.os == 'Linux' }}
  uses: SonarSource/sonarqube-auth-action@b372e2c2930aadfcc4f4399446da1e12772709ad # v1.2.0

- name: sonarqube-scan
  if: ${{ runner.os == 'Linux' }}
  uses: SonarSource/sonarqube-scan-action@df8fcbf68e4d0aa897a60b23717c13dec6bfe079 # v9.0.0
  with:
      args: >-
          -Dsonar.organization=${{ steps.sonarqube-auth.outputs.organization }}
          -Dsonar.projectKey=${{ steps.sonarqube-auth.outputs.project-key }}
""",
    ),
}


# "default" is deploy-no-env's target; d, n and p are deploy-all-env's, picked by the ENV variable
DEPLOY_ENVS = ("default", "d", "n", "p")


class DeployEnv(BaseEnv):
    ENV_PRIORITY_ORDER = DEPLOY_ENVS


ISSUE_TRACKER_INTRO = """\
# Issue tracker: agent-home

New specs and tickets go in agent-home, the maintainer's private repo, at `memory/2-mid/01-action-support/repos/example-zerv-flow/<job>/`. Read that repo's `docs/agents/issue-tracker.md` before writing one, and follow it instead of the conventions below.

`.tracker/` holds only debriefs, retro state and watches. A debrief for a spec in agent-home is named as for a task with no spec folder.

A contributor needs no ticket.
"""  # noqa: E501


class MyBakebook(
    RootDeployEventsSpace,
    UnitDeployEventsSpace,
    BaseVersionedDeployableSpace,
    ZervFlowFactory,
    ZervFlowGitHubSettingsSpace,
    SecurityGitHubActionsSpace,
    RenovateSpace,
    RustSpace,
    PreCommitSpace,
    LocalMarkdownTrackerFactory,
    BaseFactory,
    EnvBakebook[DeployEnv],
):
    bake_manage_content = True
    zerv_flow = ZERV_FLOW
    env: DeployEnv = DeployEnv("default")

    def _get_zerv_flow_jobs(self) -> ZervFlowJobs:
        jobs = super()._get_zerv_flow_jobs()
        checks = jobs.ci.checks
        for name in ("test", "lint"):
            job = checks.jobs[checks.index(name)]
            checks.jobs[checks.index(name)] = ZervFlowJob(
                name, CI_MINIMAL_CONDITION + job.text
            )
        checks.jobs.insert(0, ZervFlowJob("ci-minimal-gate", CI_MINIMAL_GATE))
        jobs.ci.deploy_with_env.jobs.append(ZERV_CHECK_DEPLOY_ENV_LABELS)
        jobs.ci.deploy_without_env.jobs.append(ZERV_CHECK_DEPLOY_LABEL)
        jobs.cd.deploy_with_env.shown = True
        jobs.cd.deploy_without_env.shown = True
        return jobs

    def _get_ci_steps(self) -> dict[str, CiStep]:
        return {**super()._get_ci_steps(), **CI_STEPS}

    def _get_managed_files(self) -> dict[str, ManagedFile]:
        files = super()._get_managed_files()
        # It would copy fnox.local.toml, a secret store, into every new worktree
        files[".worktreeinclude"] = files[".worktreeinclude"].detach()
        return files

    def _get_issue_tracker_intro(self) -> str:
        return ISSUE_TRACKER_INTRO

    def _get_agents_skills(self) -> dict[str, str]:
        line = (
            "- **Issue tracker**: new specs and tickets go in agent-home, "
            "the maintainer's private repo. "
            "Read `docs/agents/issue-tracker.md` before reading or writing a spec or ticket."
        )
        return {**super()._get_agents_skills(), "issue-tracker": line}

    def _get_contributing_tickets(self) -> str | None:
        return (
            "A contribution needs no ticket. The maintainer's specs and tickets are in a private "
            "repo. "
            "Read `docs/agents/issue-tracker.md` before reading or writing one."
        )

    def _get_action_pin_sources(self) -> list[Path]:
        return [*super()._get_action_pin_sources(), Path("bakefile.py")]

    def _get_production_envs(self) -> set[str]:
        return {*super()._get_production_envs(), "p"}

    # the demo deploys nothing: deploy prints, and the check runs the app on this machine;
    # highlight=False, or rich colours 0.1.25 as the number 0.1 and the number 25
    def _get_deploy_steps(
        self, *, version: str | None = None, **options: object
    ) -> Steps[Step]:
        steps = super()._get_deploy_steps(version=version, **options)
        return steps.add(
            {
                "dummy-deploy": Step(
                    lambda: console.echo(
                        f"Deploying {version} to env {self.env}", highlight=False
                    ),
                    help="Print the env and version a real deploy would ship",
                )
            }
        )

    def _get_check_deploy_steps(self, version: str, **options: object) -> Steps[Step]:
        steps = super()._get_check_deploy_steps(version, **options)
        return steps.add(
            {
                "dummy-health-check": Step(
                    lambda: self._health_check(version),
                    help="Start the app as this env and version, and check its /version",
                )
            }
        )

    def _health_check(self, version: str) -> None:
        expected = {"env": str(self.env), "version": version}
        self.ctx.run("cargo build --locked")
        if self.ctx.dry_run:
            return
        with socket.create_server(("127.0.0.1", 0)) as probe:
            port = probe.getsockname()[1]
        app = subprocess.Popen(
            ["cargo", "run", "--locked", "--quiet"],
            env={
                **os.environ,
                "HOST": "127.0.0.1",
                "PORT": str(port),
                "ENV": expected["env"],
                "VERSION": version,
            },
        )
        try:
            served = self._read_version(app, f"http://127.0.0.1:{port}/version")
        finally:
            app.terminate()
            app.wait()
        if served != expected:
            console.error(f"/version answered {served}, expected {expected}")
            raise SystemExit(1)
        console.echo(f"Env {self.env} serves {version}", highlight=False)

    def _read_version(self, app: subprocess.Popen[bytes], url: str) -> object:
        deadline = time.monotonic() + 30
        while app.poll() is None and time.monotonic() < deadline:
            try:
                with urlopen(url, timeout=1) as response:
                    return json.load(response)
            except OSError:
                time.sleep(0.2)
        console.error(f"The app stopped or did not answer {url} within 30 seconds")
        raise SystemExit(1)

    def _get_test_steps(self, **options: object) -> TestSteps:
        return (
            super()
            ._get_test_steps(**options)
            .add(
                {
                    "cargo-tarpaulin": TestStep(
                        self._cargo_tarpaulin, at="test", fold=False
                    )
                }
            )
        )

    def _cargo_tarpaulin(self) -> None:
        self.ctx.run(
            "cargo tarpaulin --out Xml --out Html --out Lcov "
            "--output-dir coverage --exclude-files 'src/main.rs' "
            "-- --quiet",
            env={"RUST_LOG": "cargo_tarpaulin=off"},
        )

    @command()
    def run(self) -> None:
        self.ctx.run("cargo run")

    @command()
    def open_coverage(self):
        self.ctx.run("open coverage/tarpaulin-report.html")


bakebook = get_bakebook([MyBakebook(env=DeployEnv(env)) for env in DEPLOY_ENVS])
