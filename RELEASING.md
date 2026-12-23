# Releasing DepicDocs

1. Merge the release PR and update your local `main`. Wait for the push CI run on that commit to pass, including `ci-ok`.
2. Confirm that `pyproject.toml` and `uv.lock` record the intended version.
3. Create an annotated tag on the verified commit and push only that tag. For example:

   ```sh
   git tag -a v0.2.0.dev2 -m "DepicDocs 0.2.0.dev2"
   git push origin refs/tags/v0.2.0.dev2
   ```

4. Wait for the Release guard workflow to pass. If CI was still running when the tag was pushed, rerun the guard after CI succeeds. Enable GitHub Actions failure notifications if you want email alerts.
5. Publish the GitHub release. Mark development versions as pre-releases, then update consuming apps and verify their resolved commit and installed version.

Tags are never moved or deleted. Mistakes are superseded by a new version. The historical `v0.2.0.dev1` tag points to the M0 merge, installs `0.2.0.dev0`, and lacks the C16/C17 fixes. Use `v0.2.0.dev2` after its release guard passes.

Keep the `v*` tag ruleset active with updates and deletions restricted. Once the `ci-ok` job is visible on GitHub, make it the sole required status check on `main` and keep the pull request requirement in place.
