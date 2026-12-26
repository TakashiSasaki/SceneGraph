import contextlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import live


class LiveTest(unittest.TestCase):
    def gpu_report(self, readings, event="start"):
        with TemporaryDirectory() as tmp:
            now=live.datetime.fromisoformat("2026-12-19T11:30:00+00:00")
            def at(age):
                return (now-live.timedelta(seconds=age)).isoformat()
            check=dict(event=event,utc=at(600),stage="verify")
            payload=[json.dumps(dict(stage=stage,utc=at(age),values=values,
                                     fields=["MiB","percent","C"]))+"\n"
                     for age,stage,values in readings]
            (Path(tmp)/"gpu.jsonl").write_text("".join(payload)+'{"utc":')
            output=io.StringIO()
            with contextlib.redirect_stdout(output):
                live.gpu_status(Path(tmp),check,now)
            return output.getvalue()

    def test_gpu_window_and_invocation(self):
        result=self.gpu_report([(601,"verify","7, 10, 86"),(500,"D","0, 0, 86"),
                                (400,"verify","0, 0, 75"),(300,"verify","5, 90, 76"),
                                (5,"verify","5, 96, 71"),(2,"verify","N/A, 99, 80")])
        self.assertIn("測定平均 62.0%（3回）",result)
        self.assertIn("0%の測定 1/3回",result)
        self.assertIn("直近5分 93.0%（2回）",result)
        self.assertIn("最高76℃  最終測定5秒前",result)
        self.assertIn("除外1件",result)
        self.assertNotIn("更新を要確認",result)

    def test_gpu_stale_or_missing(self):
        readings=[(306,"verify","5041, 94, 75")]
        result=self.gpu_report(readings)
        self.assertIn("直近5分 測定なし",result)
        self.assertIn("更新を要確認",result)
        self.assertEqual("",self.gpu_report(readings,"end"))
        self.assertEqual("",self.gpu_report([]))
        self.assertIn("有効な測定なし",self.gpu_report([(1,"verify","5041, 101, 72")]))

    def render(self, rows, mode, phase=None, subset=None, config=None, predictions=(),
               stage=None, snapshot=None, inventory=(), queued_at=None):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            if stage:
                record=dict(utc="2026-12-15T15:00:00+00:00",stage=stage,event="start")
                (folder/"checks.jsonl").write_text(json.dumps(record)+"\n")
            if snapshot:
                (folder/"summary.json").write_text(json.dumps(dict(utc=snapshot)))
            if inventory:
                (folder/"inventory.jsonl").write_text("".join(json.dumps(dict(task_id=k))+"\n" for k in inventory))
            if config is not None:
                (folder/"manifest.json").write_text(json.dumps({"config":config}))
            if predictions:
                (folder/"predictions.jsonl").write_text("".join(json.dumps(r)+"\n" for r in predictions))
            for name in ("tasks","attempts"):
                payload = bytearray()
                for r in rows:
                    rec = dict(utc="2026-12-15T15:00:00+00:00",event="end",outcome="ok") | r
                    payload.extend(json.dumps(rec,separators=(",",":")).encode()+b"\n")
                (folder/(name+".jsonl")).write_bytes(payload+b'{"incomplete":')
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                live.tasks(folder,mode,phase,subset,queued_at)
            return output.getvalue()

    def test_current_server_start_and_readiness(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            now=live.datetime.now(live.JST)
            at=lambda age: (now-live.timedelta(seconds=age)).isoformat()
            for name,age in [("first",200),("current",50),("new",3)]:
                path=root/"servers"/name
                path.mkdir(parents=True)
                (path/"start.json").write_text(json.dumps(dict(utc=at(age))))
                if age>5:
                    (path/"ready.json").write_text(json.dumps(dict(seconds=5.2,utc=at(age-5))))
            out=io.StringIO()
            with contextlib.redirect_stdout(out):
                live.server_status(root,dict(event="start",utc=at(100)),now)
                live.server_status(root,dict(event="end",utc=at(5)),now)
            self.assertIn("起動 2回  受付記録 1/2  受付まで計5.20秒",out.getvalue())
            self.assertEqual(out.getvalue().count("起動"),1)

    def test_measured_initial_passes_only(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            now=live.datetime.now(live.JST)
            at=lambda age: (now-live.timedelta(seconds=age)).isoformat()
            stage=dict(event="start",stage="verify",utc=at(2000))
            (root/"checks.jsonl").write_text(json.dumps(stage)+"\n")
            records=[]
            latest={}
            def add(mode,n,age,duration,chosen=True):
                key=f"{mode}/relationships/{n}/a"
                records.append(dict(event="end",utc=at(age),task_id=key,attempt_id=key,duration_s=duration,
                                    outcome="invalid" if n==1 else "ok"))
                latest[key]=dict(state="finished",selected_attempt_id=key if chosen else "different")
            for j in range(20):
                add("r1-local",j,500-j,5)
                add("r5-local",j,50-j,10)
            # No extrapolation from a retry, sub-pass, unfinished line or earlier invocation.
            add("r5-local","2.1",2,3600)
            add("r5-local",21,1,3600,False)
            add("r5-local",22,2100,3600)
            records.append(records[0])
            def report(remaining,when=now):
                (root/"attempts.jsonl").write_text("".join(json.dumps(r)+"\n" for r in records)+'{"event":')
                out=io.StringIO()
                with contextlib.redirect_stdout(out):
                    live.relationship_time(root,remaining,latest,when)
                return out.getvalue()
            self.assertIn("約2分",report({"r1-local":4,"r5-local":10}))
            self.assertIn("直近計40組",report({"r1-local":4,"r5-local":10}))
            self.assertEqual("",report({"r1-local":1}))
            self.assertEqual("",report({"r1-global":1,"r5-local":100}))
            self.assertEqual("",report({"r5-local":0}))
            self.assertEqual("",report({"r5-local":10},now+live.timedelta(minutes=6)))
            for j in range(100):
                add("r5-local",100+j,10,12)
            result=report({"r5-local":100})
            self.assertIn("約20分",result)
            self.assertIn("直近計100組",result)

    def test_reverse_attempt_boundaries(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"attempts.jsonl"
            data='{"id":"棚"}\r\n{"id":2}\n{"id":3}\n{"id"'.encode()
            path.write_bytes(data)
            for block in (1,2,3,7,10,len(data),len(data)+1):
                for budget in range(len(data)+2):
                    start=max(0,len(data)-budget)
                    expected=[r for r in data.splitlines(keepends=True)
                              if data.index(r)>=start and r.endswith(b"\n")]
                    actual=list(live.recent_attempt_lines(path,budget,block))
                    self.assertEqual(actual,expected[::-1],(block,budget))
            path.write_bytes(b"")
            self.assertEqual(list(live.recent_attempt_lines(path)),[])
            with self.assertRaises(ValueError):
                list(live.recent_attempt_lines(path,block=0))

    def test_slow_frame_does_not_hide_previous_mode(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            now=live.datetime.now(live.JST)
            at=lambda seconds: (now-live.timedelta(seconds=seconds)).isoformat()
            stage=dict(event="start",stage="verify",utc=at(70000))
            (root/"checks.jsonl").write_text(json.dumps(stage)+"\n")
            latest={}
            with (root/"attempts.jsonl").open("wb") as stream:
                for mode in ("r1-local","r5-local"):
                    if mode=="r5-local":
                        stream.write((b'{"other":"'+b"x"*1024+b'"}\n')*4096)
                    for n in range(20):
                        key=f"{mode}/relationships/{n}/image"
                        latest[key]=dict(state="finished",selected_attempt_id=key)
                        row=dict(event="end",utc=at((60000 if mode=="r1-local" else 0)+20-n),
                                 task_id=key,attempt_id=key,duration_s=10)
                        stream.write(json.dumps(row).encode()+b"\n")
                stream.write(b'{"event":')
            out=io.StringIO()
            with contextlib.redirect_stdout(out):
                live.relationship_time(root,{"r1-local":6,"r5-local":720},latest,now)
            self.assertIn("約2時間01分",out.getvalue())
            self.assertIn("直近計40組",out.getvalue())

    def test_initial_groups(self):
        cfg=dict(sources=[{"id":"a"},{"id":"b"}],batch=2,modes=["r5-global","r5-local"])
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            latest={}
            for i,im in enumerate(("a","b")):
                tid=str(i)*32
                p=folder/"raw"/tid[:2]/tid/"output.json"
                p.parent.mkdir(parents=True)
                p.write_text(json.dumps({"result":{"nodes":[{}]*(3 if not i else 0)}}))
                latest["r5-pool/"+im]=dict(stage="pool",state="finished",outcome="ok",selected_attempt_id=tid)
            for group,status in (("0","finished"),("0.0","finished"),("0.1","running"),("1","planned")):
                latest["r5-global/relationships/"+group+"/a"]=dict(stage="relationships",state=status,
                                                                    outcome="truncated")
            latest["r5-global/review/0/a"]=dict(stage="review",state="finished")
            def render():
                out=io.StringIO()
                with contextlib.redirect_stdout(out):
                    live.initial_groups(folder,cfg,latest)
                return out.getvalue()
            self.assertIn("初回判定 1/4組 (25.0%)",render())
            self.assertIn("追加判定 1件終了",render())
            latest["r5-local/relationships/2/a"]=dict(stage="relationships",state="finished")
            self.assertEqual(render(),"")
            del latest["r5-local/relationships/2/a"]
            p.write_text("{")
            self.assertEqual(render(),"")
            del latest["r5-pool/b"]
            self.assertEqual(render(),"")

    def test_inventory_keeps_initial_and_split_counts_separate(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve()
            latest = {}
            def marker(key, i, boxes, words):
                aid = str(i)*32
                path = folder/"raw"/aid[:2]/aid/"output.json"
                path.parent.mkdir(parents=True)
                path.write_text(json.dumps(dict(result=dict(rects=[[]]*boxes, names=["word"]*words))))
                latest[key] = dict(state="finished", outcome="ok", selected_attempt_id=aid)
            def render(stage, images):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    live.initial_inventory(folder, latest, stage, images)
                return out.getvalue()
            marker("areas/a", 1, 3, 0)
            self.assertEqual(render("objects", ["a"]), "")
            for n, state in (("0", "finished"), ("0.0", "finished"), ("0.0.1", "running"), ("1", "planned")):
                latest["objects/"+n+"/a"] = dict(stage="objects", state=state)
            latest["objects/2/b"] = dict(stage="objects", state="finished")
            text = render("objects", ["a"])
            self.assertIn("初回終了 1/3", text)
            self.assertIn("終了 1・登録 2件", text)
            latest["areas/a"]["selected_attempt_id"] = "../"*10+"ab"
            self.assertEqual(render("objects", ["a"]), "")
            marker("r5-words/a", 2, 5, 2)
            self.assertEqual(render("grounding", ["a", "b"]), "")
            marker("r5-words/b", 3, 2, 3)
            for name, state in (("0/0/a", "reused"), ("0/1/a", "finished"),
                                ("1/2/b", "running"), ("0/1.0/a", "finished")):
                latest["dino/"+name] = dict(stage="grounding", state=state)
            text = render("grounding", ["a", "b"])
            self.assertIn("初回終了 2/16", text)
            self.assertIn("終了 1・登録 1件", text)
            latest["dino/0/2/a"] = dict(stage="grounding", state="finished")
            self.assertEqual(render("grounding", ["a", "b"]), "")

    def test_stage_transition_filters_old_restarts(self):
        now=live.datetime.fromisoformat("2026-12-19T11:30:00+00:00")
        def at(seconds):
            return (now-live.timedelta(seconds=seconds)).isoformat()
        checks=[dict(stage="verify",event="start",utc=at(300)),dict(stage="D",event="start",utc=at(10)),
                dict(stage="verify",event="start",utc=at(-10)),dict(stage="verify",event="start",utc="x")]
        latest={"a":dict(state="finished",output_artifact_ids=["a","b"]),
                "b":dict(state="running",output_artifact_ids=["c"])}
        before=io.StringIO()
        with contextlib.redirect_stdout(before):
            self.assertIsNone(live.stage_transition("verify",at(90),checks,latest,now))
        self.assertIn("工程起動から 90秒",before.getvalue())
        self.assertIn("既存記録 1件、出力参照 2件",before.getvalue())
        self.assertIn("画像から関係を推論",before.getvalue())
        checks.append(dict(stage="verify",event="start",utc=at(6)))
        after=io.StringIO()
        with contextlib.redirect_stdout(after):
            started=live.stage_transition("verify",at(90),checks,latest,now)
        self.assertEqual(started,live.datetime.fromisoformat(at(6)))
        self.assertIn("記録まで 84.0秒",after.getvalue())
        self.assertNotIn("記録前",after.getvalue())

    def test_stage_start_without_new_attempt(self):
        data=[dict(task_id="dino/0/0/a",state="finished",stage="grounding",output_artifact_ids=["x"])]
        cfg=dict(sources=[{"id":"a"}],conditions=["R5"])
        stale=self.render(data,"staged","verify",config=cfg,stage="verify",queued_at="2026-12-15T15:00:05+00:00")
        self.assertIn("段階開始の記録前",stale)
        self.assertNotIn("直近の要求",stale)
        self.assertNotIn("直近の応答",stale)
        self.assertNotIn("直近の段階",stale)
        fresh=self.render(data,"staged","D",config=cfg,stage="D",queued_at="2026-12-15T14:59:59+00:00")
        self.assertIn("記録まで 1.0秒",fresh)
        self.assertIn("直近の応答",fresh)

    def test_detector_load_excludes_other_runs_and_malformed_rows(self):
        now=live.datetime.fromisoformat("2026-12-19T11:30:00+00:00")
        def at(seconds):
            return (now-live.timedelta(seconds=seconds)).isoformat()
        with TemporaryDirectory() as temp:
            folder=Path(temp)
            data=[dict(model=m,utc=at(age),environment=dict(load_seconds=value))
                  for m,age,value in [("older",3,2),("Grounding DINO Tiny",99,40),
                  ("Grounding DINO Tiny",15,1.91),("Grounding DINO Tiny",7,"x"),
                  ("Grounding DINO Tiny",-1,3),("Grounding DINO Tiny",4,-1)]]
            (folder/"model.jsonl").write_text("".join(json.dumps(x)+"\n" for x in data)+'{')
            out=io.StringIO()
            with contextlib.redirect_stdout(out):
                for phase,event in [("D","start"),("D","end"),("verify","start")]:
                    live.detector_status(folder,dict(stage=phase,event=event,utc=at(20)),now)
            self.assertEqual(out.getvalue().strip(),"現段階のDINO読み込み 1回  計1.91秒")

    def test_staged_proposals(self):
        cfg=dict(sources=[{"id":"a"},{"id":"b"}],conditions=["R1","R5"])
        data=[dict(task_id="proposed/a",stage="marker",state="finished"),
              dict(task_id="objects/0/b",stage="objects",state="finished",outcome="truncated"),
              dict(task_id="objects/0.1/b",stage="objects",state="running")]
        result=self.render(data,"staged","propose",config=cfg)
        self.assertIn("工程を終えた画像 1/2",result)
        self.assertIn("次の未完了 b",result)
        self.assertIn("truncated=1",result)
        self.assertIn("登録 2（追加あり）",result)
        self.assertNotIn("最終記録",result)

    def test_staged_records(self):
        cfg=dict(sources=[{"id":"a"},{"id":"b"}],conditions=["R1","R5"])
        data=[dict(task_id="R1/a",stage="record",state="finished",outcome="incomplete"),
              dict(task_id="R5/a",stage="record",state="finished"),
              dict(task_id="R1/b",stage="record",state="running")]
        result=self.render(data,"staged","verify",config=cfg)
        self.assertIn("工程を終えた画像 1/2",result)
        self.assertIn("終端 2/4",result)
        self.assertIn("incomplete=1",result)
        self.assertIn("次の未完了 b",result)

    def test_staged_invalid_pool(self):
        data=[dict(task_id="r5-pool/a",stage="pool",state="finished",outcome="invalid"),
              dict(task_id="r5-pool/b",stage="pool",state="reused")]
        cfg=dict(sources=[{"id":"a"},{"id":"b"}],conditions=["R5"])
        result=self.render(data,"staged","D",config=cfg)
        self.assertIn("次の未完了 a",result)
        self.assertIn("工程を終えた画像 1/2",result)
        self.assertIn("入力を準備中",self.render([],"staged","propose"))

    def test_latest_event_and_first_unfinished_image(self):
        result = self.render([dict(task_id="link/G/P/1",state=s) for s in ("planned","running","finished")]
                             +[dict(task_id="graph/x",state="planned")], "budget")
        self.assertIn("終端 1  登録 1",result)
        self.assertIn("0/1",result)
        self.assertIn("12/16 00:00:00",result)
        self.assertNotIn("100.0%",result)

    def test_order_launches_and_current_model_only(self):
        now=live.datetime.now(live.JST)
        at=lambda age:(now-live.timedelta(seconds=age)).isoformat()
        with TemporaryDirectory() as tmp:
            path=Path(tmp)
            for key,age in (("former",600),("Q",110),("G",20)):
                root=path/"servers"/key
                root.mkdir(parents=True)
                (root/"start.json").write_text(json.dumps(dict(utc=at(age))))
                (root/"ready.json").write_text(json.dumps(dict(utc=at(age-2),seconds=2)))
            src=[("relay/G",600,"0, 0, 90"),("relay/Q",100,"20, 60, 59"),
                 ("relay/G",18,"22, 82, 62"),("relay/G",1,"30, 96, 70"),
                 ("dino/G",1,"1, 1, 1"),("relay/Q",-2,"20, 34, 60")]
            lines=[json.dumps(dict(stage=k,utc=at(age),fields=["MiB","percent","C"],values=value))+"\n"
                   for k,age,value in src]
            (path/"gpu.jsonl").write_text("".join(lines)+'{"utc":')
            output=io.StringIO()
            with contextlib.redirect_stdout(output):
                live.order_telemetry(path,"relay",at(120),now)
            text=output.getvalue()
            self.assertIn("起動 2回",text)
            self.assertIn("受付まで計4.00秒",text)
            self.assertIn("GPU relay/G 測定平均 89.0%（2回）",text)
            self.assertNotIn("relay/Q",text)
            self.assertNotIn("90℃",text)

    def test_order_time_uses_requested_model_only_and_includes_reuse(self):
        now=live.datetime.now(live.JST)
        at=lambda age:(now-live.timedelta(seconds=age)).isoformat()
        completed=[dict(utc=at(j),state="finished" if j%2 else "reused") for j in range(51)]
        pending=[dict(utc=at(1000),state="planned") for _ in range(121)]
        def show(rows,start,n):
            output=io.StringIO()
            with contextlib.redirect_stdout(output):
                live.order_time(rows,"G",n,start,now)
            return output.getvalue()
        group=completed+pending
        self.assertIn("Gの残りの目安 約3分（直近50件、再利用込み",show(group,at(120),len(group)))
        self.assertEqual("",show(group,at(49),len(group)))
        self.assertEqual("",show(group,at(120),len(group)+1))
        stale=[dict(utc=at(65+j),state="finished") for j in range(51)]+pending
        self.assertEqual("",show(stale,at(120),len(stale)))

    def test_order_hides_response_from_an_older_invocation(self):
        rows=[dict(task_id="old",meta=dict(phase="relay",parent="link/Q/P/im"),state="finished")]
        text=self.render(rows,"order","relay",queued_at="2026-12-20T08:00:00+00:00")
        self.assertIn("relay Q  1/1",text)
        self.assertNotIn("直近の応答",text)
        self.assertNotIn("直近の要求",text)

    def test_replay_workload_uses_verified_receipts(self):
        with TemporaryDirectory() as tmp:
            plan=Path(tmp)/"registration/design.tsv"
            totals={"big":24,"small":12}
            def status(done):
                out=io.StringIO()
                with contextlib.redirect_stdout(out):
                    live.replay_workload(plan,totals,done)
                return out.getvalue()
            self.assertEqual("",status({}))
            for name,n in totals.items():
                path=Path(tmp)/"reports"/name/"receipt.json"
                path.parent.mkdir(parents=True)
                data=dict(run=name,records=n,tasks=100 if name=="big" else 5,verified=True)
                path.write_text(json.dumps(data))
            self.assertIn("0/105件",status({}))
            partial=status({"big":100})
            self.assertIn("100/105件",partial)
            self.assertIn("small  5件",partial)
            self.assertIn("全実行の照合済み",status({"big":100,"small":5}))
            self.assertIn("照合対象は不明",status({"small":5}))
            self.assertIn("不一致",status({"big":99}))
            path.write_text(json.dumps(dict(data,verified=False)))
            self.assertEqual("",status({"big":100}))
            path.write_bytes(b"{")
            self.assertEqual("",status({"big":100}))

    def test_score_all_excludes_partial_lines_and_restarts(self):
        with TemporaryDirectory() as tmp:
            design=Path(tmp)/"design.tsv"
            design.write_text("run_id\tframes\na\t6\na\t6\nb\t6\n")
            log=Path(tmp)/"run.log"
            row="a 12 910 Counter({'ok': 8, 'incomplete': 4})\n"
            event=dict(job=["016/scope_grid/score.py","all","--save"],event="start",log="run.log")
            def get(lines,events):
                log.write_bytes(lines.encode())
                output=io.StringIO()
                with contextlib.redirect_stdout(output):
                    live.grid_replay_status(design,log,event,events)
                return output.getvalue()
            self.assertIn("実行別の照合 1/2  グラフ 12/18",get(row+"b 6 32 Counter({",[event]))
            self.assertIn("再開中",get(row,[event,event]))
            self.assertIn("重複または件数",get(row+row,[event]))
            self.assertIn("重複または件数",get("a 6 120 Counter({'ok': 6})\n",[event]))

    def test_phase_filter(self):
        rows = [dict(task_id=k,state="finished",meta=dict(parent="link/G/P/image",phase=k))
                for k in ("main","relay")]
        result = self.render(rows,"order","main")
        self.assertIn("main G  1/1",result)
        self.assertNotIn("relay",result)

    def test_do_not_show_another_stages_response(self):
        rows = [dict(task_id=k,state="finished",stage=k) for k in ("Q","old")]
        for mode,subset in (("objects",None),("subset",{"Q"})):
            result = self.render(rows,mode,"Q",subset)
            self.assertIn("1/1",result)
            self.assertNotIn("old",result)

    def test_partial_registration_uses_signed_totals(self):
        cfg={"by_group":{"main/Q/F":1,"main/Q/P":5,"main/G/F":2,"dino/Q/P":8}}
        result=self.render([dict(task_id="a",state="finished",meta=dict(parent="link/Q/F/im",phase="main"))],
                           "order","main",config=cfg)
        self.assertIn("main Q  終端 1/6  登録 1/6",result)
        self.assertIn("main G  終端 0/2  登録 0/2",result)
        self.assertNotIn("100.0%",result)

    def test_crop_counts_changed_orders_by_model_once(self):
        rows=[dict(task_id="H05-Q-D-recrop/i/a+b",state=s) for s in ("planned","finished")]
        rows.append(dict(task_id="H05-G-mean-recrop/i/a+c",state="running"))
        result=self.render(rows,"crop",config={"changed_pairs":{"Q":1,"G":2}})
        self.assertIn("候補順 Q  1/1 (100.0%)",result)
        self.assertIn("候補順 G  終端 0/2  登録 1/2",result)

    def test_partial_duplicate_and_unrelated_lines(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            (p/"manifest.json").write_text(json.dumps(dict(config=dict(sources=[dict(id=i) for i in "ab"]))))
            (p/"log").write_bytes(b"Combinations Q a 30\nCombinations Q a 30\nCombinations G c 29\n"
                                  b"Solo inference G a 34\r\nCombinations Q b 30")
            self.assertEqual(live.image_counts(p,p/"log",["combineQ","combineG","soloG","soloAssemble"]),
                             {"combineQ":(1,2),"combineG":(0,2),"soloG":(1,2)})

    def test_core_source_counts_are_distinct_from_links_and_graphs(self):
        result=self.render([dict(task_id=k,state="finished") for k in
                           ("Q/joint/a","G/objects/b","D00/b/0","D00/b","link/G/P/b")],"core")
        for part in ("Qwen 画像・記述  1/1","Gemma 画像・記述  1/1","DINO 照会・集計  2/2","Gemma 関係  1/1"):
            self.assertIn(part,result)

    def test_link_registration_is_not_a_stable_total(self):
        rows=[dict(task_id="link/G/P/1",state="planned",unit_id="img")]
        for stamp in (None,"2026-12-15T14:59:59+00:00"):
            result=self.render(rows,"core",stage="linksG",snapshot=stamp)
            self.assertIn("合計は未確定",result)
            self.assertIn("登録 1（追加あり）",result)
            self.assertNotIn("残り",result)
            self.assertNotIn("対象画像",result)

    def test_distinct_finished_images_after_registration(self):
        rows=[dict(task_id=f"link/Q/P/{j}",state=v,unit_id=k) for j,(k,v) in
              enumerate([("a","finished"),("b","finished"),("b","running"),("a","reused")])]
        result=self.render(rows,"core",stage="linksQ",snapshot="2026-12-15T15:00:01+00:00")
        self.assertIn("3/4 (75.0%)",result)
        self.assertIn("対象画像 1/2枚",result)
        self.assertNotIn("未確定",result)

    def test_scoped_inventory_counts_only_output_keys(self):
        result=self.render([dict(task_id="graph/1",state="finished"),
                            dict(task_id="call/2",state="finished")],"scoped",inventory=["graph/1","graph/2"])
        self.assertIn("追加試験の出力  終端 1/2",result)
        self.assertIn("出力以外の処理  現時点の終端 1",result)

    def test_inventory_limits_to_current_model_and_distinguishes_empty(self):
        cfg=dict(arms=["order","list"],sources=[{},{}])
        ids=["Q-order/i","Q-list/i","G-order/i"]
        result=self.render([dict(task_id=k,state="finished") for k in ids],"inventory","Q",config=cfg,
                           predictions=[dict(task_id=k,nodes=[],outcome="ok") for k in ids[:1]])
        self.assertIn("Q-order  終端 1/2",result)
        self.assertIn("うち物体なし 1",result)
        self.assertNotIn("G-order",result)

    def test_vocabulary_registered_totals(self):
        cfg=dict(sources=[{},{}],queries={"group":["a. b."],"one":["a.","b."]})
        result=self.render([dict(task_id="group/a/0",state="finished")],"vocabulary",config=cfg)
        self.assertIn("追加語 group  終端 1/2",result)
        self.assertIn("追加語 one  終端 0/4",result)

    def test_previous_check_is_not_new_invocation(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            event=dict(job=["extra","dev","dev","combineG"],utc="2026-12-16T00:00:00+00:00",event="start")
            for dt,expected in (("2026-12-15T23:59:59+00:00",True),("2026-12-16T00:00:09+00:00",False)):
                (p/"checks.jsonl").write_text(json.dumps(dict(stage="combineG",utc=dt))+"\n")
                output=io.StringIO()
                with contextlib.redirect_stdout(output):
                    live.extra_status(p,event)
                self.assertEqual("開始記録前" in output.getvalue(),expected)


    def test_recognition_routing(self):
        for command,name in ((["scene","scene-v1","Q","G"],"scene-v1"),
                             (["016/household_run.py","common","Q","G"],"household-common-v1"),
                             (["016/storage_run.py","storage-v1","Q","G"],"storage-v1"),
                             (["recognize","public-v1","public","all","Q","G"],"public-v1")):
            folder,stages=live.recognition_job(command)
            self.assertEqual(folder.name,name)
            self.assertEqual(stages,["Q","G"])
        self.assertIn("scene_probe",live.recognition_job(["scene","scene-v1","D"])[0].parts)
        for job in (["scene","../outside","Q"],["016/storage_run.py","x","prepare"],["extra","other","G"]):
            self.assertIsNone(live.recognition_job(job))

    def image_report(self,stage,records,age=0,started=True,event="start"):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            t0=live.datetime.fromisoformat("2026-12-26T05:00:00+00:00")
            def at(s):
                return (t0+live.timedelta(seconds=s)).isoformat()
            check=dict(stage=stage,event="start",utc=at(1 if started else -99))
            (p/"checks.jsonl").write_text(json.dumps(check)+"\n")
            with (p/"tasks.jsonl").open("w") as f:
                for unit,method,state,s in records:
                    print(json.dumps(dict(unit_id=unit,task_id=f"{method}/{unit}",state=state,
                                          utc=at(s),outcome="ok" if state=="finished" else None)),file=f)
                f.write('{"task_id":')
            out=io.StringIO()
            with contextlib.redirect_stdout(out):
                live.recognition_status(p,[stage],dict(event=event,utc=at(0)),
                                        t0+live.timedelta(seconds=80+age))
            return out.getvalue()

    def test_images_complete_and_elapsed(self):
        records=[(i,c,"finished",10*i) for i in range(1,7) for c in ("R0-Q","R1-Q")]
        records+=[(7,"R0-Q","finished",70),(7,"R1-Q","running",75)]
        text=self.image_report("Q",records)
        self.assertIn("13/14",text)
        self.assertIn("6/7枚",text)
        self.assertIn("10.0秒/枚",text)
        self.assertIn("処理中 R1-Q/7",text)
        for options in (dict(age=350),dict(started=False),dict(event="error")):
            self.assertNotIn("現段階だけの概算",self.image_report("Q",records,**options))

    def test_partial_and_missing(self):
        methods=live.stage_methods("verifyG")
        records=[(1,c,"upstream_failed" if c.startswith("R6") else "finished",30) for c in methods]
        records+=[(2,c,"planned",0) for c in methods[:-1]]
        text=self.image_report("verifyG",records)
        self.assertIn("1/2枚",text)
        self.assertIn("終端 4/8",text)
        self.assertIn("upstream_failed=2",text)
        self.assertNotIn("概算",text)

    def test_detector_counts(self):
        records=[(1,f"D/{k}","finished",k+1) for k in range(5)]
        records+=[(1,k,"finished",10) for k in live.stage_methods("D")[1:]]
        text=self.image_report("D",records)
        self.assertIn("9/9",text)
        self.assertIn("1/1枚",text)


if __name__=="__main__":
    unittest.main()
