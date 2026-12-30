"""Turns the captures into the images of the manual. Runs in normal Python with Pillow, started by make.py.

Each image is a function below, marked with its file name and the scenes that it needs captures from. To change
an image, change its function. Positions are in pixels from the top left of the capture.
"""
import json
import os
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

BACKGROUND = (24, 24, 24)
TEXT = (235, 235, 235)
ACCENT = (255, 206, 64)
DIALOG = (24, 24, 24)  # Background of the dialogs in the default theme
GAP = 12

IMAGES = {}  # File name without extension: (scenes, function, largest width, colors)
raw_folder = ""
captures = {}


def image(name, *scenes, width=None, colors=256):
	"""Register the function that makes an image. colors=None keeps all of them, for images with gradients."""
	def register(function):
		IMAGES[name] = scenes, function, width, colors
		return function
	return register


def save(name, folder):
	_, function, width, colors = IMAGES[name]
	result = function()
	if width and result.width > width:
		result = to_width(result, width)
	if colors:
		result = result.quantize(colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG)
	result.info.pop('icc_profile', None)
	path = os.path.join(folder, name + '.png')
	result.save(path, optimize=True)
	return f"{name}.png  {result.width} x {result.height}, {os.path.getsize(path) // 1024} KB"


def load_captures(folder):
	global raw_folder
	raw_folder = folder
	for file_name in os.listdir(folder):
		if file_name.endswith('.json'):
			with open(os.path.join(folder, file_name)) as file:
				captures.update(json.load(file))


# ------------------------------------------------------------------ building blocks

def capture(name, box=None):
	"""A capture, cropped to the part that its scene chose, or to a box in the whole window"""
	result = Image.open(os.path.join(raw_folder, name + '.png')).convert('RGB')
	box = box or captures.get(name)
	return result.crop([round(value) for value in box]) if box else result


def to_width(picture, width):
	return picture.resize((width, round(picture.height * width / picture.width)), Image.LANCZOS)


def to_height(picture, height):
	return picture.resize((round(picture.width * height / picture.height), height), Image.LANCZOS)


