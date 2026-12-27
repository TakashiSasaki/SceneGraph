"""Reviewed run and image directories outside the main 015 / 016 run trees."""
NESTED_FRAMES = "experiments/016/nested_media/.local/frames/"
NESTED_RUN = "experiments/016/nested_media/runs/nested-v1/"
NESTED_RECORD = (
    r"(?:(?:manifest|summary)\.json|(?:checks|artifacts|attempts|conditions|sources|gpu|model|"
    r"tasks|predictions)\.jsonl|recipe/recognition\.py|"
    r"servers/[QG]-[a-f0-9]{12}/(?:(?:start|stop|ready|props)\.json|server\.log)|"
    r"raw/([a-f0-9]{2})/\1[a-f0-9]{30}/(?:input\.json|output\.json|response\.bin|raw\.npz))"
)
FINAL_STILLS = ".local/recognition-full-016/runs/"
RECOGNITION = ".local/recognition-016/runs/"
RECOGNITION_FILES = (
    r"(?:box-(?:anchor|k2)-v1/trajectory\.json|"
    r"(?:scene-v1|storage-v1|household-common-v1|render-pilot-v1|render-v1|extra-views-v1|public-v1|"
    r"synthetic-(?:pilot|all)-v1|ego-pilot-v1|box-anchor-v1|box-k2-v1)/"
    r"(?:(?:manifest|sampling|summary)\.json|(?:checks|artifacts|attempts|conditions|sources|gpu|model|"
    r"tasks|predictions)\.jsonl|recipe/recognition\.py|"
    r"servers/[QG]-[a-f0-9]{12}/(?:(?:start|stop|ready|props)\.json|server\.log)|"
    r"raw/([a-f0-9]{2})/\1[a-f0-9]{30}/(?:input\.json|output\.json|response\.bin|raw\.npz))|"
    r"(?:box-requery-v2|i5-tum-q03-v1)/(?:(?:manifest|answer_status|summary)\.json|"
    r"(?:checks|artifacts|attempts|conditions|requests|before|gpu|model|tasks|answers)\.jsonl|"
    r"recipe/(?:bridge|detector|evaluate|frames|history|model_inputs|recognition|requery|"
    r"run_core|run_detector|sg_log|vision)\.py|"
    r"servers/[QG]-[a-f0-9]{12}/(?:(?:start|stop|ready|props)\.json|server\.log)|"
    r"raw/([a-f0-9]{2})/\2[a-f0-9]{30}/(?:input\.json|output\.json|response\.bin|raw\.npz))|"
    r"(?:household|render|tum)-repeat-v1/(?:(?:manifest|summary)\.json|"
    r"(?:checks|artifacts|attempts|conditions|sources|gpu|model|tasks|predictions)\.jsonl|"
    r"recipe/(?:detector|detector_extras|extended|recognition|run_core|run_detector|sg_log|vision)\.py|"
    r"servers/[QG]-[a-f0-9]{12}/(?:(?:start|stop|ready|props)\.json|server\.log)|"
    r"raw/([a-f0-9]{2})/\3[a-f0-9]{30}/(?:input\.json|output\.json|response\.bin))|"
    r"scene-v1/(?:frozen\.json|search/search-v1/(?:"
    r"(?:environment|tokens|index|manifest|complete|evaluation)\.json|(?:rankings|matches)\.jsonl|"
    r"(?:documents|e5_ja|e5_en)\.npy)))"
)

