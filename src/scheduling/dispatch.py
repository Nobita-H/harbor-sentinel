"""Small-instance synthetic UAV task scheduling; not flight control."""
from dataclasses import dataclass
from functools import lru_cache
from math import ceil, hypot

@dataclass(frozen=True)
class Job:
    id: str
    x: int
    y: int
    duration: int
    deadline: int
    kind: str = "inspection"
    release: int = 0
    parent: str = ""

@dataclass
class UAV:
    id: str
    x: int
    y: int
    budget: int = 250
    spent: int = 0
    ready: int = 0
    target: Job = None
    home: tuple = None
    def __post_init__(self):
        self.home = (self.x,self.y)

def travel(x,y,job):
    return ceil(hypot(x-job.x,y-job.y))

def option(u, state, job, horizon=240):
    x,y,ready,spent=state
    start=max(ready,job.release)
    transit=travel(x,y,job)
    finish=start+transit+job.duration
    cost=spent+transit+job.duration
    back=ceil(hypot(job.x-u.home[0],job.y-u.home[1]))
    if finish>min(job.deadline,horizon) or cost+back+12>u.budget:
        return None
    return (job.x,job.y,finish,cost),transit

def dispatch(policy, fleet, pending, now, contingencies=(), known_done=None):
    # Busy aircraft are included in future planning, but never interrupted.
    states=tuple((u.target.x,u.target.y,u.ready,u.spent) if u.target
                 else (u.x,u.y,now,u.spent) for u in fleet)
    if policy=="nearest":
        picks=[]; left=list(pending)
        for i,u in enumerate(fleet):
            if u.target: continue
            valid=[j for j in left if option(u,states[i],j)]
            if valid:
                j=min(valid,key=lambda j:(travel(u.x,u.y,j),j.id))
                picks.append((i,j)); left.remove(j)
        return picks
    # Optional declared contingency assumptions, not actual feedback events.
    # Forecast jobs can influence a plan but cannot be dispatched before release.
    available={j.id for j in pending}
    pending=list(pending)
    rules={r["id"]:r for r in contingencies}
    parents={r["original"] for r in contingencies}
    parent_ids=tuple(sorted(parents))
    known_done=known_done or {}
    triggers=tuple(known_done.get(pid,next((u.ready for u in fleet
                   if u.target and u.target.id==pid),-1)) for pid in parent_ids)
    for r in contingencies:
        if r["id"] not in available:
            pending.append(Job(r["id"],r["x"],r["y"],r["duration"],r["deadline"],
                               "reshoot",0,r["original"]))
    @lru_cache(None)
    def search(states, remaining, triggers):
        best=(0,0,0,-max(s[2] for s in states)); path=()
        for i,u in enumerate(fleet):
            for k in remaining:
                j=pending[k]
                state=states[i]
                if j.id in rules:
                    r=rules[j.id]
                    trigger=triggers[parent_ids.index(j.parent)]
                    if trigger<0: continue
                    state=(state[0],state[1],max(state[2],trigger+r["delay"],r["earliest"]),state[3])
                o=option(u,state,j)
                if o is None: continue
                nxt,dist=o
                ss=list(states); ss[i]=nxt
                tt=list(triggers)
                if j.id in parents: tt[parent_ids.index(j.id)]=nxt[2]
                score,tail=search(tuple(ss),tuple(q for q in remaining if q!=k),tuple(tt))
                candidate=(score[0]+1,score[1]+int(j.kind=="patrol"),
                           score[2]-dist,score[3])
                if candidate>best:
                    best,path=candidate,((i,k),)+tail
        return best,path
    _,path=search(states,tuple(range(len(pending))),triggers)
    picks=[]; used=set()
    for i,k in path:
        if i not in used and fleet[i].target is None and pending[k].id in available:
            picks.append((i,pending[k]))
        used.add(i)
    return picks

def feedback_job(original, event, now, existing):
    """Translate a rejected original into a new job; duplicate IDs rejected."""
    if event["original"]!=original.id or event["status"]!="rejected":
        raise ValueError("invalid feedback")
    if event["id"] in existing:
        raise ValueError("duplicate feedback job")
    return Job(event["id"],event.get("x",original.x),event.get("y",original.y),
               event["duration"],event["deadline"],"reshoot",now,original.id)
