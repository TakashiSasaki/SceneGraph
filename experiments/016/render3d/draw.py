"""Blender in background mode, synthetic geometry only, Cycles CPU. Run via generate.py."""
import bpy
import json
import sys
from pathlib import Path
from mathutils import Vector
from math import radians, pi


def color(code):
    return tuple((int(code[i:i+2],16)/255)**2.2 for i in (0,2,4))+(1.,)


def draw(spec,target):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.render.engine="CYCLES"
    s.cycles.device="CPU"
    s.cycles.samples=spec["samples"]
    s.cycles.use_denoising=True
    s.cycles.denoiser="OPENIMAGEDENOISE"
    s.cycles.denoising_use_gpu=False
    s.cycles.max_bounces=3
    s.cycles.seed=spec["seed"]
    s.render.resolution_percentage=100
    s.render.resolution_x,s.render.resolution_y=spec["size"]
    s.render.threads_mode="FIXED"
    s.render.threads=4
    s.view_layers[0].use_pass_object_index=True
    s.world=bpy.data.worlds.new("ambient")
    s.world.color=(.43,.47,.53)
    s.view_settings.view_transform="AgX"
    mats={}
    for j,pr in enumerate(spec["parts"]):
        k,idx,loc,dims,col,rot=pr[:6]
        if k=="text":
            bpy.ops.object.text_add(location=loc,rotation=[radians(x) for x in rot])
            obj=bpy.context.object
            obj.data.body=pr[6]
            obj.data.align_x="CENTER"
            obj.data.align_y="CENTER"
            obj.data.size=dims[0]
            obj.data.extrude=.001
        else:
            if k=="cuboid":
                bpy.ops.mesh.primitive_cube_add(size=1.,location=loc)
            elif k=="cylinder":
                bpy.ops.mesh.primitive_cylinder_add(vertices=36,radius=.5,depth=1.,location=loc)
            elif k=="ring":
                bpy.ops.mesh.primitive_torus_add(major_radius=.4,minor_radius=.10,location=loc)
            else:
                raise ValueError(k)
            obj=bpy.context.object
            obj.dimensions=dims
            bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
            obj.rotation_euler=[radians(x) for x in rot]
            if k!="ring":
                mod=obj.modifiers.new("Rounded edges","BEVEL")
                mod.width=min(.023,min(dims)*.1)
                mod.segments=3
        obj.name=f"m{idx}_p{j}"
        obj.pass_index=idx
        if col not in mats:
            mat=bpy.data.materials.new(col)
            mat.diffuse_color=color(col)
            mat.roughness=.48
            mat.metallic=.14 if col in ("babec9","68717c") else 0.
            bsdf=mat.node_tree.nodes.get("Principled BSDF")
            bsdf.inputs["Base Color"].default_value=color(col)
            bsdf.inputs["Roughness"].default_value=mat.roughness
            bsdf.inputs["Metallic"].default_value=mat.metallic
            mats[col]=mat
        obj.data.materials.append(mats[col])
    pos,focus,lens=spec["camera"]
    bpy.ops.object.camera_add(location=pos)
    c=bpy.context.object
    s.camera=c
    c.data.lens=lens
    c.rotation_euler=(Vector(focus)-c.location).to_track_quat("-Z","Y").to_euler()
    for point,power,width in spec["lights"]:
        bpy.ops.object.light_add(type="AREA",location=point)
        lamp=bpy.context.object
        lamp.rotation_euler=(Vector((0,0,1))-lamp.location).to_track_quat("-Z","Y").to_euler()
        lamp.data.energy=power
        lamp.data.shape="DISK"
        lamp.data.size=width
    s.render.image_settings.media_type="MULTI_LAYER_IMAGE"
    s.render.image_settings.file_format="OPEN_EXR_MULTILAYER"
    s.render.image_settings.color_depth="32"
    s.render.image_settings.exr_codec="ZIP"
    s.render.filepath=str(target.with_suffix(".exr"))
    bpy.ops.render.render(write_still=True)
    s.render.image_settings.media_type="IMAGE"
    s.render.image_settings.file_format="PNG"
    s.render.image_settings.color_mode="RGB"
    s.render.image_settings.color_depth="8"
    bpy.data.images["Render Result"].save_render(str(target.with_suffix(".png")),scene=s)


if __name__=="__main__":
    for f in sys.argv[sys.argv.index("--")+1:]:
        task=Path(f).resolve(strict=True)
        draw(json.loads(task.read_bytes()),task)
        print("READY",task,flush=True)