EXTRA = {
    "016-replications": """
        016/bin_counts/holdout/.local/runs/bin-wisdom-transfer-v1
        016/bin_counts/holdout/.local/runs/bin-wisdom-transfer-v2
        016/bin_counts/holdout/direct/.local/runs/bin-wisdom-direct-v1
        016/bin_media/graph_compare/.local/runs/bin-graphs-v1
        016/dense_eval/detector/.local/runs/dense-d-v1
        016/dense_eval/direct/.local/runs/dense-direct-v1
        016/objects_replica/record/.local/runs/objects-replica-v1
        016/objects_transfer/batches/.local/runs/groups-v1
        016/perception_eval/five/.local/runs/five-v1
    """.split(),
    "015-controls": """
        015/gold_cross/.local/runs/gold-cross-v1
        015/gold_schema/.local/runs/gold-schema-v1
        015/pair_roles/.local/runs/dev8-roles-v1
        015/pair_schema/.local/runs/dev8-schema-v1
        015/phrase_diagnosis/.local/runs/spatial-v1
    """.split(),
    "016-bin-video": """
        016/bin_media/.local/runs/bin-armbench-v1
        016/bin_media/.local/runs/bin-wisdom-v1
        016/i5_bridge/.local/runs/i5-tum-q03-v1
        016/k2_deadline/.local/runs/cut-ego-7115c084e3af-1-causal
        016/k2_deadline/.local/runs/cut-ego-7115c084e3af-1-control
        016/k2_deadline/.local/runs/cut-ego-7115c084e3af-3-causal
        016/k2_deadline/.local/runs/cut-ego-7115c084e3af-3-control
        016/k2_rank/.local/runs/box-v1
        016/k2_rank/.local/runs/causal-v1
        016/k2_rank/.local/runs/ego-v1
        016/k2_rank/.local/runs/prefix-v1
        016/k2_rank/.local/runs/tum-v1
        016/objects_transfer/.local/runs/objects-v1
        016/perception_eval/.local/runs/uniform-v1
        016/storage_media/.local/runs/storage-qa-v1
        016/storage_media/.local/runs/storage-qa-v2
        016/independent_media/scene_probe/runs/scene-v1
    """.split(),
    "016-still-storage": """
        016/still_storage/.local/runs/missing-v1
        016/still_storage/.local/runs/subject-v1
        016/still_storage/.local/runs/transfer-v1
    """.split(),
}

PROBES = ("chunks-v1", "probe-v1", "translation-rank-long-v1", "translation-rank-v1",
          "video-index-v1", "video-ocr-v1", "video-search-long-v1", "video-search-v1")
PROBE_ROOT = "016/independent_media/probe_eval/runs/"


def lookup_files(split):
    if split not in ("solo","mix"):
        raise ValueError("unknown household search")
    term = "solo" if split=="solo" else "combined"
    base = "experiments/016/.local/"
    for key in ("rankings.jsonl","complete.json","assessment.jsonl","ambiguity.jsonl"):
        yield base+f"household-search-{term}-v1/{key}"
    for group,files in (("filters",("predictions.jsonl.gz","seal.json","adjudication.jsonl.gz")),
                        ("global",("rankings.jsonl.gz","seal.json","assessment.jsonl.gz"))):
        for key in files:
            yield base+f"household-rank-{split}-v1-{group}/{key}"


LOOKUP_FILES = (*lookup_files("solo"),*lookup_files("mix"))


def render_views():
    """Exact supplementary RGB, mask and receipt names. EXR layers are not required for scoring."""
    for group in ("overhead-v1","second-pass-v1"):
        prefix = "experiments/016/.local/"+group+"/"
        for name in ("plan.json","receipts.jsonl","complete.json"):
            yield prefix+name
        for clip in ([16,17,18] if group=="overhead-v1" else [16,17,18,22,23,24]):
            indices = range(6,12) if group=="overhead-v1" else range(12,18) if clip<19 else [12,13,14,24,25,26]
            for i in indices:
                for suffix in (".json",".receipt.json",".png",".mask.png"):
                    yield prefix+f"r{clip}_{i:08d}"+suffix


RENDER_VIEWS = tuple(render_views())
REQUERY_CLIPS = (
    ".local/data/tum016/freiburg1_desk.avi",
    ".local/data/ego016/7115c084e3af17ba6cef28ed54e2f564.mp4",
)

CUT_RECHECK = ".local/deadline-repeats/trial261227/"
CUT_CONTROL = ("cut-ego-7115c084e3af-1-causal","cut-ego-7115c084e3af-1-control")
CUT_VERIFIED_FILES = (r"(?:comparison\.json|registry\.json|(?:groups|observations|ranks)\.jsonl\.gz|"
                      r"plan\.json\.gz|receipt\.json|vectors\.npz)")

DEADLINE_CODES = (
    "ego-3c98e43f3b38",
    "ego-548ffd5a1110",
    "ego-5bfeca930b5b",
    "ego-6f90e1a282fc",
    "ego-98db41049fc1",
    "ego-f050810aa8ba",
    "ego-f537360837b8",
    "freiburg1-desk",
    "freiburg1-desk2",
    "freiburg2-desk",
    "freiburg3-cabinet",
    "freiburg3-cabinet-validation",
    "freiburg3-long-office-household",
)
BOX_ENCODER = "experiments/016/k2_rank/.local/runs/box-vlm-v1/"
DEADLINE_ROOTS = tuple(
    f"experiments/016/k2_deadline/.local/runs/cut-{cid}-{cut}-{mode}/"
    for cid in DEADLINE_CODES for cut in (1,2,3,4)
    for mode in (("causal","control") if cut<4 else ("causal",))
)
DEADLINE_FILES = (
    r"(?:(?:tasks|attempts|artifacts|load)\.jsonl|(?:manifest|summary)\.json|"
    r"raw/([a-f0-9]{2})/\1[a-f0-9]{30}/(?:input\.json|output\.json|embeddings\.npy))"
)

