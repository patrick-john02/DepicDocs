# Releasing DepicDocs

1. Pick the merge commit whose `pyproject.toml` version matches the intended tag. Update your local `main` and confirm that the commit is in its history, `uv.lock` agrees with the version, and all required CI checks passed on that exact commit. Between releases, keep `main` at the next development version and leave the pending changes under `[Unreleased]`.
2. Check the version that is merged on GitHub. Reading the local `pyproject.toml` is not enough, because it can contain uncommitted changes:

   ```sh
   git fetch origin
   git show origin/main:pyproject.toml
   ```

   If the version does not match the intended tag, stop: the release pull request is not merged yet. Otherwise, create an annotated tag on the verified merge commit. For the historical dev2 hotfix, the intended commit is `aaa3a40`:

   ```sh
   git tag -a v0.2.0.dev2 aaa3a40 -m "DepicDocs 0.2.0.dev2"
   git push origin refs/tags/v0.2.0.dev2
   ```

3. Wait for the release guard on guarded releases. If the tag was pushed before main's CI completed, rerun the guard after CI passes. The guard will not run for `v0.2.0.dev2`: commit `aaa3a40` predates the workflow, and GitHub loads tag-push workflows from the tagged commit. `v0.2.0.dev3` is the first guarded release once the workflow is merged.
4. Install from the published tag in an isolated environment and check the installed version and both hotfix behaviors. This is required for dev2 and useful for every release. Update the tag and expected version together for later releases:

   ```sh
   uv run --isolated --no-project --with "depicdocs @ git+https://github.com/patrick-john02/DepicDocs.git@v0.2.0.dev2" python -c "from importlib.metadata import version; from depicdocs import DepicPipeline, parse_html_table; assert version('depicdocs') == '0.2.0.dev2'; doc = 'Intro line\x0cpage two text\n\n| A | B |\n|---|---|\n| 1 | 2 |\n\nAfter.'; text = '\n'.join(c.content for c in DepicPipeline().process(doc)); assert all(fragment in text for fragment in ('page two text', 'A: 1 | B: 2', 'After.')); table = parse_html_table('<table><tr><th>A</th></tr><tr><td>Line<br>Two</td></tr></table>'); assert table is not None and table.rows == [['Line Two']]; print('version, C16 and C17 verified')"
   ```

5. Publish the GitHub release. Mark development versions as pre-releases, then update consuming apps and verify their resolved commit and installed version.

Tags are never moved or deleted. Mistakes are superseded by a new version. The historical `v0.2.0.dev1` tag points to `5caaf02`, installs `0.2.0.dev0`, and predates the C16 and C17 fixes. The `v0.2.0.dev4` and `v0.2.0.dev5` tags point to `25591f9`, install `0.2.0.dev3`, and are replaced by `v0.2.0.dev6`.

Keep the `v*` tag ruleset active with updates and deletions restricted. Once the `ci-ok` job is visible on GitHub, make it the sole required status check on `main` and keep the pull request requirement in place.
