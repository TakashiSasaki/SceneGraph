"""Online, advisory only. Feed the decoded assistant text, not the SSE envelope."""
from dataclasses import asdict
import json

from watch import Alert, MAX_PERIOD, STEP, period

LEVELS=(512,2048,3072)


class LabelWatch:
    """Track an unfinished literal JSON label. No matching across strings or objects."""
    def __init__(self):
        self.pending=list(LEVELS)
        self.seen=0
        self.quoted=False
        self.escape=False
        self.label=False
        self.key=""
        self.tail=""
        self.waiting=""   # expect colon or value after a literal "label" token
        self.bound=max(max(LEVELS),MAX_PERIOD*4)

    def feed(self,delta):
        if not isinstance(delta,str):raise TypeError("decoded text required")
        alerts=[]
        for char in delta:
            self.seen+=1
            if not self.quoted:
                if char=='"':
                    self.quoted=True
                    self.label=self.waiting=="value"
                    self.key=self.tail=""
                    self.waiting=""
                elif char==':' and self.waiting=="colon":self.waiting="value"
                elif char not in " \n\r\t":self.waiting=""
                continue
            if not self.escape and char=='"':
                self.waiting="colon" if not self.label and self.key=="label" else ""
                self.quoted=self.label=False
                self.tail=""
                continue
            self.escape=not self.escape and char=="\\"
            if not self.label:
                if len(self.key)<6:self.key+=char
                continue
            if not self.pending:continue
            self.tail=(self.tail+char)[-self.bound:]
            if self.seen%STEP:continue
            while self.pending:
                p=period(self.tail,self.pending[0])
                if not p:break
                alerts.append(Alert(self.pending.pop(0),self.seen,p))
        return alerts


def observe(events,notify,*,relations=False):
    """Pass through parsed chat completion chunks. Do not skip or close the response."""
    watcher=LabelWatch()
    if relations:
        from edge_watch import EdgeWatch
        edges=EdgeWatch()
    for chunk in events:
        for choice in chunk.get("choices",[]):
            if choice.get("index",0)!=0:raise ValueError("expected one choice")
            text=(choice.get("delta") or {}).get("content")
            if text:
                for alert in watcher.feed(text):notify(dict(kind="label",**asdict(alert)))
                if relations:
                    for alert in edges.feed(text):notify(dict(kind="edge",**asdict(alert)))
        yield chunk


if __name__=="__main__":
    import sys
    # One decoded chat chunk per line; output warnings only.
    for _ in observe((json.loads(line) for line in sys.stdin if line.strip()),
                     lambda alert:print(json.dumps(alert),flush=True)):
        pass