# Additional K2 videos. The desk and the monitored box are already in REQUERY_CLIPS.
K2_CLIPS = (
    ".local/data/tum016/freiburg1_desk2.avi",
    ".local/data/tum016/freiburg2_desk.avi",
    ".local/data/tum016/freiburg3_long_office_household.avi",
    ".local/data/tum016/freiburg3_cabinet.avi",
    ".local/data/tum016/freiburg3_cabinet_validation.avi",
    ".local/data/ego016/98db41049fc13f0f1f68f19ad5b9c502.mp4",
    ".local/data/ego016/f537360837b8cb68e528b6eac9b1804e.mp4",
    ".local/data/ego016/3c98e43f3b38f898a5ac6ec16df825fb.mp4",
    ".local/data/ego016/548ffd5a11108baae44ee948f136f408.mp4",
    ".local/data/ego016/5bfeca930b5b26f4bb664ea95c86a5c7.mp4",
    ".local/data/ego016/f050810aa8ba6efe47d67e5d1eb0894d.mp4",
    ".local/data/ego016/6f90e1a282fc3ee85d437f3bb22f940c.mp4",
)
RGB_CLIPS = (*REQUERY_CLIPS, *K2_CLIPS)
K2_STAGE = ".local/k2-detectors-016/runs/"
K2_FILES = (
    r"(?:(?:ego|tum)-k2-v1|deadline-gap-(?:ego|tum)-v1)/"
    r"(?:(?:manifest|summary)\.json|(?:checks|artifacts|attempts|conditions|sources|gpu|model|"
    r"tasks|predictions)\.jsonl|recipe/recognition\.py|"
    r"raw/([a-f0-9]{2})/\1[a-f0-9]{30}/(?:input\.json|output\.json|raw\.npz))"
)

# Nonstandard run directories, each frozen independently of the ongoing queue.
# Prefixes include the trailing slash and never match a sibling.
AUXILIARY = {
    "015-diagnostics": {
        "015/diagnostics/blank/blank-v1": 45,
        "015/diagnostics/direction/direction-v1": 480,
        "015/diagnostics/gold/gold-dev40-v1": 160,
        "015/diagnostics/legacy/dog-horse-v1": 4,
    },
    "016-limit": {"016/limit_extension/.local/limit-extension-v1": 315},
    "016-objects-inventory": {"016/objects_transfer/inventory/.local/objects-inventory-v1": 336},
    "016-order": {
        "016/photo_order/.local/photo-order-v1": 56,
        "016/schema_order/.local/household-schema-rest-v1": 84,
        "016/schema_order/.local/household-schema-v1": 18,
    },
    "016-ordered": {"016/storage_replay/prompt_trial/.local/ordered-v1": 40},
}
AUX_DIRS = tuple("experiments/"+p+"/" for roots in AUXILIARY.values() for p in roots)
AUX_WIRE = tuple(p for p in AUX_DIRS if "/photo_order/" in p or "/schema_order/" in p or "/objects_transfer/" in p)
AUX_RECORD = (
    r"(?:(?:manifest|config|summary|report|assets)\.json|"
    r"(?:tasks|attempts|artifacts|gpu|checks|predictions|detector_environment|baseline)\.jsonl|"
    r"raw/([a-f0-9]{2})/\1[a-f0-9]{30}/(?:input\.json|output\.json|raw\.npz|"
    r"(?:crop|panel)\.jpg|response\.bin|wire\.(?:bin|json))|"
    r"inputs/(?:black_000|gray_128|synthetic_11)\.(?:jpg|png)|"
    r"servers/[QG]-[0-9a-f]{12}/(?:(?:start|stop|ready|props)\.json|server\.log))"
)
AUX_RECIPE = (
    r"recipe/(?:catalog|detector|evaluate_core|graphs|run_controls|run_core|run_detector|sg_log|vision|"
    r"coverage_plan/(?:audit|ledger|legacy))\.py"
)

