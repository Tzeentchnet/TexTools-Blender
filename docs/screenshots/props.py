"""The objects in the screenshots. They are all made here, so there are no assets with other licenses in the images."""
import bmesh
import bpy
import math
from mathutils import Matrix, Vector

CRATE_SIZE = Vector((1.5, 1, 1))


# ------------------------------------------------------------------ helpers

def add_object(name, bm, location=(0, 0, 0)):
	mesh = bpy.data.meshes.new(name)
	bm.normal_update()
	bm.to_mesh(mesh)
	bm.free()
	obj = bpy.data.objects.new(name, mesh)
	obj.location = location
	bpy.context.scene.collection.objects.link(obj)
	return obj


def activate(obj):
	bpy.ops.object.select_all(action='DESELECT')
	obj.select_set(True)
	bpy.context.view_layer.objects.active = obj


def smart_project(obj, margin, angle=66):
	activate(obj)
	bpy.ops.object.mode_set(mode='EDIT')
	bpy.ops.mesh.select_all(action='SELECT')
	bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin)
	bpy.ops.object.mode_set(mode='OBJECT')


def shade_by_angle(obj, angle):
	activate(obj)
	bpy.ops.object.shade_smooth_by_angle(angle=math.radians(angle))


def add_bevel_modifier(obj, width, segments):
	modifier = obj.modifiers.new('Bevel', 'BEVEL')
	modifier.width = width
	modifier.segments = segments
	modifier.limit_method = 'ANGLE'
	modifier.angle_limit = math.radians(30)


def add_box(bm, size, location=(0, 0, 0)):
	bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation(location) @ Matrix.Diagonal((*size, 1)))


def add_cylinder(bm, radius, depth, location, axis='Z', segments=16):
	rotation = {
		'X': Matrix.Rotation(math.pi / 2, 4, 'Y'),
		'Y': Matrix.Rotation(math.pi / 2, 4, 'X'),
		'Z': Matrix(),
	}[axis]
	bmesh.ops.create_cone(
		bm, cap_ends=True, segments=segments, radius1=radius, radius2=radius, depth=depth,
		matrix=Matrix.Translation(location) @ rotation)


def ring(bm, radius, z, segments):
	angles = [2 * math.pi * i / segments for i in range(segments)]
	return [bm.verts.new((radius * math.cos(a), radius * math.sin(a), z)) for a in angles]


def add_lathe(bm, profile, segments):
	"""Turn a profile of (radius, height) around the Z axis. A radius of 0 closes it."""
	rings = [ring(bm, radius, z, segments) if radius else [bm.verts.new((0, 0, z))] for radius, z in profile]
	for lower, upper in zip(rings, rings[1:]):
		for i in range(segments):
			j = (i + 1) % segments
			corners = [lower[i % len(lower)], lower[j % len(lower)], upper[j % len(upper)], upper[i % len(upper)]]
			bm.faces.new(list(dict.fromkeys(corners)))
	bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])


# ------------------------------------------------------------------ crate and barrel, for baking

def crate_low(name='crate_low'):
	bm = bmesh.new()
	add_box(bm, CRATE_SIZE)
	bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.07, segments=1, affect='EDGES')
	obj = add_object(name, bm)
	smart_project(obj, 0.015)
	shade_by_angle(obj, 60)
	return obj


def crate_high(name='crate_high'):
	bm = bmesh.new()
	add_box(bm, CRATE_SIZE)
	bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.07, segments=1, affect='EDGES')

	# A frame and a raised panel on each side
	sides = [face for face in bm.faces if face.calc_area() > 0.5]
	for thickness, depth in ((0.09, 0), (0.03, -0.045), (0.1, 0), (0.025, 0.035)):
		bmesh.ops.inset_individual(bm, faces=sides, thickness=thickness, depth=depth)
	for side in sides:
		add_ribs(bm, side)
		add_screws(bm, side)

	obj = add_object(name, bm)
	add_bevel_modifier(obj, 0.012, 3)
	shade_by_angle(obj, 50)
	return obj


