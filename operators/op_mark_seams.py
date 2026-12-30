import bpy
import bmesh
import math

from ..utilities import utilities_uv



class op(bpy.types.Operator):
	bl_idname = "uv.textools_mark_seams"
	bl_label = "Mark Seams"
	bl_description = "Mark seams around the selected faces. If no faces are selected, or whole parts, mark them at the sharp edges"
	bl_options = {'REGISTER', 'UNDO'}

	source: bpy.props.EnumProperty(name="Edges", items=(
		('BORDER', "Around Selected Faces", "Edges between the selected faces and the other ones"),
		('SHARP', "Marked as Sharp", "Edges that are marked as sharp, among the selected ones if there are any"),
		('ANGLE', "By Angle", "Edges where the faces meet at an angle, among the selected ones if there are any")))
	angle: bpy.props.FloatProperty(
		name="Angle", description="Smallest angle between the directions of two faces", subtype='ANGLE',
		default=math.radians(30), min=math.radians(1), max=math.pi)
	mark_sharp: bpy.props.BoolProperty(name="Mark Sharp", description="Mark the edges as sharp too", default=False)

	@classmethod
	def poll(cls, context):
		if not bpy.context.active_object:
			return False
		if bpy.context.active_object.type != 'MESH':
			return False
		if bpy.context.active_object.mode != 'EDIT':
			return False
		return True

	def draw(self, context):
		layout = self.layout
		layout.use_property_split = True
		layout.prop(self, "source")
		if self.source == 'ANGLE':
			layout.prop(self, "angle")
		if self.source != 'SHARP':
			layout.prop(self, "mark_sharp")

	def execute(self, context):
		objects = [obj for obj in context.objects_in_mode_unique_data if obj.type == 'MESH']
		bmeshes = [bmesh.from_edit_mesh(obj.data) for obj in objects]

		if self.properties.is_property_set('source'):
			edges = get_edges(bmeshes, self.source, self.angle)
		else:
			# The first kind of edges that there is. By Angle comes last, for models without any marks.
			for source in ('BORDER', 'SHARP', 'ANGLE'):
				edges = get_edges(bmeshes, source, self.angle)
				if any(edges):
					break
			self.source = source

		for obj, obj_edges in zip(objects, edges):
			for edge in obj_edges:
				edge.seam = True
				if self.mark_sharp:
					edge.smooth = False
			if obj_edges:
				bmesh.update_edit_mesh(obj.data, loop_triangles=False, destructive=False)

		if any(edges) and context.scene.tool_settings.use_edge_path_live_unwrap:
			# Only Blender's operator starts Live Unwrap, and it needs the edges to be selected
			with utilities_uv.mesh_selection('EDGE', *objects):
				bpy.ops.mesh.select_all(action='DESELECT')
				for edge in (edge for obj_edges in edges for edge in obj_edges):
					edge.select_set(True)
				bpy.ops.mesh.mark_seam()

		count = sum(map(len, edges))
		name = self.properties.bl_rna.properties['source'].enum_items[self.source].name
		self.report({'INFO'}, f"Seams at {count} edges ({name})" if count else f"No edges found ({name})")
		return {'FINISHED'}	# Also without any edges, for the options to be available



def get_edges(bmeshes, source, angle):
	"""List of the edges in each mesh. Edges with a single face don't need a seam."""
	if source == 'BORDER':
		return [[edge for edge in bm.edges if is_border(edge)] for bm in bmeshes]

	has_selection = any(edge.select for bm in bmeshes for edge in bm.edges)
	is_sharp = (lambda edge: not edge.smooth) if source == 'SHARP' else (lambda edge: edge.calc_face_angle(0) > angle - 1e-4)
	return [
		[edge for edge in bm.edges
			if len(edge.link_faces) > 1 and not edge.hide and (edge.select or not has_selection) and is_sharp(edge)]
		for bm in bmeshes]


def is_border(edge):
	faces = [face.select for face in edge.link_faces if not face.hide]
	return any(faces) and not all(faces)
