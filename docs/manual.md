# TexTools Manual

TexTools adds UV layout, texture baking, Color ID, and UV mesh tools to Blender's UV Editor. This manual shows how to use them step by step. Every tool is listed with its operator ID and source file in the [Operator Reference](#operator-reference) at the end.

The screenshots were taken in Blender 5.3 with the default theme.

- [Getting Started](#getting-started)
- [TexTools Panel](#textools-panel)
- [UV Layout](#uv-layout)
- [Baking](#baking)
- [Color ID](#color-id)
- [Mesh UV Tools](#mesh-uv-tools)
- [Preferences](#preferences)
- [Tools In Blender's Menus](#tools-in-blenders-menus)
- [Operator Reference](#operator-reference)

## Getting Started

### Install The Extension

You need Blender 5.0.1 or later and the TexTools zip file.

![The Get Extensions page of the Blender preferences with the drop-down menu open](ui/install.png)

1. Open **Edit > Preferences** and select **Get Extensions**.
2. Click the arrow in the top right corner.
3. Choose **Install from Disk** and select the zip file.

You can also drag the zip file into the Blender window. If you have an older TexTools add-on, remove it first in **Preferences > Add-ons**.

### Open The Panels

![The UV Editing workspace with the TexTools tab open](ui/overview.png)

1. Switch to the **UV Editing** workspace, or open a UV Editor in any other one.
2. Move the pointer over the UV Editor, press **N** to show its sidebar, and click the **TexTools** tab.
3. Click a panel header to open or close it: TexTools, UV Layout, Baking, Color ID, and Mesh UV Tools.
4. Check the **UV Sync Selection** button in the UV Editor header. Some tools only work while it is off.

### What Each Tool Needs

If a button is grayed out, one of these conditions is usually missing.

| Tools | Requirements |
| --- | --- |
| Most UV Layout tools | A mesh with UVs in Edit Mode, and a selection in the UV Editor |
| Rectify, Relax, Unwrap, Stitch | The same, with **UV Sync Selection off** |
| Align Edge | The same, with UV Sync Selection off and UV vertex or edge select mode |
| Straighten | The same, with UV Sync Selection off and UV **edge** select mode |
| Edge Peel | Mesh Edit Mode with **edge** select mode |
| Mark Seams | Mesh Edit Mode |
| Texel density Pick and Apply, Checker Map | A mesh with UVs, in Edit Mode or Object Mode |
| Baking | One or more selected mesh objects. The low-poly objects need UVs |
| Trim, Wrap | Object Mode, with the UV Mesh and at least one other mesh selected |

With UV Sync Selection off, the UV Editor only shows the faces that are selected in the 3D View. Press **A** in the 3D View if your UVs are missing.

After you click a button, its options appear in the operator panel in the bottom left corner of the editor. Press **F9** to show them next to the pointer.

## TexTools Panel

![The TexTools panel with numbered areas](ui/panel-textools.png)

| | Control | Use it to |
| --- | --- | --- |
| 1 | **Size** | Pick a square texture size. The eyedropper reads the size from the texture of the active object. |
| 2 | **X**, **Y** | Type a custom size. |
| 3 | **Padding**, **Resize** | Set the margin between islands, in pixels, and resize the UV area. |
| 4 | UV channel | Switch, add (**+**), remove (**−**), or reorder the UV channels of all the selected objects. |
| 5 | **Tiles** | Choose where the list of UDIM tiles comes from. |
| 6 | **Reload Textures** | Reload the image files from disk, and remove unused images and materials. |
| 7 | **Checker Map** | Show a test pattern on the selected objects. |

### Set The Texture Size

Do this first, because baking, sorting, packing margins, and texel density all use these values.

1. Choose a **Size**, or type **X** and **Y** for a texture that isn't square.
2. Set the **Padding**. Choosing a **Size** resets it to 2 pixels up to 256, and to 4 pixels for larger textures.

### Resize The UV Area

Use **Resize** when a texture gets bigger or smaller and the UVs have to stay on the same pixels.

![The Resize Area dialog](ui/resize.png)

1. Select the object and click **Resize**.
2. Set the new size.
3. Choose the corner that stays in place under **Direction**, and click **OK**.

### Check The UVs With A Checker Map

1. Select one or more objects and click **Checker Map**. The 3D View switches to Material Preview.
2. Click it again to go through the other patterns. After the last one, the original materials are shown again.
3. Change **Tiling** to repeat the pattern on the active object.
4. Click the trash button to remove the pattern. **Alt+click** removes it from all the objects in the file.

The pattern is a modifier, so your materials aren't changed.

### Work With UDIM Tiles

Assign a material with a tiled image to the object. The panel then lists its tiles, and the layout tools work inside the active one. Set **Tiles** to **Editor Image** to use the image of the UV Editor instead.

### Reload Textures

Click **Reload Textures** after you change image files in another program. It also deletes the images and materials that nothing uses.

Images with unsaved changes, such as new bakes, stay as they are. To go back to the file of such an image, show it in the UV Editor and choose **Image > Reload**.

## UV Layout

The tools are in six groups. Click the name of a group to close or open it. Blender saves this with the file.

![The UV Layout panel with its six groups](ui/panel-uv-layout.png)

| Group | Tools | Section |
| --- | --- | --- |
| **Align** | Align arrows | [Align islands or vertices](#align-islands-or-vertices) |
| | Align Edge, Align World | [Rotate islands to match](#rotate-islands-to-match-an-edge-or-the-world) |
| | 90° CCW, 90° CW, Mirror H, Mirror V | [Rotate and mirror](#rotate-and-mirror) |
| **Arrange** | Crop, Fill | [Crop and Fill](#crop-and-fill) |
| | Sort H, Sort V | [Sort islands](#sort-islands) |
| | Centralize, Randomize | [Centralize and Randomize](#centralize-and-randomize) |
| | Move 1 Tile | [Move islands by a tile](#move-islands-by-a-tile) |
| **Unwrap** | Unwrap, U, V | [Unwrap the selection](#unwrap-the-selection) |
| | Edge Peel | [Unwrap a pipe](#unwrap-a-pipe-with-edge-peel) |
| | Iron Faces | [Merge faces](#merge-faces-with-iron-faces) |
| **Shape** | Straighten, Rectify | [Straighten a grid](#straighten-a-grid) |
| | Relax | [Relax distorted UVs](#relax-distorted-uvs) |
| | Stitch | [Stitch islands](#stitch-islands) |
| | Split Sharp Edges | [Split sharp edges](#split-sharp-edges) |
| **Texel Density** | Pick, Apply | [Match the texel density](#match-the-texel-density) |
| **Select** | Similar, Overlap, Zero Area, Flipped, Outline | [Find islands](#find-islands) |

### Align Islands Or Vertices

The nine arrow buttons and the two centerline buttons (**—** and **|**) move the selection to a side, a corner, or the center. The UV select mode decides what moves:

- In **face** or **island** select mode, whole islands move and keep their shape.
- In **vertex** or **edge** select mode, each vertex moves by itself, which flattens the selection onto a line.

![Islands before and after aligning them to the bottom](ui/align.png)

The three icons next to the centerline buttons set the target. From left to right:

- **Selection**: the limits of the selection.
- **Canvas**: the borders of the 0-1 area or the active UDIM tile.
- **Cursor**: the 2D cursor.

### Rotate Islands To Match An Edge Or The World

**Align Edge** rotates an island so that one of its edges becomes horizontal or vertical.

1. Turn UV Sync Selection off and choose vertex or edge select mode in the UV Editor.
2. Select one edge of the island.
3. Click **Align Edge**.

![An island before and after Align Edge](ui/align-edge.png)

**Align World** rotates the selected islands so that they stand upright, the way the faces do in the 3D scene. This suits walls, floors, and planks. Its options let you choose the axis or process every face on its own.

![Three islands before and after Align World](ui/align-world.png)

### Rotate And Mirror

**90° CCW** and **90° CW** rotate the selection. **Mirror H** and **Mirror V** flip it.

### Crop And Fill

Select the UVs and click one of these buttons to fit them to the 0-1 area.

- **Crop** keeps the proportions.
- **Fill** stretches the selection over the whole area. Enable **Align** in its options to rotate the selection first for a tighter fit.

![The same islands before, after Crop, and after Fill](ui/crop-fill.png)

### Sort Islands

**Sort H** and **Sort V** rotate each island to its smallest bounds, order the islands by size, and place them in a row or a column. The space between them is the **Padding** of the TexTools panel.

![Loose islands before and after Sort H](ui/sort.png)

A long row can go past the border of the UV area. Use **Crop** to bring it back.

### Centralize And Randomize

**Centralize** moves islands that are far away back to the 0-1 area. It only moves them by whole tiles, so a repeating texture still looks the same.

**Randomize** gives each island a random position, rotation, or scale. Use it to hide the repetition when many planks, bricks, or tiles share a texture.

![Planks before and after Randomize, and the options of the tool](ui/randomize.png)

1. Select the islands and click **Randomize**.
2. Set the **Strength** for X and Y. In the example, only X is used, so that the planks slide along the wood grain.
3. Change the **Seed** for a different result.

**Per Face** treats every face as an island. **Within Image Bounds** centers each island in the UV area first and then moves it only as far as it fits, so the previous layout is lost.

### Move Islands By A Tile

The four arrows next to **Move 1 Tile** move the selection to the UV tile next to it. A repeating texture looks the same there.

This helps to bake a model whose parts share the same UVs. Select the islands, click **Overlap**, and move the duplicates out of the 0-1 area, so that only one island of each stack is baked. Move them back afterwards.

It is Blender's own tool, **UV > Move on Axis**. With the mouse over the UV Editor, the number pad keys 4, 6, 2, and 8 do the same. Hold **Shift** to move by one pixel, or **Ctrl** to move by one step of the grid.

### Unwrap The Selection

**Unwrap** unwraps only the selected UVs. The rest of the island stays where it is, so leave the UVs that you want to keep unselected. Pins on selected UVs are ignored. **U** and **V** move the UVs along that axis only.

### Unwrap A Pipe With Edge Peel

1. In the 3D View, choose edge select mode.
2. Select one edge that runs along the pipe. TexTools extends it to the whole loop and places the seam there.
3. Click **Edge Peel**.

![A pipe with one selected edge and its UVs after Edge Peel](ui/edge-peel.png)

No faces may be selected. To unwrap several pipes at once, select one edge on each of them.

### Merge Faces With Iron Faces

1. In the 3D View, select neighboring faces.
2. Click **Iron Faces**. The faces become a single island.

![The steps of a staircase as separate islands and as one island after Iron Faces](ui/iron-faces.png)

The new island is placed over the existing ones. Run **UV > Pack Islands** afterwards.

### Straighten A Grid

**Rectify** turns selected quads into a regular grid. It suits belts, roads, trims, and pipes.

1. Turn UV Sync Selection off.
2. Select the faces of the strip.
3. Click **Rectify**.

![A bent strip before and after Rectify](ui/rectify.png)

The grid keeps the size, proportions, and position that the strip has as a whole. It turns as little as possible to become straight. The distances between the lines follow the lengths of the edges in the mesh.

Only faces with four sides become part of the grid. If its lines don't run straight through the mesh, for example where three or five edges meet, some faces can get disconnected or overlap. Rectify starts at the active face, so another active face can give a better result there.

**Straighten** makes one chain of edges straight and lets the rest of the island follow.

1. Turn UV Sync Selection off and choose edge select mode in the UV Editor.
2. Select a chain of edges, for example a border.
3. Click **Straighten**.

![A wavy island before and after Straighten, with the selected border in orange](ui/straight.png)

### Relax Distorted UVs

**Relax** evens out distorted UVs without a new unwrap. Raise **Iterations** in its options, or click it again, for a stronger effect.

![A distorted island before and after Relax, with stretching shown in color](ui/relax.png)

The colors in the picture come from **Display Stretch** in the overlays of the UV Editor. Blue and purple mean little distortion.

### Stitch Islands

1. Turn UV Sync Selection off.
2. Select the border edges of the island that should stay in place.
3. Click **Stitch**. The island on the other side of these edges moves next to it.

The selected island keeps its shape, and the other one is adjusted where its border doesn't fit. If you select edges of several islands, the one with the lowest face number stays in place.

![Two islands before and after Stitch](ui/stitch.png)

### Split Sharp Edges

A baked normal map needs some space between the two sides of a sharp edge. Otherwise, their colors mix, and a line shows on the model. **Split Sharp Edges** opens a gap there and leaves the rest of the layout in place.

1. Set the **Padding** in the TexTools panel. This is the width of the gap in pixels.
2. In the UV Editor, select the edges, or simply all the UVs.
3. Click **Split Sharp Edges**.

![The four walls of a box as one island, and with a gap at each sharp edge](ui/split-sharp-edges.png)

Only edges that are marked as sharp count. To mark more, select them in the 3D View and choose **Edge > Mark Sharp**. Edges that are already apart in the UVs stay as they are.

The faces next to a gap get a little smaller. If they are too small for the whole gap, it gets narrower there and a message tells you. To have all the islands at the same scale instead, mark the edges as seams, unwrap, and pack the islands.

### Match The Texel Density

Texel density is the number of texture pixels per unit of length. Objects that stand next to each other look equally sharp when it is the same.

![A crate and a barrel with a checker map, before and after matching the density](ui/texel-density.png)

1. Click **Checker Map** in the TexTools panel to see the difference. Smaller squares mean more resolution.
2. Select the object with the right density.
3. In the list next to **Pick**, choose the texture size to calculate with:
   - **Image**: the first image texture in the materials of the object. The checker map doesn't count.
   - **TexTools Size**: the size in the TexTools panel.
   - A fixed size from 32 to 8192.
4. Click **Pick**. The value appears in the field above. You can also type one.
5. Select the other objects. Choose **Islands** to scale every island to the value, or **Combined** to scale all the UVs together and keep the proportions between islands.
6. Click **Apply**, and check that the islands don't overlap.

In Edit Mode, both buttons use the selected faces. In Object Mode, they use the whole objects.

### Find Islands

![What each selection tool selects in the same layout](ui/select-tools.png)

| Button | What it selects |
| --- | --- |
| **Similar** | The islands with the same topology as the selected one. Select a single island first. |
| **Overlap** | The islands that lie on top of others, except one of each stack, so you can move the duplicates away. An island that overlaps itself stays selected. Faces without any UV area can be included. |
| **Flipped** | The faces with mirrored UVs. |
| **Zero Area** | The faces without any UV area, which cause errors in bakes. |
| **Outline** | The outer edges of the selected islands. |

**Flipped** and **Zero Area** also count hidden faces. If a message reports some but you can't see them, unhide the mesh with **Alt+H**.

## Baking

TexTools bakes with Cycles. It creates the images, sets up the materials, and restores your scene when it finishes.

![The Baking panel with numbered areas](ui/panel-baking.png)

| | Control | Use it to |
| --- | --- | --- |
| 1 | **Bake** | Start. The number shows how many images you get. |
| 2 | **Image Textures**, **Pack Channels** | Choose between images and [vertex colors](#bake-to-vertex-colors), or [pack several maps](#pack-several-maps-into-one-image) into one image. |
| 3 | **AA**, **CS** | Set the anti-aliasing (2x or 4x renders larger and scales down) and the color space. |
| 4 | **Clear Image**, **Auto Save** | Start with an empty image or [keep a part of it](#keep-part-of-an-image), and [save the images](#save-the-images) after each bake. |
| 5 | **Preview Texture** | Show the image of the UV Editor on the selected low-poly objects. The trash button removes the preview. **Alt+click** removes it from all objects. |
| 6 | Baked images | Show an image in the UV Editor, save it, or delete it. After saving, the save button becomes a button that opens the file. |
| 7 | Bake mode | Click the picture to choose what to bake. The options of the mode appear below it. |
| 8 | **Cage**, **Cage Extrusion**, **Ray Distance**, **Show Cage** | Control how the high poly is projected, and [show it in the 3D View](#show-the-cage-in-the-3d-view). **Auto** sets the extrusion. These appear when a set has a low and a high poly. |
| 9 | **Lock** | Keep the current bake sets when you select something else. The buttons next to it select all the low-poly, high-poly, cage, or floater objects. |
| 10 | Bake sets | Show the detected sets and their objects. Click a name to select the set. |
| 11 | **Force** | Change how sets are formed. See [Bake several objects](#bake-several-objects). |
| 12 | **Match Names** | Rename high-poly objects to match the low-poly objects at the same place. |
| 13 | **Explode** | Move the sets apart. |

### Name The Objects

TexTools groups the selected objects into bake sets by name. `crate_low` and `crate_high` become the set `crate`. Separate the words with a space, `_`, `.`, or `-`. Capital letters don't matter.

| Role | Words | Purpose |
| --- | --- | --- |
| Low poly | `low`, `lowpoly`, `lowp`, `lp`, `lo` | Receives the texture. Objects without any of these words also count as low poly. |
| High poly | `high`, `highpoly`, `highp`, `hp`, `hi` | Provides the detail. |
| Cage | `cage` | Optional. A copy of the low poly that limits the projection. Each low-poly object of the set needs its own. |
| Floater | `float`, `floater` | Optional. Loose detail that hovers over the surface. |

When you select several objects, those with a Subdivision Surface or Bevel modifier count as high poly, whatever their name is. You can turn this off in the [preferences](#preferences).

### Bake A Normal Map

![The steps for a bake in the UV Editing workspace](ui/bake-setup.png)

Before you begin, place the high-poly and low-poly objects at the same spot, unwrap the low poly without overlaps, and set the texture **Size** and **Padding** in the TexTools panel.

1. Select all the low-poly and high-poly objects. The Baking panel lists the sets.
2. Click the picture and choose **Tangent Normal**.
3. Click **Auto** next to **Cage Extrusion**. It [sets the value](#set-the-cage-extrusion) for you.
4. Click **Bake**.

Each set gets an image named after the set and the mode, such as `crate_normal_tangent`. A new bake of the same set and mode replaces it, unless you [keep part of it](#keep-part-of-an-image).

![The baked normal map in the UV Editor and in the list of images](ui/bake-result.png)

### Set The Cage Extrusion

With a **Cage Extrusion** of 0, any detail that sticks out of the low poly is missed, and the edges break up. Raise the value until the bake is clean. If it is too high, the rays hit neighboring parts instead.

Click **Auto** next to the option to set it automatically. TexTools compares the high poly with the low poly, and picks the smallest value with which nothing sticks out of the cage. If you select several sets, they all get the value that the largest one needs. Click it again after you change the objects or the **Cage** option.

![The same bake with a cage extrusion of 0 and 0.03](ui/bake-cage.png)

**Ray Distance** limits how far the projection looks for the high poly. 0 means no limit.

**Cage** is Blender's own option, the same as in the render settings. Turn it on when detail is missing along the edges of a low poly with flat shading or sharp edges. Blender then makes a cage from the low poly, without gaps at the edges. It makes no difference if the whole low poly has smooth shading. The option is hidden when all the sets have their own cage objects.

Cage Extrusion has no effect on the sets with cage objects, because their rays start at the cage. On the other ones, it is multiplied by the scale of the low poly. Ray Distance isn't, and it starts at the cage and not at the low poly.

#### Show The Cage In The 3D View

![A crate with a cage that is too small, with one that fits, and with a ray distance that is too short for the panels](ui/bake-show-cage.png)

Turn on **Show Cage** to find the right values without baking. It shows the cage of the selected sets, and changes along with the options and the objects:

- **Blue** is the cage, where the rays start. The bake finds what is inside it. If a part of the high poly sticks out and has its normal color, the bake misses it. Raise **Cage Extrusion** until the blue surface covers that part.
- **Red** is where the rays end, so it only appears with a **Ray Distance**. The bake doesn't reach the parts of the high poly that look red. Raise **Ray Distance** until they are blue.

The low poly hides the parts of the high poly that are below its surface. To see them, turn on **Lock** in the Baking panel, and then hide the low poly in the 3D View, as in the last picture.

If you see gaps between the blue faces, the bake misses the detail along those edges. Turn on **Cage** to close them.

Nothing appears if the **Overlays** of the 3D View are turned off.

#### Fix The Cage Warnings

![The Baking panel with a warning below Cage Extrusion](ui/bake-cage-warning.png)

TexTools checks the cage before each bake, and adds any warnings to the message in the status bar. While **Show Cage** is on, they also appear in the Baking panel, shortly after each change. The bake isn't stopped, so you can ignore them if you like the result.

| Warning in the panel | What to do |
| --- | --- |
| "Too small for crate: 0.12" | Raise **Cage Extrusion** to this value or more, or click **Auto**. |
| "Too large for crate: 0.2" | Some rays start behind other parts of the low poly, and find those instead. Lower **Cage Extrusion** below this value. If other sets need more, bake this one separately. |
| "Turn on Cage for crate" | Some detail is in the gaps between the flat faces, or the rays of a narrow groove cross. The **Cage** option solves both. |
| "crate needs a cage object" | Some parts are so close to each other that every value is either too small or too large. Add a [cage object](#name-the-objects) to the set, or bake these parts as separate sets. |
| "crate sticks out of its cage" | Make the cage object larger at that place. |
| "Cage of crate is too large" | The cage object goes through other parts of the low poly. Make it smaller there. |
| "Too short for crate" | The rays end before they get to the low poly, because **Ray Distance** starts at the cage. Raise it. |

The check compares the objects as you see them in the 3D View. If a modifier has more detail in renders than in the 3D View, set both to the same level first. In high polys with more than 200,000 vertices, it only looks at some of them, so it can miss a detail that has just a few.

### Save The Images

Baked images only exist in memory until you save them.

1. Click the save button next to the image in the Baking panel.
2. Choose a folder and a name with the extension `.png`, `.tga`, `.jpg`, `.tif`, or `.exr`.

UDIM images get one file for each tile, such as `crate_base_color.1001.png`.

The next bakes keep using that file for the image, but they don't write to it. Save again with **Image > Save** in the UV Editor, or turn on **Auto Save** in the Baking panel to save the images each time a bake finishes:

- An image that already has a file is saved to that file.
- Any other image is saved to the folder below the option, as `.png`, or as `.exr` if it has 32 bits. Files with the same name are replaced.

The default folder is `textures`, next to the Blender file, so save the Blender file first. If an image can't be saved, a message appears in the status bar, and you still have the bake.

Files with the extension `.exr` always have 32 bits. When you save an 8-bit image as `.exr` with the save button, the image gets 32 bits too, and keeps them in the next bakes. Don't use **Image > Save As** in the UV Editor for this, because Blender makes 8-bit images darker in these files. If the image already has another file, the save button isn't there. Set **Image depth** to 32 Bit in the [preferences](#preferences) and bake again, and you get a new image to save.

### Keep Part Of An Image

A bake replaces the whole image. Turn off **Clear Image** in the Baking panel to change only the pixels of the objects that you bake, and their padding. It's the same option as in the render settings of Blender. Use it to repeat the bake of some objects, or to fill a shared image one object at a time:

1. Unwrap the objects so that they don't overlap in the UV area.
2. Set **Force** to **Single**, and turn on **Clear Image**.
3. Bake the first object, for example `crate`, in all the modes that you need.
4. Turn off **Clear Image**.
5. Select the next object and bake it in the same modes. It goes into the images of the crate, as long as the UV Editor shows one of them.

The panel shows the name of the image that is going to change. To start with new images, turn on **Clear Image**, or close the image in the UV Editor.

- To continue with an image from a file, open it in the UV Editor. Its name has to end in the [identifier of a bake mode](#bake-mode-identifiers), such as `crate_ao.png`, or in `packed`. TexTools never bakes into other images.
- Without **Force: Single**, each set keeps the previous pixels of its own image.
- The image keeps its size, depth, and color space, whatever the settings are.
- The padding can cover the pixels of a neighboring island. Leave more space between the islands, or lower the **Padding**.
- In Diffuse, the fully transparent parts of a material don't change the image. The same happens in Combined and Transmission if **Ignore Alpha** is turned off in the [preferences](#preferences).
- UDIM images can't be kept.

### Pack Several Maps Into One Image

![The Baking panel with a bake mode for each channel](ui/panel-pack-channels.png)

Game engines often read several masks from the channels of a single image. To make one:

1. Turn on **Pack Channels** in the Baking panel. Each set now gets one image for all the modes, such as `crate_packed`.
2. Click **All** in the row of channels, and choose a bake mode for each channel. The options of all these modes appear at the bottom of the panel.
3. Click **Bake**. TexTools bakes one mode after the other, and shows the image when all of them are ready.

The modes are stored in the scene, so the next time you only have to click **Bake**. These are common layouts, and the first one is the default:

| For | R | G | B | A |
| --- | --- | --- | --- | --- |
| Unreal Engine, Godot, glTF | AO | Roughness | Metallic | |
| Unity, HDRP mask map | Metallic | AO | Detail mask | Glossiness |
| Unity, URP metallic map | Metallic | | | Glossiness |

To store a mask together with a color, choose Base Color for **RGB** and the mask for **A**. A mode for **RGB** takes the place of the ones for **R**, **G**, and **B**.

To bake a single channel again, click its button in place of **All**, choose the bake mode in the picture, and click **Bake**. **R**, **G**, **B**, and **A** store the brightness of the result in that channel, and **RGB** stores the color. The other channels don't change.

- In a new image, the channels without a bake are black, and the alpha is white.
- **Clear Image** clears the whole image with **All**, and only the chosen channel with the other buttons. Turn it off to [keep the pixels of other objects](#keep-part-of-an-image).
- With **All** and **Clear Image**, the image gets the current size and depth. In any other case, it keeps the ones it has for the sake of the rest of its content.
- If one of the bakes fails, the image stays as it was.
- Masks are stored without any color space, so **CS** only appears for **RGB**. In the game engine, turn off sRGB for an image with masks in R, G, or B. If you open the file in Blender again, set its **Color Space** to **Non-Color** and its **Alpha** to **Channel Packed**.
- With a map in **A**, save the image as `.exr`, or as `.png` if it has 8 bits. TexTools doesn't save it in formats that would lose the alpha or change the colors.
- UDIM images can't be packed.

#### Pack Images That Are Already Baked

If the maps already have images of their own, from bakes without **Pack Channels**, you don't have to bake them again:

1. Turn on **Pack Channels**, and choose the mode of each channel as above.
2. Select the objects and click **Pack Baked Images**. It copies `crate_ao`, `crate_roughness`, and so on into `crate_packed`. The separate images don't change.

- If the button is gray, hold the mouse over it to see which images are missing.
- To use an image from a file, open it in the UV Editor. Its name has to be the one that TexTools would give it, such as `crate_ao.png`.
- The **Color Space** of each image counts, because the masks are converted to plain values. Blender opens 8 bit files as **sRGB**, so set it to **Non-Color** if the image was baked with **CS** on **Linear**.
- With **All** and **Clear Image**, the packed image gets the largest size and depth of the images, and smaller ones are scaled. In any other case, it keeps its own.
- With a single channel in place of **All**, only that channel is replaced, with the image of the current bake mode.

### Preview The Result

![The low-poly crate without a texture and with previews of three baked maps](ui/bake-preview.png)

1. Click an image in the list to show it in the UV Editor.
2. Hide the high poly and select the low-poly object.
3. Click **Preview Texture**. Your materials aren't changed.
4. Click the trash button when you are done.

### Choose A Bake Mode

![The menu with all the bake modes](ui/bake-modes.png)

Results of some modes on the same crate:

![Twelve bake modes on the UV layout of the crate](ui/bake-samples.png)

**Surface modes** use the shape of the high poly. If a set has no high poly, they use the low poly itself.

| Mode | Result | Options |
| --- | --- | --- |
| Tangent Normal | Normal map for game engines and most materials. Needs a high poly | |
| Object Normal | Normal map in object space | |
| Tangent Bevel, Object Bevel | Normal maps with rounded edges, also without a high poly | Bevel Samples, Radius |
| Curvature | Bright edges and dark grooves on gray. Needs a high poly, except for [vertex colors](#bake-to-vertex-colors) | Curvature |
| Bevel Mask | Mask of the edges | Bevel Samples, Radius |
| AO | Ambient occlusion | Samples |
| Thickness | How thin the object is at each point | Samples, Distance, Contrast, Only Local |
| Cavity | Edges and crevices | |
| Dust | Surfaces that face up, stronger on the edges | |
| Paint Base | Soft shading by height, direction, and edges, as a start for painting | |
| Position | Position inside the bounds of the object, as a color | |
| Wireframe | Edges of the mesh | Thickness |
| Element ID | One color for each loose part | |
| Material ID | One color for each material. If [Color ID](#color-id) is in **Vertex Colors** mode, the colors that you assigned with it | |
| Face Selection | Mask of the faces that are selected in the mesh | |
| UV | The UV coordinates as a color | |
| Color Attribute | The default color attribute of the mesh. That is the one with the active camera icon in **Object Data > Color Attributes** | |

**Material modes** store the value of a single input of the Principled BSDF, also inside node groups and mixed shaders: Base Color, Metallic, Specular, Specular Tint, Anisotropic, Anisotropic Rot, Sheen, Sheen Tint, Clearcoat, Clearcoat Rough, Clearcoat Tint, SSS Color (the same as Base Color), SSS Strength, Transm Rough (the plain Roughness input), Emission Power, and Alpha.

**Render modes** come straight from Cycles: Combined, Diffuse, Roughness, Glossiness, Emission, Transmission, Environment, and Shadow. They include the influence of other inputs. Combined has options for the lighting and the material contributions. Roughness and Glossiness, for example, also depend on the coat. To get the plain input, turn on **Ignore other channels when baking Roughness and Glossiness** in the [preferences](#preferences).

### Bake Several Objects

Select several sets and bake them together. Each one gets its own image. **Force** changes this:

- **Normal**: one image for each set.
- **Single**: all the sets share one image, named after the first set. Their UVs must not overlap. You can also [bake them one at a time](#keep-part-of-an-image).
- **Multi**: one image for each object, without pairing low and high poly.

If parts of different sets touch, they can leave shadows on each other in AO bakes. Select them and click **Explode** to move the sets apart. The movement is stored as an animation, so go back to frame 0 to see the objects in their original place.

![Two touching sets at frame 0 and apart at the last frame](ui/explode.png)

If the names don't match yet, select the objects and click **Match Names**. It compares positions and sizes, and renames each high-poly object to match its low poly. It only recognizes a high poly by a word such as `high` in its name, or by its modifiers. A message tells you how many it matched, and names the others. Only the matched objects stay selected.

### Bake UDIM Tiles

If a material of the set uses a tiled image, TexTools bakes the same tiles into a new tiled image. Curvature only supports the first tile.

### Bake To Vertex Colors

All the modes can also be stored in the mesh, for example to pack masks for a game engine:

1. Choose **Active Color Attribute** in the list below the Bake button. It's the same option as in the render settings of Blender.
2. Choose the channel. **RGB** stores the color. **R**, **G**, **B**, and **A** store its brightness in a single channel. The other channels don't change, so you can bake AO into **R**, Cavity into **G**, and so on.
3. Click **Bake**. The number on the button shows how many objects get colors. High-poly objects, cages, and floaters work the same as for images.

To bake several masks with one click, choose **All** in step 2, and then a bake mode for each channel. The channels without a mode don't change.

The bake goes into the active attribute of each low-poly object, whose name is shown in the panel. If there is none, TexTools creates one for the corners of the faces, called `Color`, with black in the other channels. You can undo the bake.

- There is one color for each vertex or corner, so the detail depends on the density of the mesh. Image options such as the size, padding, and anti-aliasing don't matter.
- For AO, raise **Samples** if neighboring vertices look uneven.
- Curvature compares each vertex with its neighbors, so it works best on dense and even meshes. It includes the shape of the low poly, and doesn't need a high poly. The **Curvature** option sets how strong it is.
- To see the colors, set **Color** to **Attribute** in the Viewport Shading options of the 3D View.
- In Blender 5.0, the low poly needs a UV map. Later versions don't need it.
- If masks look too bright after an FBX export, set **Vertex Colors** to **Linear** in the export options.

### Solve Bake Problems

| Problem | Solution |
| --- | --- |
| **Bake** is grayed out | Select a mesh object, and read the message below the button. |
| "Need high and low" | Select both objects, and check their names. |
| "Materials needed" or "BSDF nodes needed" | Give the object a material with a Principled BSDF. |
| "Color attributes needed" | Add a color attribute to the mesh, or choose another bake mode. |
| "Choose a mode for a channel" | All the channels are set to **None**. Choose at least one bake mode, or click another button than **All**. |
| A message that starts with a channel, such as "G: Materials needed" | The bake mode of that channel can't be baked. Solve the problem, or choose another mode for it. |
| "No UV map available" | Unwrap the low poly. |
| "UDIM Tiles can't be kept" | Turn on **Clear Image**. The bake then replaces the whole image. |
| "Not baked yet: ..." | **Pack Baked Images** needs the images in the message. Bake them, or open their files in the UV Editor. |
| "UDIM Tiles can't share an image" | Turn off **Pack Channels**. Each mode then gets its own image. |
| "... has a map in the alpha" | The image isn't saved, because that format would spoil it. Use the extension in the message. If the image already has another file, choose **Image > Save As** in the UV Editor. |
| The number of cage and low-poly objects doesn't match | Add the missing cage, or deselect the cages. |
| Details are missing or edges look broken | Raise **Cage Extrusion**. If only the edges are wrong, turn on **Cage**. **Show Cage** [shows what the bake misses](#show-the-cage-in-the-3d-view), and the [warnings](#fix-the-cage-warnings) tell you what to change. |
| Parts of other objects appear in the bake | Lower **Cage Extrusion**, set a **Ray Distance**, or use **Explode**. |
| The normal map looks inverted in another program | Change **Swizzle Coordinates** in the preferences. |
| "... has UDIM Tiles with 8 bits" | TexTools can't save this image as `.exr`. Save it as `.png`, or set **Image depth** to 32 Bit in the preferences and bake again. |
| Bands in smooth normal maps | Set **Image depth** to 32 Bit in the preferences, and save as `.exr`. |
| An object without a high poly gives a flat normal map or curvature | These modes need a high poly. Try the bevel modes. |

If this doesn't help, ask on the [issues page](https://github.com/Tzeentchnet/TexTools-Blender/issues).

## Color ID

Color IDs mark the parts of a model with flat colors, for example to use them as masks in a texturing program.

![The Color ID panel with numbered areas](ui/panel-color-id.png)

| | Control | Use it to |
| --- | --- | --- |
| 1 | **Mode** | Store the colors as **Materials** or as **Vertex Colors**. |
| 2 | Preset and count | Load a palette and set the number of colors. |
| 3 | **Clear**, **IO** | Remove the colors from the active object, or copy and paste a palette as text. |
| 4 | Swatches | Change a color. In Materials mode, objects that use it are updated. |
| 5 | Assign buttons | Give the color above to the selection. |
| 6 | Select buttons | Select the faces with that color. They appear when a single object is selected. |
| 7 | **Convert** | Create colors **From** the mesh, or turn them **To** another format. |

> [!WARNING]
> In Materials mode, each color uses the material slot with the same number and replaces the material in it. **Clear** removes all the material slots of the object, also those with your own materials. Work on a copy of the object if you want to keep its materials.

### Assign Colors

![Selecting the posts of a crate, assigning a color, and the finished crate](ui/color-id-assign.png)

1. Choose a preset, such as **5 Sunset**.
2. Enter Edit Mode and select some faces. Press **L** over a part to select it whole.
3. Click the assign button below a color.
4. Repeat with the other parts.

In Object Mode, the color goes to all the faces of the selected objects.

In Vertex Colors mode, **Threshold** sets how similar a face color has to be when you use a select button.

### Create Or Convert Colors

![Colors by element, colors by direction, and the texture atlas](ui/color-id-convert.png)

- **From > Mesh Elements** gives each loose part its own color.
- **From > Materials** gives each material slot its own color.
- **From > Directions** gives the same color to faces that point the same way. Choose 2, 3, 4, or 6 directions in its options.
- **To > Texture Atlas** creates a small image with the palette, moves the UVs of each face to its color, and leaves one material. This replaces the UVs of the active channel.
- **To > Vertex Colors** stores the colors in the mesh.

To get an ID map for your own UVs, bake the **Material ID** or **Element ID** mode instead.

## Mesh UV Tools

![The Mesh UV Tools panel with numbered areas](ui/panel-mesh-uv-tools.png)

| | Control | Use it to |
| --- | --- | --- |
| 1 | **Create UV Mesh** | Create a flat copy of the active object that has the shape of its UVs. |
| 2 | **Trim**, **Collapse Trim** | Cut other meshes to the outline of the UV Mesh, and apply the cut. |
| 3 | **Wrap** button | Attach other meshes to the UV Mesh. |
| 4 | **Wrap** slider | Change between the flat shape (1) and the shape of the model (0). |
| 5 | **Create Pattern** | Create a repeating mesh of hexagons, triangles, diamonds, rectangles, stripes, or bricks. |
| 6 | **Mark Seams** | Mark seams around the selected faces, or at the sharp edges. |
| 7 | **Smooth by UV Islands** | Set sharp edges at the borders of the UV islands. |

### Wrap A Pattern Around A Model

![Six steps from a vase to a vase covered with hexagons](ui/mesh-uv-tools.png)

1. Unwrap the model. In the example, the vase is a single rectangular island.
2. In Object Mode, select the model and click **Create UV Mesh**.
3. Click **Create Pattern**, choose a shape and a size, and place the pattern over the UV Mesh. The new pattern is flat. In the example, the hexagons got their relief with **Inset Faces** in Edit Mode. Any other mesh works too, as long as it lies close to the UV Mesh.
4. Select the pattern and the UV Mesh, and click **Trim**. The UV Mesh hides the result, so hide it to look at the cut. Click **Collapse Trim** to apply it, together with all the other modifiers of the pattern.
5. Select the pattern and the UV Mesh, and click **Wrap**. The pattern moves onto the model.
6. Drag the **Wrap** slider to change between the flat and the wrapped shape. It has to be at 1 before you can use the **Wrap** button again.

If you only want to use some of the UVs, enter Edit Mode, select them in the UV Editor, and click **Create UV Mesh**.

### Mark Seams In One Click

Seams tell Blender where to cut the model when it unwraps it. **Mark Seams** needs Edit Mode, and what it does depends on your selection:

- **Some faces selected:** it marks seams around them.
- **Nothing or everything selected:** it marks seams at the sharp edges. If no edges are marked as sharp, it uses the edges where the faces meet at an angle of 30° or more.

![A crate with some faces selected, with seams around them, and with seams at all the sharp edges](ui/mark-seams.png)

If you only select some edges or a whole part of the model, it looks for sharp edges just there. The seams that you already have stay.

The options appear in the panel at the bottom left of the editor after you click:

| Option | Use it to |
| --- | --- |
| **Edges** | Choose the edges yourself: around the selected faces, marked as sharp, or by angle. |
| **Angle** | Set the smallest angle between two faces. |
| **Mark Sharp** | Mark the same edges as sharp too, which is a good match for normal maps. |

### Set Sharp Edges From The UVs

Normal maps look best when the sharp edges of the low poly match the borders of its UV islands. Do this before you bake.

1. Select the low-poly object.
2. Click **Smooth by UV Islands**.

![A barrel with smooth shading, its UV islands, and the sharp edges at their borders](ui/smooth-by-uv-islands.png)

Enable **Soften own border** in its options to keep the seams inside an island smooth, like the vertical seam of a cylinder.

If your model already has the right sharp edges, [split the UVs](#split-sharp-edges) at them instead.

## Preferences

Open **Edit > Preferences > Add-ons**, search for TexTools, and open its entry.

![The TexTools preferences](ui/preferences.png)

| Setting | What it does |
| --- | --- |
| Baking Device | Uses the device of the render settings (**Default**), or always the **CPU** or the **GPU**. |
| Swizzle Coordinates | Sets the green channel of normal maps: **Y+** for OpenGL (Blender, Unity) or **Y−** for DirectX (Unreal Engine). |
| Image depth | Creates 8-bit or 32-bit images. An image that is saved as `.exr` always has 32 bits. |
| Bake Color Space | Sets the color space that TexTools picks for each bake mode. **Standard** uses sRGB for everything except normal maps. **PBR typical** uses Linear for everything except color maps. The **ACES** options do the same with ACES names. |
| Bake background | Replaces the default background colors with your own. The color then also appears in the Baking panel as **BG**. |
| Detect Objects with Subdiv or Bevel Mods | Treats these objects as high poly when several objects are selected. |
| Ignore Alpha | Bakes other modes as if the material were opaque. |
| Ignore other channels when baking Transmission | Bakes the plain Transmission input. |
| Ignore other channels when baking Roughness and Glossiness | Bakes the plain Roughness input, without the influence of the coat. |
| Ignore Emission Strength | Bakes the emission color without its strength. |
| Bake Mode Panel Scale | Sets the size of the pictures in the bake mode menu. |
| Texel Density Unit Scale | Multiplies the texel density, for example to work in pixels per centimeter. |
| Apply gamma to ID Colors | Makes vertex colors look the same as the palette. |
| Show help buttons on panels | Shows the buttons in the panel headers that open this manual at the section about the panel. |

**Additional Links**, below the settings, has a button that opens the [issues page](https://github.com/Tzeentchnet/TexTools-Blender/issues). Ask your questions and report problems there.

## Tools In Blender's Menus

You can also reach many tools without the sidebar.

![The TexTools entries at the end of the UV menu](ui/menu-uv.png)

| Menu | Tools |
| --- | --- |
| UV Editor: **UV** | Resize, Rectify, Crop, Fill, Unwrap, Relax, Sort, Align, Align Edge, Align World, Centralize, Randomize |
| UV Editor: **Select** | Similar, Overlap, Zero Area, Flipped, Outline |
| UV Editor: **Image** | Reload Textures, Checker Map, Preview Texture, and their cleanup |
| 3D View, Edit Mode: **UV** | Mark Seams, Edge Peel, Iron Faces |
| 3D View, Object Mode: **Object** | Checker Map and its cleanup, Create UV Mesh, Smooth by UV Islands |
| 3D View, Object Mode: context menu | Create UV Mesh, Smooth by UV Islands |
| 3D View: **Add > Mesh** | Create Pattern |

To set a shortcut, right-click a button and choose **Assign Shortcut**.

## Operator Reference

This section lists the registered operators, for scripts, shortcuts, and developers. The name in italics is the full name of the operator, where it differs from the button. Blender shows it in the operator panel after you use it, and in **Edit > Undo History**. The lists after each table compare the tools with those built into Blender 5.

### UV Channel And Size Tools

| Button | Operator | Source | What it does |
| --- | --- | --- | --- |
| UV channel **+**<br>*Add UV Channel* | `uv.textools_uv_channel_add` | [op_uv_channel_add.py](../operators/op_uv_channel_add.py) | Adds a new UV channel to all selected mesh objects. |
| UV channel **−**<br>*Remove UV Channel* | `uv.textools_uv_channel_remove` | [op_uv_channel_remove.py](../operators/op_uv_channel_remove.py) | Removes the active UV channel from all selected mesh objects. |
| UV channel arrows<br>*Move UV Channel* | `uv.textools_uv_channel_swap` | [op_uv_channel_swap.py](../operators/op_uv_channel_swap.py) | Moves the active UV channel up or down for all selected mesh objects. The hidden `is_down` option selects the direction. |
| Size eyedropper<br>*Get Size* | `uv.textools_uv_size_get` | [op_uv_size_get.py](../operators/op_uv_size_get.py) | Reads the selected object's texture size into the TexTools size settings. |
| Resize<br>*Resize Area* | `uv.textools_uv_resize` | [op_uv_resize.py](../operators/op_uv_resize.py) | Resizes the UV work area and active UV editor image. Options include width, height, preset size dropdowns, and anchor direction (`TL`, `TR`, `BL`, `BR`). |

**Related Blender tools**

- Similar: Add, Remove, and Move UV Channel overlap with Blender's UV Maps controls in Object Data Properties; TexTools applies the action across selected mesh objects and syncs its channel setting.
- Similar: Size eyedropper and Resize overlap with Blender's image size and UV editor image controls; TexTools links the size to its texture and texel-density workflow.

### UV Layout Tools

| Button | Operator | Source | What it does |
| --- | --- | --- | --- |
| Align arrows<br>*Align* | `uv.textools_align` | [op_align.py](../operators/op_align.py) | Aligns selected UV vertices, edges, or islands to a chosen side, corner, center, horizontal centerline, or vertical centerline. The hidden `direction` option is set by the UI buttons. |
| Crop | `uv.textools_uv_crop` | [op_uv_crop.py](../operators/op_uv_crop.py) | Frames selected UVs into the 0-1 UV area. |
| Fill | `uv.textools_uv_fill` | [op_uv_fill.py](../operators/op_uv_fill.py) | Scales selected UVs to fill the 0-1 UV area. The `align` option can rotate the selection to a tighter orientation before filling. |
| Rectify | `uv.textools_rectify` | [op_rectify.py](../operators/op_rectify.py) | Aligns selected UV faces or vertices into a rectangular distribution. |
| Relax | `uv.textools_relax` | [op_relax.py](../operators/op_relax.py) | Smooths selected UVs. Options include `iterations` and `area_preservation` to control smoothing strength and shrink compensation. |
| Randomize | `uv.textools_randomize` | [op_randomize.py](../operators/op_randomize.py) | Randomizes selected UV islands or faces. Options control per-face mode, rounding, step size, position strength, rotation range and steps, scale range, bounds handling, and seed. |
| Centralize | `uv.textools_island_centralize` | [op_island_centralize.py](../operators/op_island_centralize.py) | Moves the selected islands by whole tiles into the 0-1 UV area, so a repeating texture looks the same. |
| Unwrap | `uv.textools_uv_unwrap` | [op_uv_unwrap.py](../operators/op_uv_unwrap.py) | Unwraps the selected UVs and keeps the unselected ones in place. Pins on selected UVs are ignored. The hidden `axis` option is set by the U and V buttons. |
| Stitch | `uv.textools_stitch` | [op_stitch.py](../operators/op_stitch.py) | Stitches neighboring UV islands to the current selection. |
| Split Sharp Edges | `uv.textools_edge_split_bevel` | [op_edge_split_bevel.py](../operators/op_edge_split_bevel.py) | Opens a gap in the UVs at the selected sharp edges that are still joined. The `padding` option is the width in pixels, and starts with the Padding of the TexTools panel. |
| Straighten<br>*Straighten Edge Chain* | `uv.textools_island_straighten_edge_loops` | [op_island_straighten_edge_loops.py](../operators/op_island_straighten_edge_loops.py) | Straightens a selected edge chain and relaxes the rest of the UV island. |

**Related Blender tools**

- Similar: Align overlaps with `bpy.ops.uv.align`; TexTools adds preset directions and multi-object workflow handling.
- The same: Move 1 Tile runs `bpy.ops.uv.move_on_axis`, without a TexTools operator.
- Similar: Crop, Fill, and Centralize overlap with `bpy.ops.uv.pack_islands` plus transform scaling; TexTools adds fixed 0-1 framing, UDIM-aware placement, and fit presets.
- Similar: Relax overlaps with Blender's UV relax and `bpy.ops.uv.minimize_stretch` style workflows; TexTools exposes iterative smoothing and area preservation in one operator.
- Similar: Unwrap overlaps with `bpy.ops.uv.unwrap`; TexTools keeps the unselected region in place and can limit the result to the U or V axis.
- Similar: Stitch overlaps with `bpy.ops.uv.stitch`; TexTools works from the selected border edges and leaves that island as it is.
- Similar: Split Sharp Edges is related to `bpy.ops.uv.select_split`, which separates the selected faces without a gap; TexTools opens one with the same width everywhere.
- Partial: Rectify, Randomize, and Straighten use custom UV geometry logic that has no single matching Blender 5 base operator.

### Island Alignment Tools

| Button | Operator | Source | What it does |
| --- | --- | --- | --- |
| Align Edge | `uv.textools_island_align_edge` | [op_island_align_edge.py](../operators/op_island_align_edge.py) | Aligns UV islands based on a selected edge. |
| Align World | `uv.textools_island_align_world` | [op_island_align_world.py](../operators/op_island_align_world.py) | Aligns selected UV islands or faces to world direction. Options include per-face processing and axis selection (`Auto`, `X`, `Y`, `Z`). |
| Sort H, Sort V<br>*Sort Islands* | `uv.textools_island_align_sort` | [op_island_align_sort.py](../operators/op_island_align_sort.py) | Rotates UV islands to minimal bounds and sorts them horizontally or vertically. Options control vertical layout, orientation alignment, and padding. |
| 90° CCW, 90° CW<br>*Rotate 90°* | `uv.textools_island_rotate_90` | [op_island_rotate_90.py](../operators/op_island_rotate_90.py) | Rotates the UV selection 90 degrees clockwise or counterclockwise around the global pivot. The hidden `angle` option is set by the UI buttons. |
| Mirror H, Mirror V<br>*Mirror* | `uv.textools_island_mirror` | [op_island_mirror.py](../operators/op_island_mirror.py) | Mirrors selected UV faces around the global pivot. The hidden `is_vertical` option selects horizontal or vertical mirroring. |

**Related Blender tools**

- Similar: Align World and Sort overlap with Blender UV alignment, rotation, and `bpy.ops.uv.pack_islands` workflows; TexTools combines orientation detection, sorting, and padding presets.
- Similar: 90° CCW and 90° CW wrap `bpy.ops.transform.rotate` with fixed UV rotation steps.
- Similar: Mirror H and Mirror V wrap `bpy.ops.transform.mirror` with horizontal and vertical UV presets.
- Partial: Align Edge uses custom selected-edge angle detection before rotating islands, so it only partially overlaps Blender transform tools.

### Island Selection Tools

| Button | Operator | Source | What it does |
| --- | --- | --- | --- |
| Similar<br>*Select Similar* | `uv.textools_select_islands_identical` | [op_select_islands_identical.py](../operators/op_select_islands_identical.py) | Selects UV islands with topology similar to the current UV selection. |
| Overlap<br>*Select Overlap* | `uv.textools_select_islands_overlap` | [op_select_islands_overlap.py](../operators/op_select_islands_overlap.py) | Selects overlapping UV islands, except one of each stack. The unselected ones don't overlap each other. |
| Outline<br>*Select Outline* | `uv.textools_select_islands_outline` | [op_select_islands_outline.py](../operators/op_select_islands_outline.py) | Reduces the current UV selection to island boundary edges. |
| Flipped<br>*Select Flipped* | `uv.textools_select_islands_flipped` | [op_select_islands_flipped.py](../operators/op_select_islands_flipped.py) | Detects and selects flipped UV faces across all polygons of the selected objects, including hidden polygons. |
| Zero Area<br>*Select Zero Area* | `uv.textools_select_zero` | [op_select_zero.py](../operators/op_select_zero.py) | Detects zero-area UV triangles across selected objects, including hidden polygons. The `precision` option controls the zero-area threshold. |

**Related Blender tools**

- Similar: Overlap builds on `bpy.ops.uv.select_overlap`; TexTools leaves one island of each stack unselected.
- Similar: Outline overlaps with `bpy.ops.uv.seams_from_islands`; TexTools turns island boundaries into the active selection and restores prior seams.
- Partial: Similar, Flipped, and Zero Area use custom topology, orientation, and zero-area tests that do not have a single matching Blender 5 UV operator.

### Texel Density And Checker Tools

| Button | Operator | Source | What it does |
| --- | --- | --- | --- |
| Pick<br>*Pick Texel Density* | `uv.textools_texel_density_get` | [op_texel_density_get.py](../operators/op_texel_density_get.py) | Measures the pixel-per-unit ratio or texel density from the current selection. |
| Apply<br>*Apply Texel Density* | `uv.textools_texel_density_set` | [op_texel_density_set.py](../operators/op_texel_density_set.py) | Scales selected UVs to match the current texel density setting. |
| Checker Map | `uv.textools_texel_checker_map` | [op_texel_checker_map.py](../operators/op_texel_checker_map.py) | Applies checker map material overrides to selected objects and cycles between checker maps and original materials. |
| Checker Map trash<br>*Checker Map Cleanup* | `uv.textools_texel_checker_map_cleanup` | [op_texel_checker_map_cleanup.py](../operators/op_texel_checker_map_cleanup.py) | Removes and unlinks checker map data from selected objects. The `bool_all` option applies cleanup to all objects in the blend file. |

**Related Blender tools**

- Partial: Pick and Apply overlap with manual UV scaling and image-size workflows; Blender 5 does not provide a matching texel-density operator.
- Similar: Checker Map overlaps with applying a material or Geometry Nodes modifier for viewport texture checking; TexTools supplies cycling checker presets and cleanup.

### Texture Management Tools

| Button | Operator | Source | What it does |
| --- | --- | --- | --- |
| Reload Textures | `uv.textools_texture_reload_all` | [op_texture_reload_all.py](../operators/op_texture_reload_all.py) | Reloads file textures and removes unused images and materials. Images with unsaved changes, such as new bakes, are neither reloaded nor removed. |
| Preview Texture | `uv.textools_texture_preview` | [op_texture_preview.py](../operators/op_texture_preview.py) | Applies the UV editor background image as a temporary material override on the appropriate selected object. |
| Preview Texture trash<br>*Preview Texture Cleanup* | `uv.textools_texture_preview_cleanup` | [op_texture_preview_cleanup.py](../operators/op_texture_preview_cleanup.py) | Removes and unlinks texture preview data from selected objects. The `bool_all` option applies cleanup to all objects in the blend file. |
| Image list: open<br>*Open Texture* | `uv.textools_texture_open` | [op_texture_open.py](../operators/op_texture_open.py) | Opens the file of the named image in the operating system. For a UDIM image, it opens the first tile. |
| Image list: save<br>*Save Texture* | `uv.textools_texture_save` | [op_texture_save.py](../operators/op_texture_save.py) | Opens a file browser and saves the named image to the chosen path. The format follows the file extension (PNG, TGA, JPEG, TIFF, or OpenEXR), and the image stays linked to the saved file. Packed images with a map in the alpha aren't saved in formats that can't hold it. UDIM images get one file for each tile: the `<UDIM>` marker is added to the name if it's missing. |
| Image list: name<br>*Select Texture* | `uv.textools_texture_select` | [op_texture_select.py](../operators/op_texture_select.py) | Selects a named image, tries to infer the matching bake mode from the image name (except for packed images), and assigns the image to UV editor views. |
| Image list: X<br>*Remove Texture* | `uv.textools_texture_remove` | [op_texture_remove.py](../operators/op_texture_remove.py) | Removes the named Blender image datablock and unlinks it from users. |

**Related Blender tools**

- Similar: Reload Textures overlaps with `bpy.ops.image.reload`; TexTools reloads all file images without unsaved changes, and also removes unused image and material data.
- Similar: Opening and saving from the image list overlap with Blender image open/save workflows such as `bpy.ops.image.open` and `bpy.ops.image.save_as`; TexTools targets the selected TexTools image path.
- Partial: Preview Texture and the rest of the image list combine image datablock management with TexTools bake-set and material-preview state.

### Baking Tools

| Button | Operator | Source | What it does |
| --- | --- | --- | --- |
| Bake | `uv.textools_bake` | [op_bake.py](../operators/op_bake.py) | Bakes selected objects using the active TexTools bake mode, or one mode for each channel, scene bake settings, selected bake sets, and generated output images. |
| Pack Baked Images | `uv.textools_bake_pack` | [op_bake_pack.py](../operators/op_bake_pack.py) | Copies images that are already baked into the channels of the packed image of each bake set, with the same options as a bake with Pack Channels. |
| Auto<br>*Auto Cage Extrusion* | `uv.textools_bake_cage_extrusion` | [op_bake_cage_extrusion.py](../operators/op_bake_cage_extrusion.py) | Sets Cage Extrusion to the smallest value with which nothing of the high poly sticks out of the cage, for all the selected bake sets without cage objects. |
| Match Names | `uv.textools_bake_organize_names` | [op_bake_organize_names.py](../operators/op_bake_organize_names.py) | Matches high-poly object names to low-poly objects using bounding boxes. |
| Explode | `uv.textools_bake_explode` | [op_bake_explode.py](../operators/op_bake_explode.py) | Moves the selected bake sets apart with location keyframes. |

**Related Blender tools**

- Partial: Bake extends `bpy.ops.object.bake` with bake sets, generated target images, single-channel material bakes, Color ID and vertex-color sources, UDIM handling, and post-processing of the baked images.
- Same: The Cage option, Clear Image, and the choice between an image and the active color attribute are `use_cage`, `use_clear`, and `target` in `scene.render.bake`, and Auto Save uses `Image.save()`. TexTools always bakes into a separate image when Clear Image is off, and merges it with the previous one at the end, so that anti-aliasing, Glossiness, and Curvature only change the new pixels. Vertex colors are baked into a temporary attribute, because Blender always replaces all four channels. The `save_mode` option of `bpy.ops.object.bake` isn't used, because it would skip the post-processing of the images.
- None: Blender can't bake into a single channel. Pack Channels bakes into a separate image too, and then adds the channel to the packed one, which uses the Channel Packed alpha mode of Blender. With All, it does one bake for each channel, and replaces the image after the last one.
- None: Blender has no operator that packs images into channels. Pack Baked Images only replaces the bake, and does the rest in the same way as Pack Channels.
- None: Blender has no display for the cage or for the maximum ray distance. Show Cage calculates both surfaces with the rules of Blender's bake. It has no effect on the result.
- None: Blender doesn't check the cage, and can't set its extrusion. Auto Cage Extrusion only changes the value of the option.
- None: Match Names and Explode are TexTools bake-set workflow operators with no direct Blender 5 base operator.

#### Bake Mode Identifiers

The active mode is stored in `scene.TT_bake_mode` as the identifier plus `.bip`, for example `normal_tangent.bip`. The identifier is also the last part of the image names, except for packed images, which end in `packed`.

If `bake_channel` in `scene.texToolsSettings` is `ALL`, the modes come from `bake_mode_rgb`, `bake_mode_r`, `bake_mode_g`, `bake_mode_b`, and `bake_mode_a` instead. They store the identifier without `.bip`, or `NONE`.

- Normal and surface detail: `normal_tangent_bevel`, `normal_object_bevel`, `normal_object`, `normal_tangent`, `curvature`, `bevel_mask`, `wireframe`, `thickness`, `cavity`.
- Selection and ID sources: `selection`, `dust`, `id_element`, `id_material`, `color_attribute`, `position`, `paint_base`.
- Material channels: `base_color`, `sss_color`, `specular_tint`, `specular`, `sss_strength`, `metallic`, `anisotropic`, `anisotropic_rotation`, `sheen`, `sheen_tint`, `clearcoat`, `clearcoat_roughness`, `clearcoat_tint`, `transmission_roughness`, `emission_strength`, `alpha`.
- Blender bake outputs: `ao`, `shadow`, `combined`, `glossiness`, `roughness`, `diffuse`, `environment`, `transmission`, `uv`, `emission`.

Technical notes:

- Baking works on temporary copies of the materials. Materials, render settings, and visibility are restored when the bake finishes or fails, and a failed bake keeps the previous image.
- `curvature` is computed from a tangent-space normal map. For vertex colors, it compares the object-space normals at both ends of each edge instead, so it doesn't depend on the UVs.
- `emission` ignores Emission Strength by default, except for materials where the strength is 0.

### Color ID Tools

| Button | Operator | Source | What it does |
| --- | --- | --- | --- |
| Swatch: assign<br>*Assign Color* | `uv.textools_color_assign` | [op_color_assign.py](../operators/op_color_assign.py) | Assigns a swatch to the selected objects, or to the selected faces in Edit Mode. The `index` option selects the swatch and the material slot. |
| Clear<br>*Clear Colors* | `uv.textools_color_clear` | [op_color_clear.py](../operators/op_color_clear.py) | Removes all the material slots of the active object, or its Color ID vertex colors in Vertex Colors mode. |
| Swatch: select<br>*Select by Color* | `uv.textools_color_select` | [op_color_select.py](../operators/op_color_select.py) | Selects faces that match the selected material Color ID swatch. The `index` option selects the swatch. |
| Swatch: select (Vertex Colors mode)<br>*Select by Vertex Color* | `uv.textools_color_select_vertex` | [op_color_select_vertex.py](../operators/op_color_select_vertex.py) | Selects faces that match the selected vertex color swatch. The `index` option selects the swatch. |
| From > Mesh Elements<br>*Color ID from Mesh Elements* | `uv.textools_color_from_elements` | [op_color_from_elements.py](../operators/op_color_from_elements.py) | Assigns a Color ID to each mesh element. |
| From > Materials<br>*Color ID from Materials* | `uv.textools_color_from_materials` | [op_color_from_materials.py](../operators/op_color_from_materials.py) | Assigns Color IDs based on mesh material slots. |
| From > Directions<br>*Color ID from Directions* | `uv.textools_color_from_directions` | [op_color_from_directions.py](../operators/op_color_from_directions.py) | Assigns Color IDs by face direction. The `directions` option groups faces into 2, 3, 4, or 6 direction buckets. |
| To > Texture Atlas<br>*Color ID to Texture Atlas* | `uv.textools_color_convert_to_texture` | [op_color_convert_texture.py](../operators/op_color_convert_texture.py) | Packs Color ID materials into a single texture and matching UV layout. |
| To > Vertex Colors<br>*Color ID to Vertex Colors* | `uv.textools_color_convert_to_vertex_colors` | [op_color_convert_vertex_colors.py](../operators/op_color_convert_vertex_colors.py) | Converts Color ID material assignments into a color attribute or vertex color layer. |
| IO > Export Colors<br>*Export Colors* | `uv.textools_color_io_export` | [op_color_io_export.py](../operators/op_color_io_export.py) | Exports the current Color ID palette to the clipboard. |
| IO > Import Colors<br>*Import Colors* | `uv.textools_color_io_import` | [op_color_io_import.py](../operators/op_color_io_import.py) | Imports hex colors from the clipboard into the current Color ID palette. |

**Related Blender tools**

- Similar: Assigning and selecting by color overlap with `bpy.ops.object.material_slot_assign` and material-index selection workflows; TexTools manages Color ID swatches and material slots.
- Partial: The Vertex Colors mode and conversion overlap with Blender color attributes; TexTools adds color averaging, threshold matching, and material-to-color conversion.
- Partial: Texture Atlas overlaps with `bpy.ops.uv.unwrap` and image/material creation; TexTools packs the Color ID palette into a generated atlas workflow.
- None: Clear, IO, and the tools under Convert > From are TexTools Color ID palette and assignment workflows without a single matching Blender 5 base operator.

### Mesh Texture Tools

| Button | Operator | Source | What it does |
| --- | --- | --- | --- |
| Create UV Mesh | `uv.textools_meshtex_create` | [op_meshtex_create.py](../operators/op_meshtex_create.py) | Creates a new mesh from the UVs of the active object, or from the selected ones in Edit Mode. Its shape keys store the flat shape and the shape of the model. |
| Create Pattern | `uv.textools_meshtex_pattern` | [op_meshtex_pattern.py](../operators/op_meshtex_pattern.py) | Creates mesh patterns such as hexagons, triangles, diamonds, rectangles, stripes, and bricks. Options include mode, repetition size, and scale. |
| Trim | `uv.textools_meshtex_trim` | [op_meshtex_trim.py](../operators/op_meshtex_trim.py) | Cuts the selected meshes to the outline of the UV Mesh with a Boolean modifier. |
| Collapse Trim | `uv.textools_meshtex_trimcollapse` | [op_meshtex_trim_collapse.py](../operators/op_meshtex_trim_collapse.py) | Converts the trimmed meshes to plain meshes, which applies all their modifiers. |
| Wrap | `uv.textools_meshtex_wrap` | [op_meshtex_wrap.py](../operators/op_meshtex_wrap.py) | Binds the selected meshes to the UV Mesh with a Surface Deform modifier, so they follow it from the flat shape to the shape of the model. |

**Related Blender tools**

- Similar: Create Pattern uses Blender mesh primitive operators such as `bpy.ops.mesh.primitive_circle_add` and `bpy.ops.mesh.primitive_plane_add`, then adds modifier presets for repeatable texture patterns.
- Similar: Trim and Collapse Trim overlap with Boolean modifier and `bpy.ops.object.convert` workflows; TexTools packages them for mesh texture trimming.
- Similar: Wrap uses `bpy.ops.object.surfacedeform_bind`; TexTools sets up the UV Mesh as the target and wrap workflow.
- Partial: Create UV Mesh converts selected UV coordinates into mesh geometry, which has no single matching Blender 5 base operator.

### Unwrap And Mesh Cleanup Tools

| Button | Operator | Source | What it does |
| --- | --- | --- | --- |
| Edge Peel | `uv.textools_unwrap_edge_peel` | [op_unwrap_edge_peel.py](../operators/op_unwrap_edge_peel.py) | Unwraps pipe-shaped geometry along the edge loops of the edges selected in the 3D View. |
| Iron Faces | `uv.textools_unwrap_faces_iron` | [op_unwrap_faces_iron.py](../operators/op_unwrap_faces_iron.py) | Unwraps selected faces into a single UV island. |
| Mark Seams | `uv.textools_mark_seams` | [op_mark_seams.py](../operators/op_mark_seams.py) | Marks seams around the selected faces, at the edges marked as sharp, or by angle. The `source` option (`BORDER`, `SHARP`, `ANGLE`) follows the selection if it isn't set. The other options are `angle` and `mark_sharp`. |
| Smooth by UV Islands | `uv.textools_smoothing_uv_islands` | [op_smoothing_uv_islands.py](../operators/op_smoothing_uv_islands.py) | Applies smooth normals and sharp edges to mesh borders defined by UV islands. The `soft_self_border` option avoids sharpening borders where an island borders itself. |

**Related Blender tools**

- Similar: Edge Peel and Iron Faces build on `bpy.ops.uv.unwrap`; TexTools adds seam preparation, island cleanup, and rectification for specific unwrap workflows.
- Similar: Mark Seams combines `bpy.ops.mesh.region_to_loop` or `bpy.ops.mesh.edges_select_sharp` with `bpy.ops.mesh.mark_seam`; TexTools does it in one step and keeps the selection.
- Similar: Smooth by UV Islands overlaps with `bpy.ops.uv.seams_from_islands` and `bpy.ops.mesh.faces_shade_smooth`; TexTools automates sharp-edge setup from UV island borders.

### Support And Internal Operators

These operators are registered by the extension but are primarily used by TexTools UI helpers.

| Button | Operator | Source | What it does |
| --- | --- | --- | --- |
| Select Bake Set | `uv.op_select_bake_set` | [op_select_bake_set.py](../operators/op_select_bake_set.py) | Selects the low, high, cage, and related objects that belong to a named bake set. |
| Select Bake Type | `uv.op_select_bake_type` | [op_select_bake_type.py](../operators/op_select_bake_type.py) | Selects bake objects by role, such as low, high, cage, float, or issue objects. |
| Message | `ui.textools_popup` | [utilities_ui.py](../utilities/utilities_ui.py) | Shows a small popup message and reports that message to Blender's info log. |