def add_ribs(bm, side):
	"""Three ribs across the longest direction of a side"""
	normal = side.normal.copy()
	center = side.calc_center_median()
	longest = max((loop.edge.verts[1].co - loop.edge.verts[0].co for loop in side.loops), key=lambda v: v.length)
	length = longest.length
	width = min(edge.calc_length() for edge in side.edges)
	tangent = longest.normalized()
	for k in (-1, 0, 1):
		matrix = Matrix((tangent, normal.cross(tangent), normal)).transposed().to_4x4()
		matrix.translation = center + tangent * k * length * 0.27
		bmesh.ops.create_cube(bm, size=1, matrix=matrix @ Matrix.Diagonal((length * 0.09, width * 0.7, 0.05, 1)))


def add_screws(bm, side):
	"""One screw in each corner of a side"""
	normal = side.normal.copy()
	half = CRATE_SIZE / 2
	axis = max(range(3), key=lambda i: abs(normal[i]))
	first, second = [i for i in range(3) if i != axis]
	for a in (-1, 1):
		for b in (-1, 1):
			location = Vector()
			location[axis] = normal[axis] * (half[axis] + 0.004)
			location[first] = a * (half[first] - 0.118)
			location[second] = b * (half[second] - 0.118)
			add_cylinder(bm, 0.024, 0.03, location, 'XYZ'[axis], 14)


def barrel_low(name='barrel_low', location=(0, 0, 0)):
	bm = bmesh.new()
	add_lathe(bm, [(0, -0.6), (0.36, -0.6), (0.42, -0.54), (0.42, 0.54), (0.36, 0.6), (0, 0.6)], 16)
	obj = add_object(name, bm, location)

	# Seams around the caps and along the back
	for edge in obj.data.edges:
		a, b = (obj.data.vertices[i].co for i in edge.vertices)
		around_cap = abs(abs(a.z) - 0.54) < 0.001 and abs(a.z - b.z) < 0.001
		along_side = abs(a.y) < 0.001 and abs(b.y) < 0.001 and a.x > 0.3 and b.x > 0.3
		edge.use_seam = around_cap or along_side
	activate(obj)
	bpy.ops.object.mode_set(mode='EDIT')
	bpy.ops.mesh.select_all(action='SELECT')
	bpy.ops.uv.unwrap(method='ANGLE_BASED', margin=0.02)
	bpy.ops.uv.pack_islands(margin=0.02, rotate=True)
	bpy.ops.object.mode_set(mode='OBJECT')
	shade_by_angle(obj, 50)
	return obj


def barrel_high(name='barrel_high', location=(0, 0, 0)):
	bottom = [(0, -0.57), (0.33, -0.57), (0.35, -0.6), (0.39, -0.6), (0.42, -0.57), (0.42, -0.42), (0.4, -0.4)]
	hoop = [(0.4, -0.24), (0.43, -0.21), (0.43, -0.17), (0.4, -0.14)]
	half = bottom + hoop
	bm = bmesh.new()
	add_lathe(bm, half + [(radius, -z) for radius, z in reversed(half)], 64)
	add_cylinder(bm, 0.07, 0.05, (0.18, 0, 0.575), segments=24)
	add_cylinder(bm, 0.035, 0.05, (-0.2, 0, 0.575), segments=24)
	obj = add_object(name, bm, location)
	add_bevel_modifier(obj, 0.01, 2)
	shade_by_angle(obj, 40)
	return obj


# ------------------------------------------------------------------ other props

def chest(name='crate'):
	"""One object made of separate parts: a body, corner posts, feet, a lid, handles, and a lock"""
	bm = bmesh.new()
	add_box(bm, (1.4, 0.9, 0.72))
	for x in (-0.68, 0.68):
		for y in (-0.43, 0.43):
			add_box(bm, (0.16, 0.16, 0.8), (x, y, 0))
			add_cylinder(bm, 0.07, 0.1, (x, y, -0.44))
	add_box(bm, (1.56, 1.06, 0.1), (0, 0, 0.45))
	add_box(bm, (0.7, 0.5, 0.06), (0, 0, 0.53))
	for x in (-0.78, 0.78):
		add_box(bm, (0.06, 0.4, 0.07), (x, 0, 0.1))
	add_box(bm, (0.2, 0.06, 0.22), (0, -0.48, 0.22))
	bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.012, segments=2, affect='EDGES')
	obj = add_object(name, bm)
	smart_project(obj, 0.008)
	shade_by_angle(obj, 35)
	return obj


