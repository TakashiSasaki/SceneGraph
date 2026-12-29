"""Select a small, deterministic first comparison per question from the pinned inputs."""
import csv
import io
import json
from hashlib import sha256
from collections import Counter

from report_tables import numbered_names, by_table


PAIR_IDS = (("003","dev40"), ("003","test60"), ("011","012"), ("dev40","test60"),
            ("objects56","objects60"), ("head","combined"), ("wrist10","combined"),
            ("scene","video"), ("ego-q03","ego-all"), ("tum-q03","tum-all"))
HISTORY = ("pilot failure base follow bbox overlap qsize crop yesno wording with-count "
           "no-count three pipelines test panel").split()
SINGLE = "method condition models count both hit forward_only reverse_only bidirectional edges failed empty"
FILTERS = {
    "server-load": ({}, "duration sessions total_s ready_s startup_pct median_ready_s slowest_s"),
    "gpu-use": (dict(device="GPU"), "model sessions sampled samples mean_gpu zero_gpu high_gpu max_gap_s"),
    "handover": ({}, "group pairs median_s under_5s longest_s sampled samples stage_d"),
    "box-60": (dict(condition="R2-geo",first="eight",second="all"),
               "text state_a state_b response seen_a seen_b delta_ms name_a name_b"),
    "cut-time": (dict(condition="R2-geo",level="I4",ranker="fusion"),
                 "clip questions both changed_top later earlier from_added removed_shared both_shared_changed"),
    "cut-shared": (dict(condition="R2-geo",level="I4",ranker="fusion",transition="shared_shared"),
                   "clip text at_ms before after delta_ms tie_either"),
    "cut-ties": (dict(condition="R2-geo",level="I4"),
                 "ranker questions both control_only causal_only neither changed_top tie_either"),
    "encoder-load": ({},
                     "trial frames batches image_inputs e5_loads siglip_loads e5_load_s siglip_load_s sum_s"),
    "encoder-cache": (dict(dataset="all"),
                      "kind requests new_keys repeated same_batch same_batch_change different max_abs"),
    "encoder-order": (dict(dataset="all"),
                      "ranker rows changed_scores changed_order changed_top changed_ties"),
    "encoder-top3": (dict(dataset="all"),
                     "ranker rows empty one_two three_plus changed_order first_difference changed_top3 changed_top5 changed_top10"),
    "encoder-repeat": ({}, "variant batches texts captions crops vectors different rankings order_equal top_equal"),
    "single-history": (dict(level="I4"), "prior condition questions before after both before_only after_only from_new_frame"),
    "add-frames": (dict(level="I4",clip="freiburg1_desk",left="R2-D",right="R2-D",left_sample="K0",right_sample="K2"),
                   "text before after outcome delta_ms changed_top"),
    "dino-floor": (dict(level="I4",sample="K2"), "condition frames boxes questions returned confirmed ambiguous unknown unknown_with_candidate"),
    "dino-parent": ({}, "condition frames with_container with_parent objects small edges"),
    "detector-load": ({}, "dataset frames calls job_s stage_s loads load_s first_call_s samples gpu_mean_pct gpu_zero"),
    "trial-g": (dict(condition="R1-G"),"scene title visible valid nonempty with_edges position named both edge"),
    "trial-overlap": (dict(first="R1-Q",second="R1-G"),"scope metric intervals exposures both left right neither"),
    "trial-edges": (dict(condition="R1-G"),"scene title valid edges neither source_only target_only other_pair reversed wrong_relation correct"),
    "trial-parent": (dict(condition="R1-G"),"scene title expected unavailable item_missing parent_missing both no_link reversed wrong_relation conflict correct"),
    "trial-dino-q": (dict(metric="named"),"scene intervals joint all_a all_b all_diff joint_a joint_b joint_diff exclusive_a exclusive_b"),
    "trial-choices-q": ({},"category frames extra failed_a pair_a both_a edge_a failed_b pair_b both_b edge_b"),
    "trial-loss-q": (dict(scene="all"),"condition objects upstream_failed empty no_overlap generation_failed dropped unassigned wrong_name named"),
    "trial-r4-q": (dict(condition="R4-Q"),"scene title visible valid nonempty with_edges position named both edge"),
    "trial-caps-q": ({},"condition calls max_prompt max_generation fit_below_max truncated output context both context_seconds"),
    "cap-gemma": ({},"sample n repeat_cut empty min median max le768 le1024 matched correct wrong held_matched"),
    "cap-qwen": (dict(model="qwen",mode="description",first="output"),"image prompt tokens1 tokens2 spare1 spare2 prefix sentence1 sentence2"),
    "tum-both-period": (dict(clip="all",outcome="truncated"),"model output calls fixed wider extra missed in_label other_field max_width"),
    "tum-verified-qwen-cut": (dict(first="truncated"),"condition frames upstream_failed no_candidates calls cut invalid empty with_nodes with_edges"),
    "tum-verified-qwen-limits": (dict(first="all"),"condition frames calls cut output context both repeated_edge_end periodic_end no_signal seconds cut_seconds"),
    "tum-verified-qwen-delta": (dict(first="all"),"condition frames edges_both edges_new edges_lost edges_lost_unsent edges_neither nodes_both nodes_new nodes_lost"),
    "tum-verified-qwen-joint": (dict(),"left right frames joint same_payload same_payload_same_body left_edges right_edges joint_left_edges joint_right_edges"),
    "tum-verified-qwen-cycles": (dict(),"condition outcome calls last_single8 single8 any3 any8 extra8 earlier8 longest_width8"),
    "tum-verified-gemma-cut": (dict(first="truncated"),"condition frames upstream_failed no_candidates calls cut invalid empty with_nodes with_edges"),
    "tum-verified-gemma-limits": (dict(first="all"),"condition frames calls cut output context both repeated_edge_end periodic_end no_signal seconds cut_seconds"),
    "tum-verified-gemma-delta": (dict(first="all"),"condition frames edges_both edges_new edges_lost edges_lost_unsent edges_neither nodes_both nodes_new nodes_lost"),
    "tum-verified-gemma-joint": (dict(),"left right frames joint same_payload same_payload_same_body left_edges right_edges joint_left_edges joint_right_edges"),
    "tum-verified-gemma-cycles": (dict(),"condition outcome calls last_single8 single8 any3 any8 extra8 earlier8 longest_width8"),
    "tum-verified-gemma-models": (dict(),"method frames joint sent_Q sent_G joint_edges_both joint_edges_Q joint_edges_G joint_edges_neither"),
    "tum-recheck-pilot": (dict(),"left right frames joint same_payload left_nodes right_nodes left_edges right_edges joint_left_edges joint_right_edges"),
    "tum-both-scene": (dict(sample="all"),"clip condition calls cut invalid invalid_all_blank invalid_some_blank invalid_rest empty nodes_only with_edges"),
    "tum-both-blank": (dict(),"frame boundary generated spare nodes blank unique_boxes edges consecutive_subjects not_written counter occurrences blocked"),
    "tum-both-numbered": (dict(clip="all"),"outcome frames periodic in_label in_text without_period numbered numbered_no_period longest_counter max_word longest_subject_run blocked"),
    "tum-both-ready": (dict(clip="all"),"condition frames eligible no_candidates upstream_failed cut_only invalid_only mixed dino_only checked"),
    "tum-both-same": (dict(clip="all"),"sample frames both q_only g_only neither two_signals q_edges_g_text q_edges_g_text_no_edge_repeat"),
    "tum-both-graphs": (dict(clip="all"),"sample frames nodes_both nodes_Q nodes_G nodes_neither edges_both edges_Q edges_G edges_neither"),
    "tum-both-end": (dict(clip="all",sample="all"),"condition calls cut at_output at_context both signal unmarked ok invalid spent_s cut_s"),
    "tum-both-invalid": (dict(clip="all",sample="all"),"condition calls cut invalid invalid_all_blank invalid_some_blank invalid_rest empty nodes_only with_edges relations self_edges adopted"),
    "tum-both-overlap": (dict(clip="all"),"sample frames QG_matches QG_names DQ_matches DQ_names DG_matches DG_names QG_edges"),
    "tum-pilot-pair": ({},"frame Q_status Q_nodes Q_edges G_status G_nodes G_edges QG_matches QG_names QG_edges"),
    "limit-objects": (dict(group="tum-all"),"outcome calls with_nodes duplicate different_ids complete boxes distinct repeated max_run"),
    "limit-transfer": (dict(sample="all",rule="self16"),"group n cut detected missed ok ok_flagged nodes_lost edges_lost median_chars_after_pct"),
    "limit-warning": (dict(group="initial",sample="all"),"rule n cut detected missed ok ok_flagged nodes_lost edges_lost invalid_flagged median_chars_after_pct"),
    "fixed-cap-qwen": (dict(sample="tum",condition="R1-Q"),"variant n cut originally_cut still_cut now_invalid now_empty now_nodes_only now_edges"),
    "fixed-cap-gemma": (dict(sample="tum",condition="R1-G"),"variant n cut invalid empty has_nodes has_edges nodes edges"),
    "fixed-cap-transfer": (dict(sample="all",condition="R1-Q"),"variant n originally_cut still_cut now_invalid now_empty now_nodes_only now_edges total_tokens"),
    "after-cut-r3": (dict(scope="first",direct="truncated"),"model frames absent compared no_candidates calls r3_cut r3_invalid empty with_nodes with_edges"),
    "after-cut-item": (dict(direct="truncated"),"model frames with_nodes visible_frames visible_with_nodes frames_hit item_frames dino_hit r3_hit r3_named correct_parent_relation"),
    "after-cut-low": (dict(direct="truncated"),"model frames item_frames dino_hit low_hit low_gain low_loss boxes low_boxes"),
    "prior-stop-limits": (dict(scope="first"),"condition n cut output_cap context_cap both_cap marked unmarked ok ok_marked invalid invalid_marked"),
    "prior-stop-numeric": (dict(outcome="truncated",marked="0"),"condition n translated8 translated8_outside counter prefix_blocked outside blank"),
    "prior-stop-prefix": (dict(outcome="truncated"),"condition marked n prefix_blocked outside degenerate blank duplicate_or_bad self_edges repeated_nodes"),
    "limit-current": (dict(sample="tum329"),"output boundary cut prompt_min generated_min spare_min spare_max self_only n96_run37 top4_min largest_body_group"),
    "limit-context": (dict(sample="diagram"),"model boundary cut generated_min generated_max spare_min spare_max duplicate_edge periodic no_dup_with_nodes ids_min ids_max"),
    "tum-q-new": (dict(sample="new"),"condition calls files descriptions truncated invalid empty with_nodes edges seconds"),
    "tum-q-body": (dict(sample="most_repeated"),"clip frames sources rgb texts dino_frames node_frames dino"),
    "tum-q-align": (dict(sample="all"),"clip frames dino_frames node_frames common_frames dino nodes matched named"),
    "tum-q-end": ({},"sample frames graph_cut at_output at_context at_both n96 empty nodes edges generated_min generated_max spare_min spare_max"),
    "tum-q-rules": (dict(sample="all"),"rule n cut detected missed ok ok_flagged nodes_lost edges_lost median_chars_after_pct"),
    "tum-q-names": (dict(clip="all",sample="all"),"threshold nodes in_vocab out_of_vocab assigned_at_50 assigned_name_at_50 positions multiple any_name"),
    "tum-q-alert": (dict(sample="closed"),"condition rule calls truncated detected missed valid valid_flagged graph_flagged invalid invalid_flagged"),
    "direct-shared": (dict(sample="first"),"condition files bodies largest shared shared_truncated shared_empty shared_graph"),
    "direct-pair": (dict(sample="first"),"a b n both only_a only_b neither both_truncated"),
    "direct-repeat": (dict(condition="R1-G"),"group prior_run prior_unit run unit same_payload same_body before after"),
    "direct-signal": (dict(sample="first"),"condition rule calls truncated detected missed valid valid_flagged graph_flagged invalid invalid_flagged"),
    "view-top": (dict(scene="all",form="queries",level="4",group="identity"),"condition n item_1 item_3 when_1 when_3 exact_1 exact_3 offered unknown upstream"),
    "view-detect": (dict(scene="all",role="item",metric="box"),"condition visible eligible hits instances ever_hit"),
    "view-blocked": (dict(scene="all"),"condition frames blocked empty_input calls empty_answer with_nodes truncated invalid offered kept seconds"),
    "view-path": (dict(scene="all"),"condition questions possible_mask visible processed box kind complete_masks all_boxes valid_path ranked top1"),
    "view-parent": (dict(scene="all",mode="first"),"condition questions has_item has_parent has_inner has_room has_all right_parent right_inner right_all"),
    "view-last": (dict(condition="R1-G",form="queries",level="4",group="identity"),"scene n item_1 when_1 item_3 when_3 exact_1"),
    "view-contents": (dict(scene="all",form="queries",level="4",group="sets"),"condition n set_top1 set_any offered unknown unavailable upstream"),
    "camera-angle": (dict(scene="warehouse",time="T2"),"condition items pixels_before pixels_new position_before position_union position_new category_before category_union category_new failed"),
    "camera-nested": (dict(scene="nested",time="T0"),"condition items pixels_before pixels_new position_before position_union position_new category_before category_union category_new failed"),
    "camera-blocked": (dict(scene="all"),"condition frames blocked empty_input calls empty_answer with_nodes truncated invalid offered kept seconds"),
    "trial-matrix": (dict(scene="all"),"condition visible valid nonempty with_edges position named both edge"),
    "trial-same": (dict(scene="all"),"pool calls joint comparable both q_only g_only neither same_label q_edges g_edges same_edge"),
    "trial-dino-g": (dict(metric="named"),"scene intervals joint all_a all_b all_diff joint_a joint_b joint_diff exclusive_a exclusive_b"),
    "trial-conflict": (dict(condition="R6-withD-G"),"scene title expected both no_link reversed wrong_relation conflict correct"),
    "trial-search-g": ({},"method questions ready unavailable strict unknown locations top1 top3 contents_exact recursive_exact"),
    "trial-q": (dict(condition="R1-Q"),"scene title visible valid nonempty unavailable miss position named both edge"),
    "trial-pair": (dict(first="R2-low",second="R1-Q"),"scope metric intervals exposures both left right neither"),
    "trial-words": (dict(condition="R0-Q"),"scene title exposures usable failed mentions frames_with_name distinct_names"),
    "trial-gate": (dict(first="R1-Q",second="R2-D"),"family questions joint both first_only second_only neither only_first_ready only_second_ready neither_ready"),
    "series-recall": ({}, "scene title visible both only_base only_low neither"),
    "series-label": (dict(condition="R2-low"),"raw normalized frames units exclusive coarse exact"),
    "series-mask": (dict(condition="R2-low"),"sample frames items_selected items_detected items_lost tags_selected tags_detected"),
    "series-parent": ({}, "frame name label parent_name parent_label parent_kind relation diagnostic_parent diagnostic_edge"),
    "series-prune": (dict(sample="model/R2-low",group="all"),"reference both_missing child_missing parent_missing available near3 priority lost_priority"),
    "series-query": ({}, "method strict unknown ranked contents_complete contents_micro_f1 contents_count_mae recursive_complete recursive_micro_f1 recursive_count_mae"),
    "series-route": (dict(basis="oracle"), "method matched ranked identity time path_ids relations evidence strict"),
    "refine-split": (dict(left="R3-Q",right="R3-G",case="positive"),"photo query change status_a status_b hit1_a hit1_b any_a any_b"),
    "refine-photo": ({},"condition ok events edges conflicting position named top1 top3 any_hit absent_return"),
    "still-robust": (dict(left="R2-D",right="R3-Q"),"metric n photos both left_only right_only delta_pp equal_photo_pp min_pp max_pp"),
    "refine-drop": ({},"condition boxes upstream_failed no_matching_box generation_failed not_retained parent_conflict name_or_assignment named"),
    "refine-parents": (dict(left="R3-Q"),"metric subjects photos n before after left_only right_only delta"),
    "refine-same": (dict(left="R3-Q",right="R4-Q"),"photo outcome_a outcome_b offered_a offered_b both_requests same_prompt same_output same_ref"),
    "still-requests": (dict(sample="all"),"condition tasks calls upstream_failed no_candidates truncated invalid empty nodes edges call_s"),
    "box-parents": ({},"condition frames independent_events linked_events accepted conflicts same_target same_predicate mixed"),
    "box-yield": (dict(panel="full",run="all"),"condition images calls blocked no_candidates truncated invalid empty has_nodes has_edges"),
    "box-choice": (dict(selection="all"),"condition frames ok upstream invalid truncated events accepted returned confirmed unknown with_path"),
    "box-extra": (dict(first="eight",second="all"),"condition before after both gained lost neither newer older different_name"),
    "box-rank": (dict(level="I4",ranker="fusion"),"condition queries pool returned lexical lexical_top outside_lexical_top tied with_path"),
    "box-same": (dict(condition="R1-G"),"frame earlier before after nodes_before nodes_after same_nodes same_edges same_output"),
    "graph-base": (dict(run="all",panel="base"),"condition images calls truncated invalid empty valid has_nodes has_edges"),
    "graph-full": (dict(run="all",panel="full"),"condition images calls blocked no_candidates truncated invalid empty has_nodes has_edges"),
    "graph-shared": (dict(run="all",panel="full",left="R3-Q",right="R3-G"),"metric images both left_only right_only neither left_total right_total"),
    "graph-recheck": (dict(run="all",panel="full",left="R6-noD-G",right="R6-withD-G"),"metric images both left_only right_only neither left_total right_total"),
    "reply-time": ({},"tasks calls truncated invalid call_s truncated_s invalid_s truncated_pct servers ready_s"),
    "reply-mode": ({},"condition calls upstream_failed no_candidates truncated invalid call_s truncated_s invalid_s truncated_pct"),
    "prefix-transfer": (dict(mode="direct",output="graph",floor="3072"),"model rule truncated flagged missed valid valid_flagged nonempty_flagged invalid invalid_flagged"),
    "diagram-items": ({}, "condition ok nodes edges position named raw_pair raw_reverse typed_link"),
    "diagram-arrow": (dict(condition="R6-noD-Q",raw_reverse="1"), "scene unit name parent_name predicate event possible_parents raw_reverse stage"),
    "ego-rank": (dict(level="I4",ranker="e5"), "condition ok with_candidates returned lexical_return comparable same_first lexical_in_first3"),
    "ego-route": (dict(level="I4",question="ego_3c98e43f3b38-q01"), "condition observation state returned label depth path issues"),
    "anchor-count": (dict(left="only8",right="first8"), "condition left right questions both left_only right_only neither earlier_on_right"),
    "direct-photo": ({}, "condition exported existing additional ok objects relations descriptions empty truncated invalid upstream"),
    "fixed-words": (dict(group="in_vocab"), "condition photos classes positive_boxes position named named_gain named_loss named_per_photo"),
    "rank-photo": ({}, "condition boxes named positive top1 top3 any_hit absent absent_return unchecked_return"),
    "tie-order": (dict(right="R2-full-tile",top1_delta="-1"), "photo query left_hit right_hit left_top_in_right right_first_tie right_numeric_hit right_confidence_hit"),
    "alias-box": (dict(condition="R5-G-D-G-global"), "image status nodes labels overlap50 overlap85 different85 multiple_parents excluded"),
    "tum": (dict(condition="R1-G"), "condition level ranker ok with_objects with_candidates questions returned ranked_without_lexical with_parent"),
    "qwen": (dict(phase="test",view="first",scope="all",models="Q"), SINGLE),
    "gemma": (dict(phase="test",view="first",scope="all",models="G"), SINGLE),
    "add": (dict(phase="test",view="first",scope="all",primary="1"),
            "base other labels count before after gain loss new_pair_gain existing_pair_gain edge_delta"),
    "nested": ({}, "group model n complete positions child_typed both_typed hits reverse"),
    "grid": ({}, "model tiles max_depth box mode frames reused condition run_id"),
    "gaps": ({"優先":"P0"}, "ID 判定したいこと 現在確認可能な範囲 未達部分 次の作業"),
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def value(x):
    return x if isinstance(x, str) else json.dumps(x, ensure_ascii=False, separators=(",",":"))


def subset(rows, fields):
    keys = fields.split()
    return keys, [[value(row[k]) for k in keys] for row in rows]


def panel(d, scene):
    targets = {c["question"]: c for c in d["cases"] if c["kind"]=="where" and c["scene"]==scene}
    require(len(targets)==3, scene)
    output = []
    for a in d["answers"]:
        q = a["question"]
        if q not in targets or a["duplicate_of"]!="-":
            continue
        content = json.loads(a["answer"])
        require(content["id"]==q and content["status"]==a["answer_status"], q)
        output.append(dict(question=q, medium=targets[q]["medium"], family=a["family"], condition=a["condition"],
                           graph=a["graph_status"], status=content["status"],
                           **{k:content[k] for k in ("first","found","found3","guide","full","wrong_chain",
                                                    "misdirected")}, source=a["path"], line=a["line"]))
    require(Counter(x["question"] for x in output)=={q:26 for q in targets} and
            len({(x["question"],x["condition"]) for x in output})==len(output), "overlapping answers")
    fields = "question medium family condition graph status found found3 guide first full wrong_chain misdirected source line"
    return subset(output, fields)


def selection(rule, question, d, blobs, reports, cells):
    key, mode, ref = rule["id"], rule["type"], rule["ref"]
    if mode=="report":
        rep = reports[ref]
        require(rep["study"] in question["studies"], "unrelated report "+ref)
        fields = numbered_names(json.loads(rep["fields"]))
        return fields, cells[ref], rep["path"], f"{ref}　{rep['first']}〜{rep['last']}行"
    if mode=="table":
        table, = [x for x in d["tables"] if x["path"]==ref]
        require(set(table["studies"].split()) & set(question["studies"]), "unrelated table "+ref)
        filters, columns = FILTERS[key]
        raw = csv.DictReader(io.StringIO(blobs[ref].decode("utf-8-sig"), newline=""), delimiter="\t")
        require(set(filters) | set(columns.split()) <= set(raw.fieldnames), "unknown field "+key)
        rows = [r for r in raw if all(r[k]==v for k,v in filters.items())]
        if key in {"qwen","gemma"}:
            require({r["method"] for r in rows}=={f"S{i}" for i in range(1,8)} and
                    {r["count"] for r in rows}=={"60"}, "different single-model test")
            rows.sort(key=lambda r:r["method"])
        clause = "、".join(k+"="+v for k,v in filters.items()) or "元の全行"
        return *subset(rows, columns), ref, clause
    if mode=="panel" and ref==key:
        return *panel(d,ref), "catalog/unique-answers.tsv", ("所在の設問のみ、重複した検出4条件を除外。found は物品が1位、found3 は上位3件、"
                "guide は案内あり、first は直接の相手と関係が一致、full は指定経路の一致。"
                "実写は指定区間を照合し、要確認の案内は needs_review に残す。")
    if mode=="inventory":
        if key=="inventory-edge" and ref=="inventory-items.tsv.gz":
            data=[r for r in d["inventory_items"]if r["question"]=="p05-list" and r["condition"]=="R3-Q"]
            keys="member pred_member pred_anchor reason forward reverse other"
            return *subset(data,keys),"catalog/"+ref,"p05-list、R3-Q、参照枠に対する一致を確認"
        if key=="contents"and ref=="inventory-questions.tsv":
            keys="question medium cases graph_fail anchor_miss answered empty expected both linked reverse_only"
            return *subset(d["inventory_questions"],keys),"catalog/"+ref,"指定した10問を各26方式で照合"
        if key=="opaque"and ref=="opaque-summary.tsv":
            keys="question cases no_graph anchor_missing no_claim claim"
            return *subset(d["opaque_summary"],keys),"catalog/"+ref,"中身が見えない倉庫の容器2問"
    if mode=="history" and ref=="observations.tsv":
        notes = {r["study"]:r for r in d["observations"]}
        chosen = [notes[k] for k in HISTORY]
        require([r["series"] for r in chosen]==[f"{i:03}" for i in range(1,17)],"series coverage")
        return *subset(chosen,"series study name topic finding path first last"), "catalog/"+ref, "001〜016から各1件"
    if mode=="pairs" and ref=="overlap.tsv":
        pairs = {(p["left"],p["right"]):p for p in d["overlap"]}
        return (*subset([pairs[k] for k in PAIR_IDS],"left right files crops rgbs"),
                "catalog/"+ref,"比較する画像群の組を指定")
    if mode=="releases" and ref=="packages.tsv":
        subset_rows = [p for p in d["packages"] if p["package"].startswith("016-nested-")]
        return *subset(subset_rows,"package release bytes files sha256"),"catalog/"+ref,"016-nested- で始まるZIP"
    raise ValueError("unknown comparison "+key)


def collect(d, blobs, rules):
    require([r["id"] for r in rules]==[q["id"] for q in d["questions"]],"one example per question in order")
    reports = {r["id"]:r for r in d["reports"]}
    cells = by_table(d["report_rows"])
    examples, raw = [], []
    for rule, question in zip(rules,d["questions"],strict=True):
        k = rule["id"]
        require(all(rule.values()) and None not in rule, "empty rule "+k)
        fields, values, path, selection_text = selection(rule,question,d,blobs,reports,cells)
        require(len(values)==int(rule["n"])>0 and len(fields)==len(set(fields)) and
                all(len(row)==len(fields) and all(isinstance(x,str) for x in row) for row in values),
                "source or row count changed for "+k)
        digest = sha256(value([fields,values]).encode("utf8")).hexdigest()
        examples.append(dict(**rule, path=path, selection=selection_text, fields=value(fields), sha256=digest))
        raw.extend(dict(example=k, row=i, cells=value(row)) for i,row in enumerate(values,1))
    return examples, raw


def for_browser(rows):
    out = {}
    for r in rows:
        out.setdefault(r["example"],[]).append(json.loads(r["cells"]))
    return out