def fit(picture, width, height):
	"""Scale to fit in a frame, and fill the rest with the color of the bottom left corner"""
	scale = min(width / picture.width, height / picture.height)
	scaled = picture.resize((round(picture.width * scale), round(picture.height * scale)), Image.LANCZOS)
	frame = Image.new('RGB', (width, height), picture.getpixel((2, picture.height - 2)))
	frame.paste(scaled, ((width - scaled.width) // 2, (height - scaled.height) // 2))
	return frame


def font(size):
	for name in ('segoeuib.ttf', 'Arial Bold.ttf', 'DejaVuSans-Bold.ttf'):
		try:
			return ImageFont.truetype(name, size)
		except OSError:
			pass
	return ImageFont.load_default(size)


def row(*parts, size=22, bar=42):
	"""Pictures next to each other, each with its title: (picture, title)"""
	height = max(picture.height for picture, _ in parts)
	width = sum(picture.width for picture, _ in parts) + GAP * (len(parts) - 1)
	result = Image.new('RGB', (width, height + bar), BACKGROUND)
	draw = ImageDraw.Draw(result)
	x = 0
	for picture, title in parts:
		result.paste(picture, (x, bar + (height - picture.height) // 2))
		draw.text((x + 10, bar / 2), title, font=font(size), fill=TEXT, anchor='lm')
		x += picture.width + GAP
	return result


def rows(parts, columns, **options):
	"""Several rows with the same number of pictures"""
	lines = [row(*parts[k:k + columns], **options) for k in range(0, len(parts), columns)]
	height = sum(line.height for line in lines) + GAP * (len(lines) - 1)
	result = Image.new('RGB', (max(line.width for line in lines), height), BACKGROUND)
	y = 0
	for line in lines:
		result.paste(line, (0, y))
		y += line.height + GAP
	return result


def dialog(name, before):
	"""A dialog, wherever it opened: the solid area of its background color that wasn't there in an earlier capture"""
	after, earlier = [Image.open(os.path.join(raw_folder, n + '.png')).convert('RGB') for n in (name, before)]
	background = Image.new('RGB', after.size, DIALOG)

	def differs(picture, other):
		return ImageChops.difference(picture, other).convert('L').point(lambda value: 255 if value else 0)

	new_background = ImageChops.subtract(differs(after, earlier), differs(after, background))
	left, top, right, bottom = new_background.filter(ImageFilter.MinFilter(7)).getbbox()  # Drops text and thin lines
	return after.crop((left - 3, top - 3, right + 3, bottom + 3))


def add_number(draw, number, x, y, radius):
	draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=ACCENT, outline=(20, 20, 20), width=2)
	draw.text((x, y), str(number), font=font(int(radius * 1.35)), fill=(20, 20, 20), anchor='mm')


def numbered_window(name, box, positions, radius=20):
	"""A whole window with numbers on it, cropped to a box"""
	result = capture(name, (0, 0, *Image.open(os.path.join(raw_folder, name + '.png')).size))
	draw = ImageDraw.Draw(result)
	for number, (x, y) in enumerate(positions, 1):
		add_number(draw, number, x, y, radius)
	return result.crop(box)


def numbered_panel(name, top, bottom, heights):
	"""The panel between two heights of the sidebar, with numbers in a margin next to it"""
	margin = 48
	panel = capture(name).crop((11, top, 380, bottom))
	result = Image.new('RGB', (panel.width + margin, panel.height), BACKGROUND)
	result.paste(panel, (margin, 0))
	draw = ImageDraw.Draw(result)
	for number, y in enumerate(heights, 1):
		add_number(draw, number, margin // 2, y - top, 15)
	return result


def objects_in(*names, pad=36, top=100):
	"""Captures of the 3D View, all cropped to the same box around what they show. top skips the header."""
	side = 36
	pictures = [capture(name) for name in names]
	boxes = []
	for picture in pictures:
		inner = picture.crop((side, top, picture.width - side, picture.height - 12))
		empty = Image.new('RGB', inner.size, inner.getpixel((3, inner.height - 3)))
		difference = ImageChops.difference(inner, empty).convert('L')
		boxes.append(difference.point(lambda value: 255 if value > 10 else 0).getbbox())
	box = (
		max(0, min(b[0] for b in boxes) + side - pad),
		max(top - 40, min(b[1] for b in boxes) + top - pad),
		min(pictures[0].width, max(b[2] for b in boxes) + side + pad),
		min(pictures[0].height, max(b[3] for b in boxes) + top + pad))
	return [picture.crop(box) for picture in pictures]


# ------------------------------------------------------------------ window and panels

@image('overview', 'overview', width=1400, colors=None)
def overview():
	return numbered_window('overview', (0, 0, 2100, 1180), [(664, 18), (1124, 380), (696, 250), (82, 98)], 17)


@image('panel-textools', 'overview')
def panel_textools():
	return numbered_panel('panel_units', 0, 462, [64, 93, 122, 158, 194, 230, 268])


@image('panel-uv-layout', 'layout_panel')
def panel_uv_layout():
	return numbered_panel('panel_layout', 40, 911, [138, 248, 344, 400, 441, 510, 630, 750, 846])


@image('panel-baking', 'bake')
def panel_baking():
	return numbered_panel('panel_bake', 78, 1059, [158, 221, 288, 358, 420, 478, 596, 735, 828, 891, 947, 994, 1023])


@image('panel-color-id', 'color_id')
def panel_color_id():
	return numbered_panel('panel_colors', 116, 468, [185, 223, 264, 305, 334, 363, 433])


@image('panel-mesh-uv-tools', 'mesh_uv_tools')
def panel_mesh_uv_tools():
	return numbered_panel('panel_mesh', 154, 511, [230, 266, 307, 336, 384, 431, 468])


@image('menu-uv', 'overview')
def menu_uv():
	return capture('menu_uv', (130, 838, 350, 1140))


@image('install', 'install', width=1000)
def install():
	return numbered_window('install_menu', (0, 0, 1260, 320), [(236, 268), (1196, 26), (962, 193)], 18)


@image('preferences', 'addon_preferences', width=860)
def preferences():
	# Starts below the path of the add-on, which contains the name of the user
	bottom = Image.open(os.path.join(raw_folder, 'addon_preferences.png')).height
	return capture('addon_preferences', (254, 432, 1296, bottom))


# ------------------------------------------------------------------ UV layout

def register_uv_comparison(name, prefix, after='After'):
	@image(name, 'uv_tools')
	def before_and_after():
		return row(
			(to_width(capture(prefix + '_before'), 420), 'Before'),
			(to_width(capture(prefix + '_after'), 420), after))


register_uv_comparison('align', 'align', 'After ↓ (Selection)')
register_uv_comparison('align-edge', 'align_edge')
register_uv_comparison('align-world', 'align_world')
register_uv_comparison('rectify', 'rectify')
register_uv_comparison('relax', 'relax')
register_uv_comparison('sort', 'sort')
register_uv_comparison('split-sharp-edges', 'split_sharp')
register_uv_comparison('stitch', 'stitch')
register_uv_comparison('straight', 'straight')


@image('crop-fill', 'uv_tools')
def crop_fill():
	names = (('crop_before', 'Before'), ('crop_after', 'Crop'), ('fill_after', 'Fill'))
	return row(*[(to_width(capture(name), 360), title) for name, title in names])


@image('randomize', 'uv_tools', 'layout_panel')
def randomize():
	return row(
		(to_width(capture('randomize_before'), 340), 'Before'),
		(to_width(capture('randomize_after'), 340), 'After'),
		(to_width(dialog('dialog_randomize', 'panel_layout'), 440), 'Options'))


@image('resize', 'layout_panel')
def resize():
	return dialog('dialog_resize', 'panel_layout')


@image('select-tools', 'uv_tools')
def select_tools():
	names = (
		('similar_before', 'One island selected'), ('similar_after', 'Similar'), ('overlap_after', 'Overlap'),
		('flipped_after', 'Flipped'), ('zero_after', 'Zero Area'), ('bounds_after', 'Outline'))
	return rows([(to_width(capture(name), 340), title) for name, title in names], 3)


@image('edge-peel', 'model_tools')
def edge_peel():
	model = to_height(objects_in('peel_before_3d', 'peel_after_3d', top=20)[0], 420)
	ImageDraw.Draw(model).ellipse((218, 100, 298, 146), outline=ACCENT, width=3)  # Around the selected edge
	uvs = to_height(capture('peel_after_uv'), 420)
	return row((model, 'One lengthwise edge selected'), (uvs, 'UVs after Edge Peel'))


@image('iron-faces', 'model_tools')
def iron_faces():
	pictures = (*objects_in('iron_before_3d', top=20), capture('iron_before_uv'), capture('iron_after_uv'))
	return row(*zip([to_height(picture, 420) for picture in pictures], ('Selected faces', 'Before', 'After')))


@image('mark-seams', 'model_tools')
def mark_seams():
	pictures = objects_in('seams_faces_before_3d', 'seams_before_3d', 'seams_after_3d', top=20)
	return row(*zip([to_width(picture, 340) for picture in pictures], ('Selected faces', 'Seams around them', 'Seams at the sharp edges')))


@image('texel-density', 'model_tools')
def texel_density():
	before, after = objects_in('density_before_3d', 'density_after_3d', top=20)
	return row(
		(to_width(before, 440), 'Before: the barrel has less resolution'),
		(to_width(after, 440), 'After: same density'))


@image('smooth-by-uv-islands', 'model_tools')
def smooth_by_uv_islands():
	before, after = objects_in('smooth_before_3d', 'smooth_after_3d', top=20)
	pictures = (before, capture('smooth_islands_uv'), after)
	return row(*zip([to_height(picture, 420) for picture in pictures], ('Before', 'UV islands', 'After')))


# ------------------------------------------------------------------ baking

@image('bake-setup', 'bake', width=1400, colors=None)
def bake_setup():
	return numbered_window('bake_setup', (0, 0, 2100, 1070), [(1712, 190), (836, 592), (1112, 717), (764, 236)])


@image('bake-result', 'bake', width=1000, colors=None)
def bake_result():
	return capture('bake_result', (0, 40, 1160, 1145))


@image('bake-modes', 'bake_mode_menu', width=870, colors=None)
def bake_modes():
	return capture('bake_mode_menu', (290, 160, 1160, 1316))


@image('bake-cage', 'bake_samples', colors=None)
def bake_cage():
	return row(
		(to_width(capture('cage_none'), 420), 'Cage Extrusion 0'),
		(to_width(capture('mode_normal_tangent'), 420), 'Cage Extrusion 0.03'))


@image('bake-show-cage', 'bake_cage', colors=None)
def bake_show_cage():
	pictures = objects_in('cage_small', 'cage_auto', 'cage_distance', pad=20)
	titles = ('Too small', 'After Auto', 'With a Ray Distance')
	return row(*zip([to_width(picture, 360) for picture in pictures], titles))


@image('bake-cage-warning', 'bake_cage')
def bake_cage_warning():
	return capture('panel_cage').crop((11, 594, 380, 746))


@image('panel-pack-channels', 'bake_cage')
def panel_pack_channels():
	return capture('panel_pack').crop((11, 78, 380, 600))


@image('bake-samples', 'bake_samples', colors=None)
def bake_samples():
	modes = (
		('normal_tangent', 'Tangent Normal'), ('normal_object', 'Object Normal'),
		('normal_tangent_bevel', 'Tangent Bevel'), ('ao', 'AO'), ('curvature', 'Curvature'), ('cavity', 'Cavity'),
		('dust', 'Dust'), ('bevel_mask', 'Bevel Mask'), ('thickness', 'Thickness'), ('id_element', 'Element ID'),
		('position', 'Position'), ('paint_base', 'Paint Base'))
	return rows([(to_width(capture('mode_' + mode), 250), title) for mode, title in modes], 4, size=18, bar=34)


@image('bake-preview', 'bake')
def bake_preview():
	pictures = objects_in('preview_none', 'preview_normal_tangent', 'preview_ao', 'preview_curvature', pad=20)
	titles = ('Low poly', 'Tangent Normal', 'AO', 'Curvature')
	return row(*zip([to_width(picture, 270) for picture in pictures], titles), size=20)


@image('explode', 'bake')
def explode():
	before, after = objects_in('explode_before', 'explode_after', pad=24)
	return row((to_width(before, 420), 'Frame 0'), (to_width(after, 420), 'Last frame'))


# ------------------------------------------------------------------ Color ID and Mesh UV Tools

@image('color-id-assign', 'color_id')
def color_id_assign():
	pictures = objects_in('color_select', 'color_assign', 'color_all')
	titles = ('Select faces', 'Assign a color', 'All parts assigned')
	return row(*zip([to_width(picture, 360) for picture in pictures], titles))


@image('color-id-convert', 'color_id')
def color_id_convert():
	elements, directions = [to_width(picture, 360) for picture in objects_in('color_elements', 'color_directions')]
	return row(
		(elements, 'From > Mesh Elements'),
		(directions, 'From > Directions (6)'),
		(fit(capture('color_atlas'), elements.height, elements.height), 'To > Texture Atlas'))


@image('mesh-uv-tools', 'mesh_uv_tools')
def mesh_uv_tools():
	model, wrapped = objects_in('mesh_model', 'mesh_wrap_full', pad=24)
	uv_mesh, pattern, trimmed = objects_in('mesh_uv_mesh', 'mesh_pattern', 'mesh_trim', pad=20)
	half, = objects_in('mesh_wrap_half', pad=40)
	parts = (
		(model, '1. Model with UVs'), (uv_mesh, '2. Create UV Mesh'), (pattern, '3. Pattern above it'),
		(trimmed, '4. Trim'), (half, '5. Wrap (slider at 0.6)'), (wrapped, '6. Wrap (slider at 0)'))
	return rows([(fit(picture, 380, 330), title) for picture, title in parts], 3, size=20)
