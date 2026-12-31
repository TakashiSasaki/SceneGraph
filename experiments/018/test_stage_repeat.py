"""An unavailable arm, an empty response and a matched failure must stay distinct."""
import io
import json
import unittest
import zipfile
from stage_repeat import pair,check,summarize,tsv,sha,select,fingerprints


class Comparison(unittest.TestCase):
    def test_real_pair_selection(self):
        first,second=select(938,1363,k4="sg021-tum-q-20270101-f1")
        self.assertEqual(first[1]["args"][:2],second[1]["args"][:2])
        self.assertEqual(first[1]["frames"],89)
        self.assertEqual(second[1]["audit"]["records"],150)
        with self.assertRaisesRegex(ValueError,"different registered"):
            select(938,938)

    def test_no_missing_values_as_matches(self):
        key=("frame","objects","name","1")
        missing=dict(run="r",attempt="a",input="a"*64,payload=None,text=None,finish=None,tokens=None,
                     outcome="http_error",http_response=None)
        failed=pair(key,missing,missing)
        self.assertEqual(failed["same_text"],"-")
        self.assertEqual(failed["same_outcome"],"1")
        empty=dict(missing,text=sha(b""),http_response="e"*64,tokens=0,finish="stop",outcome="invalid")
        rows=[pair(key,empty,dict(empty,http_response="f"*64)),pair(key,None,empty),failed]
        result=summarize(rows)
        self.assertEqual([result[k] for k in ("both","k4","text_compared","text_same","http_response_same")],
                         [2,1,1,1,0])
        c=dict(attempt="a",server="s",outcome="http_error",generated_tokens="",finish="-",response_sha256="-")
        def audit(data):return check(tsv(data),[{key:c}]*2,[{"s":"r"}]*2)
        self.assertEqual(audit([failed]),[failed])
        with self.assertRaises(ValueError):audit([failed,failed])
        with self.assertRaises(ValueError):audit([dict(failed,same_text="1")])

    def test_raw_message_integrity(self):
        def fixture(value):
            stream=io.BytesIO()
            prefix="raw/00/"+"0"*32+"/"
            response=json.dumps({"choices":[{"message":{"content":"text"}}]}).encode()
            h=sha(response)
            item=dict(request_sha256="r",outcome="ok",result=dict(text=value,response_sha256=h))
            with zipfile.ZipFile(stream,"w") as z:
                z.writestr(prefix+"input.json",b"{}")
                z.writestr(prefix+"response.bin",response)
                z.writestr(prefix+"output.json",json.dumps(item))
            with zipfile.ZipFile(stream) as z:
                return fingerprints(z,dict(attempt="0"*32,request_sha256="r",outcome="ok",
                                           response_sha256=h,server="s"),{"s":"run"})
        self.assertEqual(fixture("text")["text"],sha(b"text"))
        with self.assertRaisesRegex(ValueError,"message text"):fixture("changed")


if __name__=="__main__":unittest.main()