# Keep historical partial checkpoints clear of mutable run directories.
CHECKPOINT = ".local/checkpoints-016/20261227/runs/"
DEMO = "experiments/016/.local/demo-v2/"
FIXTURE_MOVIE = CHECKPOINT + "fixture01/raw/f2/f24b16c856cd4e6e818793bb4985240e/vfr.mkv"
CHECKPOINT_FILES = (
    r"(?:ego-pilot-v1|box-anchor-v1|synthetic-all-v1|fixture01|render-stage-[QG]-v1|"
    r"fs-v1-ego-ego_7115c084e3af-k2-[QG])/(?:"
    r"(?:manifest|summary|trajectory|record_status|index|scores|receipt)\.json|"
    r"(?:artifacts|attempts|checks|conditions|gpu|model|predictions|sources|tasks|"
    r"completed|intake|requests|answers|frames)\.jsonl|"
    r"recipe/(?:recognition|detector|detector_extras|frames|frame_catalog|ocr|ocr_assets|"
    r"replay_inputs|run_core|run_detector|run_stage|scan_inputs|sg_log|staged|stage_v2|vision)\.py|"
    r"servers/[QG]-[0-9a-f]{12}/(?:(?:props|ready|start|stop)\.json|server\.log)|"
    r"raw/([0-9a-f]{2})/\1[0-9a-f]{30}/(?:input\.json|output\.json|crop\.json|raw\.npz|response\.bin|vfr\.json))"
)
DEMO_FILES = (
    r"(?:media/s[0-9]{2}_t[0-9]_[0-9]{2}\.png|evaluation/(?:answers|detection)\.jsonl|"
    r"questions\.jsonl|scripted_events\.jsonl|sources\.json)"
)
# Encoder evidence for the two fixed TUM pilot searches. No runnable scripts.
STAGE_SEARCH = "experiments/016/stage_lookup/.local/runs/"
STAGE_SEARCH_FILES = (
    r"tum-staged-[qg]-v2-search/(?:(?:manifest|summary)\.json|"
    r"(?:artifacts|attempts|load|tasks)\.jsonl|"
    r"raw/([0-9a-f]{2})/\1[0-9a-f]{30}/(?:input\.json|output\.json|embeddings\.npy))"
)
ALLOWED = (
    STAGE_SEARCH, CHECKPOINT, DEMO,
    *AUX_DIRS,
    BOX_ENCODER, CUT_RECHECK, *DEADLINE_ROOTS, *RGB_CLIPS, K2_STAGE,
    *LOOKUP_FILES, *RENDER_VIEWS, NESTED_RUN, NESTED_FRAMES,
    FINAL_STILLS, RECOGNITION,
    ".local/data/household016/labels/", ".local/data/household016/sources/classes.txt",
    ".local/data/household016/sources/LICENSE", ".local/data/household016/sources/YCB_LICENSE.txt",
    "experiments/016/perception_eval/.local/runs/interactions-solo-v1/",
    "experiments/016/perception_eval/.local/runs/interactions-augmented-v1/",
    "experiments/016/perception_eval/individual/.local/runs/interactions-individual-v1/",
    "experiments/016/perception_valid/detector/.local/runs/detector-valid-v1/",
    "experiments/016/perception_valid/media/.local/frames/", ".local/data/perception_valid016/videos/",
    "experiments/015/runs/", "experiments/016/runs/", "experiments/015/dataset/images/",
    "experiments/016/storage_media/.local/frames/", "experiments/016/storage_media/.local/thumbs/",
    "experiments/016/storage_history/.local/", "experiments/016/perception_media/.local/frames/",
    "experiments/016/.local/render3d-v2/", "experiments/016/objects_media/.local/images/",
    "experiments/016/bin_counts/holdout/.local/rgb/",
    ".local/data/perception016/videos/", ".local/data/scene016/", ".local/data/books016/", ".local/data/rack016/rgb/",
    "experiments/016/objects_replica/media/.local/images/", ".local/data/dense016/images/",
    ".local/data/bin016/rgb/", ".local/replay-logs/", ".local/crop-order-v1/",
    ".local/field-order-v1/", ".local/cpu-still/",
    ".local/replay-frames/runs/fs-v1-ego-ego_7115c084e3af-k2-G/",
    ".local/replay-frames/runs/repetition-g-v1/",
    ".local/data/ego016/K2/", ".local/data/tum016/K2/", ".local/data/household016/rgb/",
    "experiments/016/finder/.local/credits.json",
    "experiments/016/k2_rank/.local/runs/ego-vlm-v1/",
    "experiments/016/.local/household-search-vote-v1/answers.json",
    "experiments/016/.local/household-search-vote-v1/rankings.jsonl",
    "experiments/016/.local/household-search-recheck-v1/recheck.json",
    *("experiments/"+p+"/" for group in EXTRA.values() for p in group),
    *("experiments/"+PROBE_ROOT+p+"/" for p in PROBES),
)
