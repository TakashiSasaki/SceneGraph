"""Ensure context exhaustion, HTTP errors and configured output limits remain distinct."""
from unittest import TestCase,main

from stage_index import limit_reason,attempt_history,failure_counts
from stage_pairs import paired

class Limit(TestCase):
    def test_failed_request_retried_in_next_interval(self):
        failed=dict(task="test",attempt="a",number="1",outcome="failed",duration_s="240.14218",
                    request_sha256="same",server="-",generated_tokens="")
        retry=dict(failed,attempt="b",number="2",outcome="truncated",duration_s="102.97",generated_tokens="4096")
        attempt_history([failed,retry])
        self.assertEqual(limit_reason(failed,dict(slots={})),"failed")
        self.assertEqual(limit_reason(retry,dict(slots={})),"max_tokens")
        self.assertEqual(failure_counts([failed]),dict(new_failed=1,new_failed_s=240.1422,new_retries=0))
        self.assertEqual(failure_counts([retry]),dict(new_failed=0,new_failed_s=0,new_retries=1))
        with self.assertRaisesRegex(ValueError,"attempt numbering"):attempt_history([retry])
        with self.assertRaisesRegex(ValueError,"retry request"):
            attempt_history([failed,dict(retry,request_sha256="changed")])

    def setUp(self):
        self.r=dict(server="G-example",attempt="one",response_sha256="digest",outcome="truncated",
                    prompt_tokens="7839",generated_tokens="353",finish="length")
        self.meta=dict(slots={"G-example":8192},http_errors={})

    def test_identification(self):
        self.assertEqual(limit_reason(self.r,self.meta),"context_limit")
        self.r["prompt_tokens"]="7800"
        self.assertEqual(limit_reason(self.r,self.meta),"other_truncation")
        self.r.update(prompt_tokens="4096",generated_tokens="4096")
        self.assertEqual(limit_reason(self.r,self.meta),"max_tokens")
        self.r.update(outcome="ok",finish="stop")
        self.assertEqual(limit_reason(self.r,self.meta),"ok")

    def test_http(self):
        self.r.update(prompt_tokens="",generated_tokens="",outcome="http_error",finish="-")
        e=dict(status=400,n_prompt_tokens=8419,n_ctx=8192,response="digest")
        self.meta["http_errors"]["one"]=e
        self.assertEqual(limit_reason(self.r,self.meta),"prompt_overflow")
        e["n_prompt_tokens"]=8192
        self.assertEqual(limit_reason(self.r,self.meta),"http_other")
        e["status"]=429
        self.assertEqual(limit_reason(self.r,self.meta),"http_other")
        e["response"]="altered"
        with self.assertRaisesRegex(ValueError,"identity"):limit_reason(self.r,self.meta)

    def test_same_frames(self):
        graph=dict(frame_id="a:1",sha256="a"*64,clip_id="a",t_ms=31,outcome="ok",nodes=[])
        calls=[dict(duration_s="1",generated_tokens="4096",repeat_period_at_limit="9",predicted_ms="800")]
        def frame():return ({"local":dict(graph),"global":dict(graph,outcome="incomplete")},calls)
        data=dict(Q={"a_1":frame(),"a_2":frame()},G={"a_1":frame()})
        rows=list(paired(data))
        self.assertEqual([(r["frame"],r["ok"],r["limit_calls"],r["nonempty"]) for r in rows],
                         [("a_1",1,1,0)]*2)
        data["G"]["a_1"][0]["local"]["sha256"]="b"*64
        with self.assertRaisesRegex(ValueError,"different source"):list(paired(data))

if __name__=="__main__":main()
