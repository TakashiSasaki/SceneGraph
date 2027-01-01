"""Stream the opening edges array, counting completed directed triples, as in 016."""
from collections import Counter
from dataclasses import dataclass
import json


@dataclass(frozen=True)
class EdgeAlert:
    at:int
    copies:int
    minimum_text:int


class EdgeWatch:
    """For a single chat choice. Suppress any text from the notifications."""
    def __init__(self):
        self.seen=0
        self.state="head"
        self.buffer=""
        self.quoted=False
        self.escape=False
        self.depth=0
        self.counts=Counter()
        self.maximum=0
        self.pending=[(4,0),(8,0),(16,0),(8,3072)]

    def consume(self,c):
        if self.state=="done":return
        if self.state=="head":
            if c in " \n\r\t" and len(self.buffer) in (0,1,8,9):return
            expected='{"edges":['
            if c!=expected[len(self.buffer)]:
                self.state="done"
                return
            self.buffer+=c
            if self.buffer==expected:
                self.state="next"
                self.buffer=""
            return
        if self.state=="comma":
            if c in " \n\r\t":return
            self.state="next" if c=="," else "done"
            return
        if self.state=="next":
            if c in " \n\r\t":return
            if c!="{":
                self.state="done"
                return
            self.state="object"
        self.buffer+=c
        if self.quoted:
            if not self.escape and c=='"':self.quoted=False
            self.escape=not self.escape and c=="\\"
        elif c=='"':self.quoted=True
        elif c=="{":self.depth+=1
        elif c=="}":
            self.depth-=1
            if self.depth==0:
                try:item=json.loads(self.buffer)
                except (ValueError,RecursionError):
                    self.state="done"
                    return
                fields=("subject_id","predicate","object_id")
                if not isinstance(item,dict) or set(item)!=set(fields) or any(not isinstance(item[k],str) for k in fields):
                    self.state="done"
                    return
                triple=tuple(item[k] for k in fields)
                self.counts[triple]+=1
                self.maximum=max(self.maximum,self.counts[triple])
                self.buffer=""
                self.state="comma"

    def feed(self,text):
        if not isinstance(text,str):raise TypeError("decoded text required")
        result=[]
        for i,c in enumerate(text):
            if not self.pending or (self.state=="done" and self.maximum<8):
                self.seen+=len(text)-i
                break
            self.seen+=1
            self.consume(c)
            if self.maximum and (c=="}" or self.seen==3072):
                for threshold,floor in self.pending.copy():
                    if self.maximum>=threshold and self.seen>=floor:
                        self.pending.remove((threshold,floor))
                        result.append(EdgeAlert(self.seen,threshold,floor))
        return result
