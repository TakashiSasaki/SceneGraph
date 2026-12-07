"""Blender background renderer for six procedural diagnostic scenes.

Run: blender -b -t 4 --python experiments/001/generate_3d.py
Objects are deliberately simplified geometric proxies, not photorealistic assets.
"""
import bpy, json, math, hashlib
from pathlib import Path
from mathutils import Vector

root=Path(bpy.path.abspath('//')) if bpy.data.filepath else Path.cwd()
dest=root/'experiments/001/images/synthetic3d';dest.mkdir(parents=True,exist_ok=True)
def cube(name,loc,scale,color):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=name;o.dimensions=scale
    mat=bpy.data.materials.new(name+'_material');mat.diffuse_color=(*color,1);o.data.materials.append(mat);o.color=(*color,1)
    return o
def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene;scene.render.engine='BLENDER_WORKBENCH';scene.display.shading.light='STUDIO';scene.display.shading.color_type='MATERIAL';scene.display.shading.show_shadows=True
    scene.render.resolution_x=960;scene.render.resolution_y=640;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG';scene.world=bpy.data.worlds.new('World');scene.world.color=(0.65,0.65,0.65)
    bpy.ops.object.camera_add(location=(6,-8,7));cam=bpy.context.object;cam.name='Camera';cam.rotation_euler=(Vector((0,0,0.4))-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO';cam.data.ortho_scale=8.5;scene.camera=cam
    return scene
manifest=[]
for kind in ('obstacle','drawer','cargo'):
    for variant in (0,1):
        scene=setup();scene_name=f'{kind}_{variant+1}'
        if kind=='obstacle':
            cube('floor',(0,0,-.12),(7,7,.2),(.65,.65,.65));cube('shelf_left',(-2.5,0,1),(1,4,2),(.32,.4,.5));cube('shelf_right',(2.5,0,1),(1,4,2),(.32,.4,.5))
            cube('box',(1.25 if variant==0 else 0,0,.4),(.8,.8,.8),(.75,.38,.1))
        elif kind=='drawer':
            cube('drawer_base',(0,0,0),(5,3,.25),(.45,.3,.18));cube('drawer_left',(-2.4,0,.4),(.2,3,.8),(.6,.42,.26));cube('drawer_right',(2.4,0,.4),(.2,3,.8),(.6,.42,.26));cube('divider',(0,0,.35),(.12,3,.7),(.7,.53,.32))
            cube('tool_proxy',(-1.1 if variant==0 else -.05,0,.45),(1.4,.24,.18),(.75,.15,.1));cube('part_proxy',(1.1,.3,.35),(.5,.5,.5),(.35,.45,.6))
        else:
            cube('cargo_floor',(0,0,-.1),(5,5,.2),(.45,.45,.45));cube('cargo_back',(0,2.5,1.5),(5,.2,3),(.55,.55,.6));cube('cargo_left',(-2.5,0,1.5),(.2,5,3),(.55,.55,.6))
            cube('rear_box',(0,.9,.6),(1.2,1.2,1.2),(.72,.5,.22));cube('front_box',(0 if variant==0 else 1.3,-.8,.7),(1.4,1.4,1.4),(.6,.34,.12))
        path=dest/(scene_name+'.blend');bpy.ops.wm.save_as_mainfile(filepath=str(path))
        scene.render.filepath=str(dest/(scene_name+'.png'));bpy.ops.render.render(write_still=True)
        png=dest/(scene_name+'.png')
        manifest.append({'id':scene_name,'pair_id':kind,'variant':variant,'image':png.name,'sha256':hashlib.sha256(png.read_bytes()).hexdigest(),'blend':path.name,'blend_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'blender_version':bpy.app.version_string,'render_engine':'BLENDER_WORKBENCH','unit':'Blender units','camera':'orthographic; scene blend file is authoritative','ground_truth':'not annotated','limitations':'simplified geometric proxies; no depth or visible bbox truth supplied'})
(dest/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
