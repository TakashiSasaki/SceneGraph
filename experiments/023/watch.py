"""Online suffix alarms for decoded response text. No network or cancellation side effects."""
from dataclasses import dataclass

LIMITS=(128,256,512,1024,2048)
STEP=16
MAX_PERIOD=256


def period(s,minimum=512):
    """Shortest period of the currently visible tail. Require four full periods."""
    if minimum<32:raise ValueError("minimum must be at least 32 characters")
    n=len(s)
    if n<minimum:return 0
    # A periodic suffix necessarily has another copy of this 16-character tail.
    # str.rfind also sees overlapping copies, including a single repeated character.
    start=n-16
    token=s[start:]
    stop=n-1
    while True:
        i=s.rfind(token,max(0,start-MAX_PERIOD),stop)
        if i<0:return 0
        p=start-i
        length=max(minimum,4*p)
        if length>n:return 0
        if s[n-length:n-p]==s[n-length+p:]:return p
        stop=i+15


@dataclass(frozen=True)
class Alert:
    minimum:int
    at:int
    period:int


class Watch:
    """One instance per response. Feed only text deltas, never accumulated or encoded JSON."""
    def __init__(self,limits=(512,)):
        self.pending=sorted(set(limits))
        if not self.pending or any(type(m) is not int or not 32<=m<=65536 for m in self.pending):
            raise ValueError("invalid minimum length")
        self.bound=max(self.pending[-1],4*MAX_PERIOD)
        self.tail=""
        self.seen=0

    def feed(self,delta):
        if not isinstance(delta,str):raise TypeError("decoded text required")
        pos=0
        hits=[]
        while self.pending and pos<len(delta):
            n=min(STEP-self.seen%STEP,len(delta)-pos)
            self.tail=(self.tail+delta[pos:pos+n])[-self.bound:]
            self.seen+=n
            pos+=n
            if self.seen%STEP:continue
            # A match for a longer minimum implies a match for every shorter one.
            while self.pending:
                m=self.pending[0]
                p=period(self.tail,m)
                if not p:break
                hits.append(Alert(m,self.seen,p))
                self.pending.pop(0)
        self.seen+=len(delta)-pos
        return hits


def replay(text):
    watcher=Watch(LIMITS)
    return {hit.minimum:hit for hit in watcher.feed(text)}
