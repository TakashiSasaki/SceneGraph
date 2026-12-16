"""Build same-camera object-index passes in a separate factory-startup Blender process."""
import bpy
import json
from pathlib import Path
import sys

EXP=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(EXP/"render3d"))
from draw import draw


def main(spec_path,dest,limit):
    spec=json.loads(spec_path.read_bytes())
    parts=spec["parts"]
    groups={n["index"] for n in spec["inventory"]}
    if {p[1] for p in parts}-{0} != groups:
        raise ValueError("unbound geometry")
    owner={k:p[1] for k,p in enumerate(parts,1)}
    # A different pass index per mesh also identifies the pixels of each piece of text.
    for j,p in enumerate(parts,1):
        p[1]=j
    spec["samples"]=1
    draw(spec,dest/"scene")
    scene=bpy.context.scene
    scene.cycles.use_denoising=False
    scene.cycles.max_bounces=0
    scene.render.threads=2
    out=scene.render.image_settings
    out.media_type="MULTI_LAYER_IMAGE"
    out.file_format="OPEN_EXR_MULTILAYER"
    out.color_depth="32"
    out.exr_codec="ZIP"
    meshes=[o for o in scene.objects if o.type in ("MESH","FONT")]
    if sorted(o.pass_index for o in meshes)!=sorted(owner):
        raise ValueError("unbound pass index")
    for idx in sorted(groups):
        if limit and idx>limit:
            break
        for o in meshes:
            o.hide_render=owner[o.pass_index]!=idx
        scene.render.filepath=str(dest/f"solo{idx}.exr")
        bpy.ops.render.render(write_still=True)
        print("SOLO",idx,flush=True)


if __name__=="__main__":
    path,dest,limit=sys.argv[sys.argv.index("--")+1:]
    main(Path(path).resolve(strict=True),Path(dest).resolve(strict=True),int(limit))
