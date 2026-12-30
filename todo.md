# To Do

Proposed future work for TexTools, from most to least urgent. Nothing here is decided or scheduled.

## Baking

- [ ] **Support all UDIM tiles in Curvature.** Only the first tile works now. Python can only read the pixels of the first tile, so the other ones need another way, such as a separate image for each tile.
- [ ] **Consider removing SSS Color.** It gives the same result as Base Color.
- [ ] **Keep UDIM images when Clear Image is off.** It only works with normal images now. Blender can bake into the existing tiles, but there is no way to copy a tiled image first, so a failed bake would damage it. Before Blender 5.2, the changes that aren't saved yet would also be lost. Pack Channels has the same limit.
