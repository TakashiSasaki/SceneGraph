"""Read only the public WISDOM-Real training layouts. Never use official test photos."""
import argparse
import subprocess
import io

from source import (BASE,HERE,ROOT,need,store,lines,sha,digest,obtain,Image,np,rect,obj,overlap,publish)

SITE = "https://sites.google.com/view/wisdom-dataset/dataset_links"
SHARE = "https://drive.usercontent.google.com/download?id={}&export=download&confirm=t"
ARCHIVE = BASE/"wisdom-real.rar"
ORIGIN = {
    "wisdom-real.rar":dict(file_id="1-llS4fyJ2WIHx06_VdHd6uyyN6n02CHJ",size=582264228,
                          sha256="70e76b6a5f2f83ac2c2128b021e8784cc9dc55353719ee6e0f04228d14b3efd5"),
    "README.txt":dict(file_id="1_BXTk7tgINMlDu_t96_PV7yFffqL-S9I",size=2170,
                      sha256="819ffc0ed02f6b3147fa2f8ef61101c982923bd7a34df641d53d6014326eaa1a")
}
VIEWS = ("high-res","low-res")


def read_member(name):
    need(name.startswith("wisdom-real/") and ".." not in name and "*" not in name,"archive member")
    return subprocess.check_output(["tar.exe","-xOf",str(ARCHIVE),name])


def split(view):
    result = {}
    for key in ("train","test"):
        raw = read_member(f"wisdom-real/{view}/{key}_indices.npy")
        indices = np.load(io.BytesIO(raw),allow_pickle=False)
        need(indices.ndim==1 and indices.dtype.kind in ("u","i"),"index format")
        result[key] = dict(sha256=digest(raw),ids=indices.tolist())
    a,b = result["train"]["ids"],result["test"]["ids"]
    need(len(a)==100 and len(b)==300 and sorted(a+b)==list(range(400)),"official split")
    return result


def instances(raw):
    with Image.open(io.BytesIO(raw)) as image:
        need(image.mode=="L" and image.format=="PNG","unexpected mask")
        pixel = np.array(image)
    labels = np.unique(pixel)
    need(labels[0]==0 and labels[-1]<255,"unexpected background value")
    h,w = pixel.shape
    objects = []
    for item in labels[1:]:
        mask = pixel==item
        objects.append(obj("i"+str(item),rect(mask),w,h,value=int(item),pixels=int(mask.sum())))
    need(len(objects)>0 and sum(x["pixels"] for x in objects)==np.count_nonzero(pixel),"mask coverage")
    return w,h,objects


def select(rows):
    """Four by density, four by overlap, then four sparse controls. Never look at responses."""
    selected = {}
    for tag,sorter in [
        ("most_instances",lambda r:(-r["min_count"],-r["pairs"],r["index"])),
        ("overlap",lambda r:(-r["pairs"],-r["max_iou"],-r["min_count"],r["index"])),
        ("fewest",lambda r:(r["max_count"],r["pairs"],r["max_iou"],r["index"]))]:
        candidates = sorted([r for r in rows if r["index"] not in selected],key=sorter)
        for row in candidates[:4]:
            selected[row["index"]] = tag
    need(len(selected)==12,"insufficient training layouts")
    return selected


def main(save,download):
    for name,ticket in ORIGIN.items():
        obtain(BASE/name,SHARE.format(ticket["file_id"]),ticket["size"],ticket["sha256"],download)
    indices = {v:split(v) for v in VIEWS}
    train = indices[VIEWS[0]]["train"]["ids"]
    need(train==indices[VIEWS[1]]["train"]["ids"],"different camera indices")
    masks = {}
    pool = []
    for index in train:
        views,counts = {},[]
        for view in VIEWS:
            name = f"wisdom-real/{view}/modal_segmasks/image_{index:06}.png"
            raw = read_member(name)
            w,h,items = instances(raw)
            masks[index,view] = name,raw,w,h,items
            counts.append(len(items))
            views[view] = dict(n=len(items),mask_sha256=digest(raw),**overlap(items))
        pool.append(dict(index=index,min_count=min(counts),max_count=max(counts),views=views,
                         pairs=sum(v["pairs_10"] for v in views.values()),max_iou=max(v["max_iou"] for v in views.values())))
    selected = select(pool)
    examples = []
    for index,tag in selected.items():
        for view in VIEWS:
            name,mask,w,h,items = masks[index,view]
            image = name.replace("/modal_segmasks/","/color_ims/")
            raw = read_member(image)
            mask_path = BASE/"annotations/wisdom"/(digest(mask)+".png")
            store(mask_path,mask,save)
            examples.append((raw,"png",dict(width=w,height=h,objects=items,scene=index,view=view,selection=tag,
                source_image=image,source_mask=name,mask_sha256=digest(mask),mask=mask_path.relative_to(ROOT).as_posix())))
    print("selected",[(i,tag,len(masks[i,VIEWS[0]][4]),len(masks[i,VIEWS[1]][4])) for i,tag in selected.items()])
    store(HERE/"reference/wisdom-selection.jsonl",lines(pool),save)
    split_pins = {v:{k:t["sha256"] for k,t in s.items()} for v,s in indices.items()}
    publish("wisdom",examples,dict(name="UC Berkeley WISDOM-Real",landing=SITE,license="CC BY 4.0",
            distribution=ORIGIN,split="train",selection_sha256=digest(lines(pool)),split_sha256=split_pins,
            layout_count=len(selected),labels=False,cross_view_instance_mapping=False),save)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--download",action="store_true")
    p.add_argument("--save",action="store_true")
    a = p.parse_args()
    main(a.save,a.download)
