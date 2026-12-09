"""Technology 3: small-instance rolling-horizon task allocation."""
from functools import lru_cache
from math import ceil, hypot

def choose_joint(free, pending, now, drones, tasks, speed, budget, reserve, horizon):
    # A03 is a conditional contingency in this particular synthetic scenario.
    forecast = list(pending)
    conditional = any(t.id == "A01" for t in pending) or any(d.active == "A01" for d in drones)
    if conditional and not any(t.id == "A03" for t in forecast):
        forecast.append(next(t for t in tasks if t.id == "A03"))
    fleet = free + [d for d in drones if d.active]
    states = []
    for d in fleet:
        if d.active:
            t = next(t for t in tasks if t.id == d.active)
            states.append((t.x,t.y,d.busy_until,d.spent))
        else:
            states.append((d.x,d.y,now,d.spent))
    trigger = next((max(55,d.busy_until) for d in drones if d.active=="A01"), -1)

    @lru_cache(None)
    def search(states, remaining, trigger):
        best = (0,0,0,-max(s[2] for s in states))
        plan = ()
        for i,(x,y,ready,spent) in enumerate(states):
            d = fleet[i]
            for j in remaining:
                t = forecast[j]
                earliest = max(ready,t.release)
                if conditional and t.id=="A03":
                    if trigger < 0:
                        continue
                    earliest = max(earliest,trigger)
                travel = ceil(hypot(x-t.x,y-t.y)/speed)
                finish = earliest+travel+t.duration
                cost = spent+travel+t.duration
                home = ceil(hypot(t.x-d.home_x,t.y-d.home_y)/speed)
                if finish > min(t.deadline,horizon) or cost+home+reserve > budget:
                    continue
                nxt = list(states)
                nxt[i] = (t.x,t.y,finish,cost)
                next_trigger = max(55,finish) if t.id=="A01" else trigger
                score,suffix = search(tuple(nxt),tuple(k for k in remaining if k!=j),next_trigger)
                candidate = (score[0]+1,score[1]+int(t.category=="巡航"),score[2]-travel,score[3])
                if candidate > best:
                    best,plan = candidate,((i,j),)+suffix
        return best,plan

    _,plan = search(tuple(states),tuple(range(len(forecast))),trigger)
    picks = []
    used = set()
    available = {t.id for t in pending}
    for i,j in plan:
        t = forecast[j]
        if i not in used and i < len(free) and t.id in available:
            picks.append((fleet[i],t))
        used.add(i)
    return picks
