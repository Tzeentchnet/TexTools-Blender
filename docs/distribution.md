# Distribution

This document describes how to build, test, and publish TexTools as a Blender extension zip. GitHub runs the tests, but releases are made by hand. An [outline for a release workflow](#proposed-release-workflow) is at the end.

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
6. Complete the section of the version in [CHANGELOG.md](../CHANGELOG.md), and replace "not released yet" with the date. List what users will notice, and leave out internal changes. Let the links lead to the manual of the new tag, so that they still work after later changes.

## Run The Tests

```powershell
blender --background --factory-startup --python tests/run.py
```

The command exits with an error if any test fails. Add module names after `--` to run only some of them, for example `-- test_bake test_color`.

Run the tests on every supported Blender version.

GitHub does this for each push and pull request, and shows the results under **Actions**. The workflow, [tests.yml](../.github/workflows/tests.yml), builds the zip, installs it, and tests the installed extension. If the supported versions change, update the list of versions there.

GitHub's computers have no graphics card. The workflow therefore sets the variable `TEXTOOLS_TEST_NO_GPU`, which skips the test that draws the cage in the 3D View. Run the tests on your own computer too before a release.

## Local Build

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

The zip contains `blender_manifest.toml`, `__init__.py`, `settings.py`, `operators/`, `utilities/`, `assets/`, `LICENSE.txt`, and `README.md`.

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

1. Commit the changes.
2. Create a tag that matches the version in the manifest, and push it:

   ```powershell
   git tag v<version>
   git push origin v<version>
   ```

3. On GitHub, create a release for the tag and attach `dist/textools-<version>.zip`. This is the file that users install with **Install from Disk**.
4. Copy the section of the version in `CHANGELOG.md` into the release notes, together with the list of links at its end. Add the steps to install the zip.

Do not edit the contents of the zip. If something is wrong, fix the repository, raise the version, and build again.

## Release Checklist

- The version in `blender_manifest.toml` is new and matches the tag.
- The README and the manual mention the correct Blender version.
- `CHANGELOG.md` has the changes and the date of the version, and its links lead to the new tag.
- The operator reference in `docs/manual.md` matches the registered operators.
- The tests pass on every supported Blender version.
- The manifest and the zip validate.
- The zip installs in a clean Blender 5, and the panels appear.

## Proposed Release Workflow

Pushing a tag doesn't build or publish anything yet. To automate the release, add a file such as `.github/workflows/release.yml` that runs the commands from this document. In the following outline, replace the step "Install Blender 5" with the ones that download and unpack Blender in [tests.yml](../.github/workflows/tests.yml).

```yaml
name: Build Extension Release

on:
  push:
    tags:
      - "v*"
  workflow_dispatch:

permissions:
  contents: write

jobs:
  build-release:
    runs-on: windows-latest

    steps:
      - name: Check out repository
        uses: actions/checkout@v4

      - name: Install Blender 5
        # Use the steps from tests.yml
        run: |
          echo "Install Blender 5 here"

      - name: Validate extension
        run: blender --command extension validate .

      - name: Build extension zip
        shell: pwsh
        run: |
          New-Item -ItemType Directory -Force dist
          blender --command extension build --source-dir . --output-dir dist

      - name: Find package
        id: package
        shell: pwsh
        run: |
          $zip = Get-ChildItem dist -Filter "*.zip" | Select-Object -First 1
          if (-not $zip) { throw "No extension zip was created." }
          "path=$($zip.FullName)" >> $env:GITHUB_OUTPUT
          "name=$($zip.Name)" >> $env:GITHUB_OUTPUT

      - name: Upload package artifact
        uses: actions/upload-artifact@v4
        with:
          name: ${{ steps.package.outputs.name }}
          path: ${{ steps.package.outputs.path }}

      - name: Publish GitHub Release
        uses: softprops/action-gh-release@v2
        with:
          files: ${{ steps.package.outputs.path }}
          generate_release_notes: true
```
