"""Makes the icon and the banner of TexTools, for the pages that present the extension.

	python docs/screenshots/artwork.py --blender <path to blender>  both
	python docs/screenshots/artwork.py icon                         only the icon, which needs no Blender

See README.md in this folder.
"""
import argparse
import json
import numpy as np
import os
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True

import make  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter, ImageFont  # noqa: E402

ORANGE = (255, 138, 40)
MINT = (92, 206, 160)
VIOLET = (140, 136, 255)
PINK = (255, 100, 225)
DOT = (255, 236, 214)  # Inside of the UV vertices


def main():
	options = parse_arguments()
	raw_folder = os.path.join(options.work, 'raw')
	os.makedirs(raw_folder, exist_ok=True)
	os.makedirs(options.out, exist_ok=True)
	if 'icon' in options.images:
		save(icon(), 'icon', options.out)
	if 'banner' in options.images:
		run_scene(options, 'banner_bake')
		draw_uv_images(raw_folder)
		run_scene(options, 'banner_render')
		save(banner(raw_folder), 'banner', options.out)


def parse_arguments():
	parser = argparse.ArgumentParser(description="Makes the icon and the banner of TexTools.")
	parser.add_argument('images', nargs='*', metavar='image', help="icon or banner; both if left out")
	parser.add_argument('--blender', default=shutil.which('blender'), help="path of Blender, if it isn't on PATH")
	parser.add_argument('--out', default=os.path.join(make.REPO, 'docs', 'images'), help="folder for the images")
	parser.add_argument('--work', default=os.path.join(tempfile.gettempdir(), 'textools-artwork'), help="folder for the baked maps and logs")
	options = parser.parse_args()
	options.images = options.images or ['icon', 'banner']
	unknown = set(options.images) - {'icon', 'banner'}
	if unknown:
		parser.error(f"unknown image: {', '.join(sorted(unknown))}. Choose from: icon, banner")
	if 'banner' in options.images and not (options.blender and os.path.isfile(options.blender)):
		parser.error("Blender not found, give its path with --blender")
	options.work = os.path.abspath(options.work)
	return options


def run_scene(options, scene):
	print(f"Running {scene}", flush=True)
	error = make.capture_scene(options.blender, options.work, scene)
	if error:
		sys.exit(f"{scene}: {error}")


def save(picture, name, folder):
	path = os.path.join(folder, name + '.png')
	picture.save(path, optimize=True)
	print(f"{name}.png  {picture.width} x {picture.height}, {os.path.getsize(path) // 1024} KB")


# ------------------------------------------------------------------ icon

NET = ((0, 0), (1, 0), (2, 0), (1, 1), (1, 2), (1, 3))  # A cube unwrapped into a T, as columns and rows
SCALE = 8  # The icon is drawn larger and then reduced, for smooth edges


def icon():
	size, cell = 256 * SCALE, 55 * SCALE
	left, top = (size - 3 * cell) // 2, (size - 4 * cell) // 2
	corners = [(left + column * cell, top + row * cell) for column, row in NET]
	result = icon_background(size)
	outline = result.getchannel('A')

	shadow = Image.new('L', (size, size), 0)
	draw = ImageDraw.Draw(shadow)
	for x, y in corners:
		draw.rectangle((x, y + 4 * SCALE, x + cell, y + cell + 4 * SCALE), fill=150)
	black = Image.new('RGBA', (size, size), 'black')
	black.putalpha(shadow.filter(ImageFilter.GaussianBlur(5 * SCALE)))
	result = Image.alpha_composite(result, black)
	result.putalpha(outline)

	normal, checker = normal_map(cell), checker_map(cell, 4, (236, 240, 238))
	for (x, y), (column, _) in zip(corners, NET):
		result.paste(normal if column == 1 else checker, (x, y))
	faces = [[(x, y), (x + cell, y), (x + cell, y + cell), (x, y + cell)] for x, y in corners]
	draw_uv_edges(result, faces, width=29, radius=46, outline=23)
	return result.resize((256, 256), Image.LANCZOS)


def icon_background(size):
	"""A rounded square, lighter at the top"""
	y = np.linspace(0, 1, size)[:, None, None]
	gradient = np.array((58, 60, 68)) * (1 - y) + np.array((26, 27, 31)) * y
	result = Image.fromarray(np.repeat(gradient, size, axis=1).astype(np.uint8)).convert('RGBA')
	mask = Image.new('L', (size, size), 0)
	ImageDraw.Draw(mask).rounded_rectangle((0, 0, size - 1, size - 1), size * 0.2, fill=255)
	result.putalpha(mask)
	return result