def pipe(name='pipe', segments=8, length=14):
	"""A half circle, open at both ends"""
	bm = bmesh.new()
	rings = []
	for k in range(length + 1):
		angle = math.pi * k / length
		outward = Vector((-math.cos(angle), 0, math.sin(angle)))
		circle = [2 * math.pi * i / segments for i in range(segments)]
		rings.append([
			bm.verts.new(outward * 0.9 + (outward * math.cos(a) + Vector((0, 1, 0)) * math.sin(a)) * 0.24)
			for a in circle])
	for a, b in zip(rings, rings[1:]):
		for i in range(segments):
			j = (i + 1) % segments
			bm.faces.new((a[i], a[j], b[j], b[i]))
	bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
	obj = add_object(name, bm)
	smart_project(obj, 0.02)
	return obj


def stairs(name='stairs', steps=4):
	outline = [(0, 0)]
	for i in range(steps):
		outline += [(i * 0.35, (i + 1) * 0.25), ((i + 1) * 0.35, (i + 1) * 0.25)]
	outline.append((steps * 0.35, 0))
	bm = bmesh.new()
	front = [bm.verts.new((x, -0.5, z)) for x, z in outline]
	back = [bm.verts.new((x, 0.5, z)) for x, z in outline]
	bm.faces.new(front)
	bm.faces.new(reversed(back))
	for i in range(len(outline)):
		j = (i + 1) % len(outline)
		bm.faces.new((front[i], back[i], back[j], front[j]))
	bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
	obj = add_object(name, bm)
	smart_project(obj, 0.03, 30)
	return obj


def vase(name='vase', segments=32):
	"""A single rectangular UV island, with one seam from top to bottom"""
	profile = [(0.42, 0), (0.62, 0.2), (0.72, 0.5), (0.68, 0.85), (0.5, 1.15), (0.36, 1.35), (0.34, 1.5), (0.44, 1.65)]
	lengths = [0]
	for a, b in zip(profile, profile[1:]):
		lengths.append(lengths[-1] + math.dist(a, b))
	bm = bmesh.new()
	layer = bm.loops.layers.uv.new('UVMap')
	rings = [ring(bm, radius, z, segments) for radius, z in profile]
	for j in range(len(profile) - 1):
		for i in range(segments):
			corners = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
			face = bm.faces.new([rings[y][x % segments] for x, y in corners])
			for loop, (x, y) in zip(face.loops, corners):
				loop[layer].uv = (x / segments, lengths[y] / 3.7)
	obj = add_object(name, bm)
	obj.data.shade_smooth()
	return obj


# ------------------------------------------------------------------ flat grids, for the UV tools

def grids(name, *parts, gap=1.3):
	"""One object with an island for each part: (columns, rows, UV function[, position function]).

	The functions get the place in the grid, from 0 to 1 in both directions.
	"""
	verts, faces, uvs = [], [], []
	for k, (columns, rows, uv, *rest) in enumerate(parts):
		position = rest[0] if rest else lambda u, v: (k * gap + u, 0, v)
		first = len(verts)
		for y in range(rows + 1):
			for x in range(columns + 1):
				verts.append(position(x / columns, y / rows))
		for y in range(rows):
			for x in range(columns):
				corners = ((x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1))
				faces.append([first + cy * (columns + 1) + cx for cx, cy in corners])
				uvs += [uv(cx / columns, cy / rows) for cx, cy in corners]
	mesh = bpy.data.meshes.new(name)
	mesh.from_pydata(verts, [], faces)
	layer = mesh.uv_layers.new(name='UVMap')
	for item, uv in zip(layer.uv, uvs):
		item.vector = uv
	obj = bpy.data.objects.new(name, mesh)
	bpy.context.scene.collection.objects.link(obj)
	return obj


def rectangle(center_u, center_v, width, height, angle=0, taper=0):
	"""UV function of a rectangle that is turned by an angle. taper makes its right end narrower."""
	cos, sin = math.cos(math.radians(angle)), math.sin(math.radians(angle))

	def uv(u, v):
		x = (u - 0.5) * width
		y = (v - 0.5) * height * (1 - taper * u)
		return center_u + x * cos - y * sin, center_v + x * sin + y * cos
	return uv
