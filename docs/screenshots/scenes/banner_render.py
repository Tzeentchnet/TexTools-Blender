"""The picture on the banner: a crate that shows a different map in each slice, above its UV layout. Uses the images of banner_bake.py and artwork.py."""
import bpy
import math
import numpy as np
import os
from mathutils import Color, Vector

import props
import session
from scenes.banner_bake import PARTS
from session import clear_scene, look, say

SLICE_DIRECTION = (0.94, 0, 0.34)
CUTS = (-0.21, 0.13, 0.47)  # Where the slices start along that direction
PAINT = {  # Color in sRGB, roughness, metallic
	'frame': ((118, 128, 142), 0.4, 0.35),
	'panel': ((150, 160, 172), 0.45, 0.15),
	'rib': ((255, 132, 30), 0.35, 0),
	'screw': ((225, 225, 230), 0.25, 1),
}
LIGHTS = (  # Location, size, power, color
	((-3.2, -4.5, 4.2), 3, 350, (255, 244, 232)),
	((4.5, 3, 3.5), 2.5, 200, (185, 178, 255)),
	((-3.5, 3.5, 3.5), 3, 110, (190, 225, 255)),
)


def steps():
	clear_scene()
	for collection in (bpy.data.lights, bpy.data.cameras):
		for block in list(collection):
			collection.remove(block)

	crate = props.crate_low()
	crate.location = (0, 0, 1)
	crate.data.materials.append(crate_material())
	add_plane('sheet', 2.5, (0.05, -0.1, 0.006), sheet_material())
	add_plane('floor', 60, (0, 0, 0), floor_material())
	add_lights()
	add_camera()
	yield
	render('banner_render')


# ------------------------------------------------------------------ scene

def linear(color):
	return tuple(Color([value / 255 for value in color]).from_srgb_to_scene_linear())


def add_plane(name, size, location, material):
	bpy.ops.mesh.primitive_plane_add(size=size, location=location)
	bpy.context.object.name = name
	bpy.context.object.data.materials.append(material)


def add_lights():
	for location, size, power, color in LIGHTS:
		light = bpy.data.lights.new('light', 'AREA')
		light.size, light.energy, light.color = size, power, linear(color)
		obj = bpy.data.objects.new('light', light)
		obj.location = location
		obj.rotation_euler = (Vector((0, 0, 0.7)) - obj.location).to_track_quat('-Z', 'Y').to_euler()
		bpy.context.scene.collection.objects.link(obj)
	background = bpy.context.scene.world.node_tree.nodes['Background']
	background.inputs['Color'].default_value = (*linear((48, 50, 60)), 1)
	background.inputs['Strength'].default_value = 0.8


def add_camera():
	"""The crate is on the right, so that the title fits on the left"""
	camera = bpy.data.cameras.new('camera')
	camera.lens = 58.5
	camera.shift_x, camera.shift_y = -0.2, -0.014
	obj = bpy.data.objects.new('camera', camera)
	rotation = look(27, 27)
	obj.rotation_euler = rotation.to_euler()
	obj.location = Vector((0, -0.1, 0.56)) + rotation @ Vector((0, 0, 9))
	bpy.context.scene.collection.objects.link(obj)
	bpy.context.scene.camera = obj


def render(name):
	scene = bpy.context.scene
	scene.render.engine = 'CYCLES'
	scene.cycles.device = 'GPU' if use_gpu() else 'CPU'
	scene.cycles.samples = 256
	scene.cycles.use_denoising = True
	scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
	scene.render.resolution_percentage = 100
	scene.view_settings.view_transform = 'Standard'  # Keeps the colors of the maps
	scene.render.image_settings.file_format = 'PNG'
	scene.render.filepath = os.path.join(session.raw_folder, name + '.png')
	say(name, scene.cycles.device, bpy.ops.render.render(write_still=True))


def use_gpu():
	preferences = bpy.context.preferences.addons['cycles'].preferences
	for kind in ('OPTIX', 'CUDA', 'HIP', 'ONEAPI', 'METAL'):
		try:
			preferences.compute_device_type = kind
		except TypeError:  # Not on this system
			continue
		preferences.refresh_devices()
		devices = [device for device in preferences.devices if device.type == kind]
		if devices:
			for device in preferences.devices:
				device.use = device in devices
			return True
	return False


# ------------------------------------------------------------------ materials

def load(name, color_space='sRGB'):
	image = bpy.data.images.load(os.path.join(session.raw_folder, name + '.png'), check_existing=True)
	image.colorspace_settings.name = color_space
	return image


def pixels(name):
	image = load(name, 'Non-Color')
	values = np.empty(len(image.pixels), np.float32)
	image.pixels.foreach_get(values)
	return values.reshape(image.size[1], image.size[0], -1)[..., :3]


