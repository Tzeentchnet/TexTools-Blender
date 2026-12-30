# Changelog

What is new, changed, and fixed for users in each version of TexTools. For version 1.6.3 and earlier, see the [release notes](https://github.com/Tzeentchnet/TexTools-Blender/releases).

## 1.7.0 (not released yet)

TexTools 1.7.0 can pack several maps into one image, bake to vertex colors, and show the cage of a bake in the 3D View. It also has new UV tools, and repairs several tools in Blender 5.0 and 5.1.

It needs Blender 5.0.1 or later, and is tested with 5.0, 5.1, 5.2, and 5.3.

### New In Baking

- **[Pack Channels][pack]:** Put several maps into the channels of one image with a single click, for example AO, Roughness, and Metallic. If you already have the separate maps, **Pack Baked Images** combines them without another bake.
- **[Vertex colors][colors]:** Every bake mode can also be stored in the mesh, as a color or as a mask in one channel. Choose **Active Color Attribute** below the Bake button.
- **[Show Cage][cage]:** See in the 3D View where the rays of the bake start and end, and which details they would miss.
- **[Auto][extrusion]:** The new button next to Cage Extrusion sets the smallest value with which nothing sticks out of the cage.
- **[Cage warnings][warnings]:** A message tells you if the cage is too small or too large, or if Ray Distance is too short.
- **[Cage][extrusion]:** Blender's own option is now in the Baking panel. Turn it on if detail is missing along the edges of a low poly with flat shading.
- **[Clear Image][keep]:** Turn it off to bake some objects again, or to add objects to an image, without losing the rest of it.
- **[Auto Save][save]:** Save the images each time a bake finishes. This is off by default.
- **[UDIM images][save]:** The save button now saves these too, with one file for each tile.
- **[Bake modes][modes]:** Clearcoat Tint is new, and so is Color Attribute, which bakes the vertex colors of a mesh.
- **[Plain roughness][preferences]:** An option in the preferences bakes Roughness and Glossiness without the influence of the coat.

### New UV Tools

- **[Mark Seams][seams]:** Mark seams around the selected faces with one click, or at the sharp edges if no faces are selected. The button is in the Mesh UV Tools panel and in the **UV** menu of the 3D View.
- **[Split Sharp Edges][split]:** Open a gap in the UVs at the selected sharp edges, as wide as the **Padding**. This avoids visible lines at these edges when you bake a normal map.
- **[Move 1 Tile][move]:** Move islands to the UV tile next to them, for example to get duplicates out of the way before a bake.

### Changed

- **Blender 5.0.0:** This version is no longer supported, because baking with cage objects doesn't work in it. Update to 5.0.1 or later.
- **Settings for baking:** TexTools now follows the **Clear Image** and **Target** options in Blender's render settings. It ignored them before. If a bake now goes to vertex colors, or keeps parts of the old image, and you don't want that, change these options in the Baking panel.
- **[Rectify][rectify] and [Edge Peel][peel]:** The grid now gets its size, proportions, and direction from all the selected faces, and not from a single one. This no longer stretches uneven islands, but the result can differ from the one in 1.6.3.
- **[UV Layout panel][layout]:** The tools are in six groups that you can close: Align, Arrange, Unwrap, Shape, Texel Density, and Select.
- **Names:** Straight is now **Straighten**, Zero is **Zero Area**, Bounds is **Outline**, and Organize is **Match Names**. Undo History shows the names of the buttons. Your shortcuts still work.
- **Match Names:** A message now tells you how many high-poly objects were matched, and names the others. Before, you could only see the number in Blender's console.
- **[Color ID][convert]:** **From > Mesh Elements** and **From > Directions** no longer leave Edit Mode, and they keep your selection.
- **Material ID:** If Color ID is in Vertex Colors mode, this bake mode now uses the colors that you assigned with it.
- **Help buttons:** They open the manual at the section about their panel, and not the old website.
- **Questions and problems:** These now have [a page on GitHub](https://github.com/Tzeentchnet/TexTools-Blender/issues). A button in the preferences opens it, and replaces the links to the old forum threads. The **Donate** button is gone too.
- **Scripts:** The operators keep their identifiers. Only `uv.op_debug` is gone, with the **DEBUG** button that appeared in Blender's debug mode. In `uv.textools_edge_split_bevel`, the option `radius` is now `padding`, in pixels. This is the tool behind Split Sharp Edges. It replaces Split Bevel, which also only appeared in that mode.

### Fixed

- **Saving as `.exr`:** Images with 8 bits became too dark. They now keep their values, and get the 32 bits that these files always have.
- **Images packed in the Blender file:** If such an image also had a file of its own, the old bake came back when you opened the Blender file again, even after you had saved the new one.
- **From > Mesh Elements:** Each hidden face counted as an element of its own, and the tool failed if the object had more colors than elements.
- **Size:** The eyedropper found the right size, but the panel kept showing the old one if you ran the tool from a shortcut.
- **Textures inside node groups:** The eyedropper of **Size** and the tools for the texel density can now find these. Before, they reported that there was no texture, or stopped with an error.
- **Color ID:** In Vertex Colors mode, assigning a color could activate an unrelated attribute of the mesh.

These problems only existed in Blender 5.0 and 5.1:

- **90° CCW and 90° CW:** They turned the islands in the opposite direction.
- **Fill:** With its option **Align**, it turned the islands by a wrong angle in 5.1, and failed in 5.0.
- **Edge Peel:** It failed in 5.0.
- **Baking again:** An image that was saved to a file kept its old size and background, whatever the new settings were.

[pack]: https://github.com/Tzeentchnet/TexTools-Blender/blob/v1.7.0/docs/manual.md#pack-several-maps-into-one-image
[colors]: https://github.com/Tzeentchnet/TexTools-Blender/blob/v1.7.0/docs/manual.md#bake-to-vertex-colors
[cage]: https://github.com/Tzeentchnet/TexTools-Blender/blob/v1.7.0/docs/manual.md#show-the-cage-in-the-3d-view
[extrusion]: https://github.com/Tzeentchnet/TexTools-Blender/blob/v1.7.0/docs/manual.md#set-the-cage-extrusion
[warnings]: https://github.com/Tzeentchnet/TexTools-Blender/blob/v1.7.0/docs/manual.md#fix-the-cage-warnings
[keep]: https://github.com/Tzeentchnet/TexTools-Blender/blob/v1.7.0/docs/manual.md#keep-part-of-an-image
[save]: https://github.com/Tzeentchnet/TexTools-Blender/blob/v1.7.0/docs/manual.md#save-the-images
[modes]: https://github.com/Tzeentchnet/TexTools-Blender/blob/v1.7.0/docs/manual.md#choose-a-bake-mode
[preferences]: https://github.com/Tzeentchnet/TexTools-Blender/blob/v1.7.0/docs/manual.md#preferences
[seams]: https://github.com/Tzeentchnet/TexTools-Blender/blob/v1.7.0/docs/manual.md#mark-seams-in-one-click
[split]: https://github.com/Tzeentchnet/TexTools-Blender/blob/v1.7.0/docs/manual.md#split-sharp-edges
[move]: https://github.com/Tzeentchnet/TexTools-Blender/blob/v1.7.0/docs/manual.md#move-islands-by-a-tile
[rectify]: https://github.com/Tzeentchnet/TexTools-Blender/blob/v1.7.0/docs/manual.md#straighten-a-grid
[peel]: https://github.com/Tzeentchnet/TexTools-Blender/blob/v1.7.0/docs/manual.md#unwrap-a-pipe-with-edge-peel
[layout]: https://github.com/Tzeentchnet/TexTools-Blender/blob/v1.7.0/docs/manual.md#uv-layout
[convert]: https://github.com/Tzeentchnet/TexTools-Blender/blob/v1.7.0/docs/manual.md#create-or-convert-colors
