# To Do

Proposed future work for TexTools. The sections run from most to least urgent, and so do the items in the first two. Nothing here is decided or scheduled.

The list comes from an audit of the add-on in December 2026 and from the open issues of the [upstream repository](https://github.com/franMarz/TexTools-Blender/issues). Numbers such as [#241](https://github.com/franMarz/TexTools-Blender/issues/241) link to its issues and pull requests.

## Before The Next Release

- [ ] **Test by hand what the automated tests can't.** This means baking on the GPU, selecting UVs with the mouse before using a tool, and dragging Cage Extrusion while Show Cage is on.
- [ ] **Decide where users report problems.** The website in the manifest leads to this repository, but issues are turned off here. The "GIT Code" button in the preferences still leads to the upstream repository, and the Donate button to the PayPal page that upstream has used since 2019. Once there is a place for reports, add its link to the manifest as `support`.

## Baking

- [ ] **Support all UDIM tiles in Curvature.** Only the first tile works now. Python can only read the pixels of the first tile, so the other ones need another way, such as a separate image for each tile.
- [ ] **Consider removing SSS Color.** It gives the same result as Base Color.
- [ ] **Keep UDIM images when Clear Image is off.** It only works with normal images now. Blender can bake into the existing tiles, but there is no way to copy a tiled image first, so a failed bake would damage it. Before Blender 5.2, the changes that aren't saved yet would also be lost. Pack Channels has the same limit.

## Interface And Documentation

- [ ] **Show the new texture size when Get Size runs from a shortcut.** The size changes, but the panel shows the old one until something else redraws it. The eyedropper button works. Auto Cage Extrusion had the same problem, so [its fix](operators/op_bake_cage_extrusion.py) should work here too.
- [ ] **Open the new manual from the help buttons.** The buttons in the panel headers still open the old help at renderhjs.net. The links are in [\_\_init\_\_.py](__init__.py).
- [ ] **Use the same name for a button and its tool.** For example, the Zero button is called "Select Degenerate" in search and in the operator panel, and Mirror is called "Symmetry". The [operator reference](docs/manual.md#operator-reference) lists both names.
- [ ] **Stay in Edit Mode after Convert > From.** Mesh Elements and Directions switch to Object Mode ([#241](https://github.com/franMarz/TexTools-Blender/issues/241)).
- [ ] **Finish or remove Split Bevel.** Its button only appears in Blender's debug mode, and it has no tests.
- [ ] **Improve Rectify on uneven islands.** Users report stretched results. One suggestion is to straighten a single face and let Blender's Follow Active Quads do the rest ([#251](https://github.com/franMarz/TexTools-Blender/issues/251)).
- [ ] **Regroup the UV Layout panel**, and add a Move mode to the align buttons ([#240](https://github.com/franMarz/TexTools-Blender/issues/240), [#242](https://github.com/franMarz/TexTools-Blender/issues/242)).
- [ ] **Mark seams in one click** from sharp edges, or around the selected faces ([#142](https://github.com/franMarz/TexTools-Blender/issues/142), [#143](https://github.com/franMarz/TexTools-Blender/issues/143)).

## Tests And Releases

- [ ] **Run the tests on GitHub** for each push, on every supported Blender version.
- [ ] **Build releases on GitHub.** The [distribution guide](docs/distribution.md#proposed-github-actions-workflow) has an outline, which still needs a step that installs Blender.
- [ ] **Add the missing tests.** Color ID import and export, and Split Bevel have none.
- [ ] **Keep a changelog**, so that users can see what changed in each version. For now, only the notes of the GitHub releases tell them.
- [ ] **Include the full text of the license.** [LICENSE.txt](LICENSE.txt) only has the notice of the GPL, which asks for a copy of the whole license along with the program.
- [ ] **Follow up on the pull requests upstream.** Four are open: [#298](https://github.com/franMarz/TexTools-Blender/pull/298) for black vertex colors, [#299](https://github.com/franMarz/TexTools-Blender/pull/299) for Checker Map, [#300](https://github.com/franMarz/TexTools-Blender/pull/300) for the Color ID buttons, and [#301](https://github.com/franMarz/TexTools-Blender/pull/301) for node groups that a bake changes.
- [ ] **Offer the other fixes to upstream.** The code here also solves [#254](https://github.com/franMarz/TexTools-Blender/issues/254), [#274](https://github.com/franMarz/TexTools-Blender/issues/274), [#288](https://github.com/franMarz/TexTools-Blender/issues/288), and [#289](https://github.com/franMarz/TexTools-Blender/issues/289). Others have opened pull requests for the first three ([#265](https://github.com/franMarz/TexTools-Blender/pull/265), [#275](https://github.com/franMarz/TexTools-Blender/pull/275), [#294](https://github.com/franMarz/TexTools-Blender/pull/294)). It also has what the baking requests [#185](https://github.com/franMarz/TexTools-Blender/issues/185), [#221](https://github.com/franMarz/TexTools-Blender/issues/221), [#238](https://github.com/franMarz/TexTools-Blender/issues/238), [#247](https://github.com/franMarz/TexTools-Blender/issues/247), and [#264](https://github.com/franMarz/TexTools-Blender/issues/264) ask for.
- [ ] **Publish on [extensions.blender.org](https://extensions.blender.org/)** ([#219](https://github.com/franMarz/TexTools-Blender/issues/219)). TexTools isn't there yet, and upstream has no extension manifest. Agree on this with upstream first, because only one of the projects can use the ID `textools` there.

## Code Cleanup

- [ ] **Remove the checks for old Blender versions.** 21 conditions test for versions before 5.0, which the manifest no longer allows. A few `hasattr` checks and the "Unlock Bevel Shader" section of the preferences are just as outdated.
- [ ] **Remove the unused files.** Nothing uses `compositing.blend`, or `ao_legacy.png`, `displacement.png`, and `smoothness.png` in `assets/resources/bake_modes`. They take up 0.6 MB.
- [ ] **Prepare for Blender 6.** The `use_nodes` property of materials is expected to be removed there. The add-on uses it in five places. All of them can go now, because the property has no effect in Blender 5.
- [ ] **Combine the material files.** `materials.blend`, `materials_2.80.blend`, and `materials_3.0.blend` are all in use, but their names refer to versions that no longer matter.
- [ ] **Split up [\_\_init\_\_.py](__init__.py).** Preferences, settings, panels, and menus share one file of 1,850 lines.
- [ ] **Remove the leftover debug output.** About 25 `print` calls write to the console, mostly in Split Bevel and Organize.
