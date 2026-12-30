import bpy

from .. import settings
from ..settings import tt_settings
from ..utilities import utilities_bake as ub
from ..utilities import utilities_cage
from ..utilities import utilities_ui


class op(bpy.types.Operator):
	bl_idname = "uv.textools_bake_cage_extrusion"
	bl_label = "Auto Cage Extrusion"
	bl_description = ("Set Cage Extrusion to the smallest value with which nothing of the high poly sticks out of the cage, "
		"for all the selected bake sets")
	bl_options = {'REGISTER', 'UNDO'}

	@classmethod
	def poll(cls, context):
		if any(bset.objects_low and bset.objects_high and not bset.objects_cage for bset in settings.sets):
			return True
		cls.poll_message_set("Select a low poly and a high poly. Cage objects aren't extruded")
		return False


	def execute(self, context):
		sets = [bset for bset in ub.validate_sets() if bset.objects_low and bset.objects_high and not bset.objects_cage]
		if not sets:
			self.report({'ERROR_INVALID_INPUT'}, "Select a low poly and a high poly")
			return {'CANCELLED'}
		tt_settings().bake_cage_extrusion = max(utilities_cage.get_extrusion(utilities_cage.get_check(bset)) for bset in sets)
		utilities_ui.redraw('IMAGE_EDITOR', 'VIEW_3D')

		# Problems that no extrusion solves
		warnings = [text for _, _, text in utilities_cage.get_warnings(sets)]
		self.report({'WARNING' if warnings else 'INFO'}, ". ".join((f"Cage Extrusion: {tt_settings().bake_cage_extrusion:.3g}", *warnings)))
		return {'FINISHED'}