def new_image(name, values, is_data=False):
	height, width = values.shape[:2]
	image = bpy.data.images.new(name, width, height, is_data=is_data)
	rgba = np.ones((height, width, 4), np.float32)
	rgba[..., :3] = values
	image.pixels.foreach_set(rgba.ravel())
	image.pack()
	return image


def paint_images():
	"""Color, roughness, and metallic for each part, with dark corners and worn edges"""
	ids, ao, curvature = pixels('crate_id_material'), pixels('crate_ao')[..., :1], pixels('crate_curvature')[..., :1]
	distances = [np.abs(ids - np.array(color) / 255).sum(axis=-1) for color in PARTS.values()]
	part = np.argmin(distances, axis=0)
	color, roughness, metallic = [
		np.array([np.atleast_1d(PAINT[name][k]) for name in PARTS], np.float32)[part] for k in range(3)]
	wear = np.clip((curvature - 0.5) * 9 - 0.25, 0, 1)
	color = color / 255 * (0.35 + 0.65 * ao ** 2)
	return (
		new_image('color', color * (1 - wear) + np.array((0.78, 0.76, 0.72)) * wear),
		new_image('roughness', roughness * (1 - wear) + 0.3 * wear, is_data=True),
		new_image('metallic', np.minimum(metallic + wear, 1), is_data=True))


class Nodes:
	"""Short ways to add nodes to a new material"""

	def __init__(self, name):
		self.material = bpy.data.materials.new(name)
		self.material.use_nodes = True
		self.tree = self.material.node_tree
		self.tree.nodes.clear()

	def add(self, kind, *inputs, output=0, **settings):
		"""Add a node and return one of its outputs. The inputs are values or outputs, in order or in a dictionary with names."""
		node = self.tree.nodes.new(kind)
		for name, value in settings.items():
			setattr(node, name, value)
		named = inputs[0] if inputs and isinstance(inputs[0], dict) else dict(enumerate(inputs))
		for key, value in named.items():
			if isinstance(value, bpy.types.NodeSocket):
				self.tree.links.new(value, node.inputs[key])
			else:
				node.inputs[key].default_value = value
		return node.outputs[output] if node.outputs else None

	def image(self, image):
		return self.add('ShaderNodeTexImage', image=image)

	def math(self, operation, *inputs):
		return self.add('ShaderNodeMath', *inputs, operation=operation)

	def glowing(self, color, strength, roughness):
		"""Shows a map with nearly its own colors, but still with some light and shadow"""
		return self.add('ShaderNodeBsdfPrincipled', {
			'Base Color': color, 'Emission Color': color, 'Emission Strength': strength, 'Roughness': roughness})

	def finish(self, shader):
		self.add('ShaderNodeOutputMaterial', shader)
		return self.material


def crate_material():
	nodes = Nodes('crate')
	color, roughness, metallic = map(nodes.image, paint_images())
	normal = nodes.image(load('crate_normal_tangent', 'Non-Color'))
	shader = nodes.add('ShaderNodeBsdfPrincipled', {
		'Base Color': color, 'Roughness': roughness, 'Metallic': metallic,
		'Normal': nodes.add('ShaderNodeNormalMap', {'Color': normal})})

	position = nodes.add(
		'ShaderNodeVectorMath', nodes.add('ShaderNodeTexCoord', output='Object'), SLICE_DIRECTION,
		operation='DOT_PRODUCT', output='Value')

	maps = (
		nodes.add('ShaderNodeGamma', normal, 2.2),  # Looks like the image, but the crate also uses it as data
		nodes.image(load('crate_id_material')),
		nodes.image(load('crate_checker')))
	for cut, image in zip(CUTS, maps):
		shader = nodes.add('ShaderNodeMixShader', nodes.math('GREATER_THAN', position, cut), shader, nodes.glowing(image, 0.45, 0.55))
	line = nodes.add('ShaderNodeEmission', (1, 0.93, 0.85, 1), 1.6)
	for cut in CUTS:
		distance = nodes.math('ABSOLUTE', nodes.math('SUBTRACT', position, cut))
		shader = nodes.add('ShaderNodeMixShader', nodes.math('LESS_THAN', distance, 0.008), shader, line)
	return nodes.finish(shader)


def sheet_material():
	nodes = Nodes('sheet')
	return nodes.finish(nodes.glowing(nodes.image(load('crate_sheet')), 0.4, 0.35))


def floor_material():
	nodes = Nodes('floor')
	return nodes.finish(nodes.add('ShaderNodeBsdfPrincipled', {'Base Color': (*linear((38, 39, 45)), 1), 'Roughness': 0.5}))