def normal_map(size):
	"""The normal map of a square with beveled edges and a round button"""
	def step(start, end, value):
		t = np.clip((value - start) / (end - start), 0, 1)
		return t * t * (3 - 2 * t)

	line = np.abs((np.arange(size) + 0.5) / size - 0.5)
	x, y = np.meshgrid(line, line)
	height = 0.11 * (2 - step(0.36, 0.46, np.maximum(x, y)) - step(0.14, 0.24, np.hypot(x, y)))
	down, right = np.gradient(height, 1 / size)
	normals = np.dstack((-right, down, np.ones_like(height)))
	normals /= np.linalg.norm(normals, axis=2, keepdims=True)
	return Image.fromarray(((normals * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8))


def checker_map(size, count, light):
	odd = np.indices((size, size)) * count // size
	return Image.fromarray(np.where(odd.sum(axis=0)[..., None] % 2, MINT, light).astype(np.uint8))


def draw_uv_edges(picture, faces, width, radius=0, outline=0):
	"""Draw faces like the UV Editor does, with a dot on each vertex if there is a radius"""
	draw = ImageDraw.Draw(picture)
	for face in faces:
		for start, end in zip(face, face[1:] + face[:1]):
			draw.line((*start, *end), fill=ORANGE, width=width)
	if radius:
		for x, y in sorted({point for face in faces for point in face}):
			draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=DOT, outline=ORANGE, width=outline)


# ------------------------------------------------------------------ banner

def draw_uv_images(raw_folder):
	"""The UV layout on the floor, and the checker with the UV edges on the crate"""
	size, grid = 4096, (74, 77, 88)
	with open(os.path.join(raw_folder, 'crate_uvs.json')) as file:
		faces = [[(u * size, (1 - v) * size) for u, v in face] for face in json.load(file)]

	sheet = Image.new('RGB', (size, size), (44, 46, 53))
	draw = ImageDraw.Draw(sheet)
	for i in range(1, 8):
		position = i * size // 8
		draw.line((position, 0, position, size), fill=grid, width=10)
		draw.line((0, position, size, position), fill=grid, width=10)
	draw.rectangle((0, 0, size - 1, size - 1), outline=(140, 144, 160), width=18)
	islands = Image.new('L', (size, size), 0)
	draw = ImageDraw.Draw(islands)
	for face in faces:
		draw.polygon(face, fill=255)
	normal = Image.open(os.path.join(raw_folder, 'crate_normal_tangent.png')).convert('RGB')
	sheet.paste(normal.resize((size, size), Image.LANCZOS), mask=islands)
	draw_uv_edges(sheet, faces, width=20, radius=34, outline=11)
	sheet.save(os.path.join(raw_folder, 'crate_sheet.png'))

	checker = checker_map(size, 32, (232, 236, 234))
	draw_uv_edges(checker, faces, width=22)
	checker.save(os.path.join(raw_folder, 'crate_checker.png'))


def banner(raw_folder):
	"""The rendered crate, with the text on the left"""
	picture = np.asarray(Image.open(os.path.join(raw_folder, 'banner_render.png')).convert('RGB'), np.float32)
	across = np.linspace(0, 1, picture.shape[1])[None, :, None]
	shade = 1 - 0.45 * np.clip(1 - across / 0.55, 0, 1) ** 1.2  # Darker behind the text
	noise = np.random.default_rng(1).uniform(-0.5, 0.5, picture.shape)  # Hides the steps in the dark gradients
	result = Image.fromarray(np.clip(picture * shade + noise, 0, 255).astype(np.uint8))

	def text(x, y, string, size, weight, color, tracking=0.0, kerning={}):
		"""Pillow alone doesn't use the kerning of this font, so the title brings its own. Returns where the text ends."""
		font = ImageFont.truetype(os.path.join(raw_folder, 'Inter.woff2'), size)
		font.set_variation_by_axes([32, weight])  # Optical size and weight
		for letter, following in zip(string, string[1:] + ' '):
			draw.text((x, y), letter, font=font, fill=color, anchor='ls')
			x += font.getlength(letter) + tracking + kerning.get(letter + following, 0) * size
		return x

	draw = ImageDraw.Draw(result)
	left = 112
	text(
		left - 8, 530, "TexTools", 196, 750, (250, 250, 252), -2,
		{'Te': -0.08, 'To': -0.08, 'xT': 0.012, 'ls': 0.026})
	text(left, 613, "UV and texture tools for Blender", 46, 500, (206, 209, 220), -0.3)
	x, y = left, 685
	for feature, color in (("UV Layout", ORANGE), ("Baking", VIOLET), ("Texel Density", MINT), ("Color ID", PINK)):
		draw.rounded_rectangle((x, y - 19, x + 18, y - 1), 4, fill=color)
		x = text(x + 30, y, feature, 28, 550, (232, 234, 240)) + 36
	return result


if __name__ == "__main__":
	main()
