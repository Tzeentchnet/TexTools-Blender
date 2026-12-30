# Distribution

This document describes how to build, test, and publish TexTools as a Blender extension zip. GitHub runs the tests and prepares each release, and you only have to [publish it](#publish-a-release).

TexTools is packaged from the repository root, which contains the extension manifest, `blender_manifest.toml`, and the registration entry point, `__init__.py`. Do not zip a folder by hand. Blender's build command validates the manifest and leaves out the files that don't belong in the package.

The commands below are for PowerShell and run from the repository root. They expect `blender` on `PATH`. If it isn't, call the installed executable instead:

```powershell
& "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --version
```

## Prepare A Release

1. Update `version` in `blender_manifest.toml`.
2. Confirm that `blender_version_min` is correct, and that the README and the manual mention the same version.
3. Keep the extension ID `textools`, unless you want a separate extension.
4. Confirm that everything under `assets/` is needed and may be distributed.
5. If operators or panels changed, update `docs/manual.md` and its images in `docs/ui/`. The [screenshot scripts](screenshots/README.md) make the images.
6. Complete the section of the version in [CHANGELOG.md](../CHANGELOG.md), and replace "not released yet" with the date, such as 2026-12-31. List what users will notice, and leave out internal changes. Let the links lead to the manual of the new tag, so that they still work after later changes.

## Run The Tests

```powershell
blender --background --factory-startup --python tests/run.py
```

The command exits with an error if any test fails. Add module names after `--` to run only some of them, for example `-- test_bake test_color`.

Run the tests on every supported Blender version.

GitHub does this for each push and pull request, and shows the results under **Actions**. The workflow, [tests.yml](../.github/workflows/tests.yml), builds the zip, installs it, and tests the installed extension. The zip is at the bottom of the page of each run, inside `extension.zip`. If the supported versions change, update the list of versions there.

GitHub's computers have no graphics card. The workflow therefore sets the variable `TEXTOOLS_TEST_NO_GPU`, which skips the test that draws the cage in the 3D View. Run the tests on your own computer too before a release.

## Local Build

Use this to try a change on your own computer. GitHub builds the zip of a release.

1. Validate the manifest:

   ```powershell
   blender --command extension validate .
   ```

2. Create the output folder. Blender doesn't create it, and the build fails without it:

   ```powershell
   New-Item -ItemType Directory -Force dist
   ```

3. Build the zip:

   ```powershell
   blender --command extension build --source-dir . --output-dir dist
   ```

Blender names the file after the ID and the version in the manifest, `dist/textools-<version>.zip`. To choose the name yourself, replace `--output-dir dist` with `--output-filepath dist/<name>.zip`.

## Package Contents

The zip contains `blender_manifest.toml`, `__init__.py`, `preferences.py`, `properties.py`, `settings.py`, `operators/`, `ui/`, `utilities/`, `assets/`, `LICENSE.txt`, and `README.md`.

`paths_exclude_pattern` in `blender_manifest.toml` leaves out `docs/`, `tests/`, `dist/`, `__pycache__/`, backups of `.blend` files, and the hidden, zip, and Markdown files in the root, except for `README.md`. If you add a file or folder that users don't need, add it there too.

## Local Verification

Validate the zip, and then install it:

```powershell
blender --command extension validate dist/textools-<version>.zip
```

1. Open Blender 5 and go to **Edit > Preferences > Add-ons**. Remove any older TexTools installation.
2. Select **Get Extensions**, click the arrow in the top right corner, and choose **Install from Disk**.
3. Select the zip from `dist/`.
4. Open the UV Editor, press **N**, and confirm that the **TexTools** tab appears.
5. Try some UV, texture, Color ID, mesh, and bake tools.

The automated tests can also run against the installed extension instead of the repository:

```powershell
$env:TEXTOOLS_TEST_PACKAGE = "bl_ext.user_default.textools"
blender --background --python tests/run.py
Remove-Item Env:TEXTOOLS_TEST_PACKAGE
```

## Publish A Release

1. Commit the changes and push them.
2. Check the version, the date, and the links of the changelog. This shows the release notes, or what is wrong. It needs Python 3.11 or later:

   ```powershell
   python .github/release_notes.py v<version>
   ```

3. Create a tag that matches the version in the manifest, and push it:

   ```powershell
   git tag v<version>
   git push origin v<version>
   ```

4. Wait a few minutes for the [release workflow](../.github/workflows/release.yml). You can follow it under **Actions** on GitHub. It repeats the check of step 2, runs the tests on every supported Blender version, and creates a draft of the release with the tested zip and the notes. Nobody else can see the draft.
5. Open the draft under **Releases**. Read the notes, and [try the zip](#local-verification).
6. Click **Edit** and **Publish release**.

If the workflow stops with an error, nothing is published. Fix the problem, delete the tag, and start again with step 1:

```powershell
git tag -d v<version>
git push --delete origin v<version>
```

Do the same if you find a problem in the draft, and delete the draft too. Otherwise, the workflow stops because it already exists.

Once a release is published, leave its tag and its zip as they are. If something is wrong, fix the repository, raise the version, and make another release.

## Release Checklist

The release workflow checks the version, the changelog, the manifest, the zip, and the tests. Check the rest yourself:

- The README and the manual mention the correct Blender version.
- `CHANGELOG.md` has all the changes that users will notice.
- The operator reference in `docs/manual.md` matches the registered operators.
- The tests also pass on a computer with a graphics card.
- The zip of the draft installs in a clean Blender 5, and the panels appear.
