"""Ensure context exhaustion, HTTP errors and configured output limits remain distinct."""
from unittest import TestCase,main

from stage_index import limit_reason

class Limit(TestCase):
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

if __name__=="__main__":main()
