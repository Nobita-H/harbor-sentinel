"""Run independent synthetic scenarios with identical inputs per policy."""
import sys, csv, json, html
from pathlib import Path
from dataclasses import asdict, replace
from math import ceil, hypot
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"src"/"scheduling"))
from dispatch import Job,UAV,dispatch,feedback_job,option,travel

def scenario(name):
    jobs=[Job("A01",31,37,19,85),Job("B01",73,38,20,90),
          Job("A02",24,46,17,137),Job("B02",81,45,18,143),
          Job("P01",48,18,13,120,"patrol"),
          Job("P02",48,80,13,160,"patrol")]
    fleet=[UAV("U1",7,29),UAV("U2",93,29)]
    feedback=[dict(original="A01",id="A03",status="rejected",duration=17,
                   deadline=133,x=34,y=39,delay=0,earliest=55,reason="glare")]
    if name!="S01": jobs.append(Job("P03",25,75,12,190,"patrol"))
    if name=="S03":
        jobs=[replace(j,deadline=90) if j.id=="P01" else j for j in jobs]
    if name=="S04":
        # Designed cross-aircraft test: U1 takes original, delayed quality feedback
        # arrives while other tasks may be in progress.
        jobs=[Job("A01",15,29,10,50),Job("A02",14,65,25,115),
              Job("B01",83,29,10,60),Job("B02",80,42,12,100),
              Job("P01",48,18,13,155,"patrol"),
              Job("P02",48,80,13,190,"patrol"),
              Job("P03",25,75,12,220,"patrol")]
        feedback=[dict(original="A01",id="A03",status="rejected",duration=12,
                       deadline=135,x=18,y=32,delay=30,earliest=0,
                       reason="nearby alternate viewpoint after glare")]
    if name=="S05": fleet[0].budget=125
    return jobs,fleet,feedback

def run(name,policy):
    jobs,fleet,rules=scenario(name)
    initial=[asdict(u) for u in fleet]
    alljobs={j.id:j for j in jobs}; pending=list(jobs)
    done={}; owner={}; segments=[]; events=[]; rejected=set(); scheduled=[]
    now=0
    while now<=240:
        for u in fleet:
            if u.target and u.ready<=now:
                j=u.target; u.x,u.y=j.x,j.y; u.target=None
                done[j.id]=now; owner[j.id]=u.id
                events.append(dict(time=now,event="complete",job=j.id,uav=u.id,reason="on time"))
                for rule in rules:
                    if rule["original"]==j.id:
                        scheduled.append((max(now+rule["delay"],rule["earliest"]),rule))
        for due,rule in scheduled[:]:
            if due<=now:
                scheduled.remove((due,rule))
                j=feedback_job(alljobs[rule["original"]],rule,now,alljobs)
                alljobs[j.id]=j; pending.append(j); rejected.add(j.parent)
                events.append(dict(time=now,event="feedback",job=j.id,uav=owner[j.parent],reason=rule["reason"]))
        available=[j for j in pending if j.release<=now]
        if available and any(u.target is None for u in fleet):
            forecast=[r for r in rules if r["id"] not in alljobs] if policy=="reserved" else []
            for i,j in dispatch(policy,fleet,available,now,forecast,done):
                u=fleet[i]
                nxt,dist=option(u,(u.x,u.y,now,u.spent),j)
                x,y,finish,cost=nxt
                old=owner.get(j.parent,"")
                reason="nearest feasible" if policy=="nearest" else "joint feasible future coverage"
                if old and old!=u.id:
                    reason+="; cross-UAV reshoot from "+old
                    events.append(dict(time=now,event="handoff",job=j.id,uav=u.id,reason=reason))
                segments.append(dict(uav=u.id,job=j.id,kind=j.kind,start=now,
                    travel=dist,duration=j.duration,finish=finish,deadline=j.deadline,
                    x0=u.x,y0=u.y,x1=x,y1=y,spent=cost,budget=u.budget,
                    return_time=ceil(hypot(x-u.home[0],y-u.home[1])),reason=reason))
                events.append(dict(time=now,event="dispatch",job=j.id,uav=u.id,reason=reason))
                pending.remove(j);u.target=j;u.ready=finish;u.spent=cost
        times=[u.ready for u in fleet if u.target and u.ready>now]
        times += [t for t,r in scheduled if t>now]
        times += [j.release for j in pending if j.release>now]
        if not times: break
        now=min(times)
    for j in pending:
        events.append(dict(time=now,event="unserved",job=j.id,uav="",reason="no feasible remaining assignment"))
    inspection=[j for j in jobs if j.kind=="inspection"]
    passed=sum(j.id in done and (j.id not in rejected or
               any(k.parent==j.id and k.id in done for k in alljobs.values())) for j in inspection)
    patrol=[j for j in jobs if j.kind=="patrol"]
    missed=[j.id for j in patrol if j.id not in done]
    reshoots=[j for j in alljobs.values() if j.kind=="reshoot"]
    metrics=dict(scenario=name,policy=policy,inspection_pass=passed,inspection_total=len(inspection),
                 patrol_pass=len(patrol)-len(missed),patrol_total=len(patrol),
                 missed_patrol=";".join(missed),reshoot_requested=len(reshoots),
                 reshoot_done=sum(j.id in done for j in reshoots),
                 handoffs=sum(e["event"]=="handoff" for e in events),
                 travel=sum(s["travel"] for s in segments),
                 last_finish=max(done.values(),default=0),
                 all_done=len(done)==len(alljobs))
    return dict(metrics=metrics,segments=segments,events=events,
                jobs=[asdict(j) for j in alljobs.values()],initial=initial)

def csvout(path,rows):
    if not rows: return
    with path.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def diagram(path,result):
    # Diagram only: XY points and straight simulated transfer links.
    def xy(x,y): return 55+6*x,580-6*y
    parts=['<svg xmlns="http://www.w3.org/2000/svg" width="720" height="640" viewBox="0 0 720 640">',
           '<rect width="720" height="640" fill="#f8fafb"/>',
           '<text x="30" y="30" font-size="20" fill="#20364b">Harbor Sentinel | Synthetic task map</text>',
           '<rect x="45" y="65" width="610" height="530" rx="15" fill="#e2f0f4"/>']
    for x,y,label in [(30,42,"Vessel A"),(77,42,"Vessel B")]:
        a,b=xy(x,y)
        parts.append(f'<rect x="{a-28}" y="{b-24}" width="56" height="48" rx="12" fill="#becbd2"/><text x="{a}" y="{b+38}" text-anchor="middle" font-size="12">{label}</text>')
    colors={"U1":"#a46a28","U2":"#167a89"}
    for s in result["segments"]:
        x,y=xy(s["x0"],s["y0"]);a,b=xy(s["x1"],s["y1"])
        parts.append(f'<path d="M{x} {y}L{a} {b}" stroke="{colors[s["uav"]]}" stroke-width="2.5" stroke-dasharray="7 4" fill="none"/>')
    for j in result["jobs"]:
        x,y=xy(j["x"],j["y"])
        parts.append(f'<circle cx="{x}" cy="{y}" r="5" fill="#20364b"/><text x="{x+8}" y="{y-8}" font-size="12">{html.escape(j["id"])}</text>')
    for u in result["initial"]:
        x,y=xy(u["x"],u["y"])
        parts.append(f'<circle cx="{x}" cy="{y}" r="8" fill="{colors[u["id"]]}"/><text x="{x}" y="{y+20}" text-anchor="middle" font-size="12">{u["id"]}</text>')
    parts.append('<text x="30" y="620" font-size="12">Synthetic coordinates; not safe flight routes. U1 amber, U2 teal.</text></svg>')
    path.write_text("".join(parts),encoding="utf-8")

def timeline(path,result):
    p=['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="230" viewBox="0 0 1000 230">',
       '<rect width="1000" height="230" fill="#f8fafb"/>',
       '<text x="24" y="26" font-size="19">Task timeline | '+result["metrics"]["scenario"]+' / '+result["metrics"]["policy"]+'</text>']
    for t in range(0,241,20):
        x=100+3.6*t
        p.append(f'<path d="M{x} 48V175" stroke="#d8e0e4"/><text x="{x}" y="193" font-size="11" text-anchor="middle">{t}</text>')
    for i,u in enumerate(("U1","U2")):
        y=70+60*i
        p.append(f'<text x="24" y="{y+18}" font-size="14">{u}</text>')
        for s in result["segments"]:
            if s["uav"]!=u: continue
            x=100+3.6*s["start"];w=3.6*s["travel"];d=3.6*s["duration"]
            c={"inspection":"#237e90","patrol":"#689c7b","reshoot":"#ce8b37"}[s["kind"]]
            p.append(f'<rect x="{x}" y="{y}" width="{w}" height="26" fill="#a7c6d3"/><rect x="{x+w}" y="{y}" width="{d}" height="26" fill="{c}"/><text x="{x+w+d/2}" y="{y-4}" text-anchor="middle" font-size="11">{s["job"]}</text>')
    p.append('<text x="100" y="217" font-size="12">Time (s) | light blue: travel; teal: inspection; green: patrol; orange: reshoot</text></svg>')
    path.write_text("".join(p),encoding="utf-8")

def main():
    out=ROOT/"outputs"/"scheduling"/"multi_scenario";out.mkdir(parents=True,exist_ok=True)
    results=[]
    for name in ("S01","S02","S03","S04","S05"):
        for policy in ("nearest","lookahead","reserved"):
            r=run(name,policy);results.append(r)
            tag=name+"_"+policy
            csvout(out/(tag+"_segments.csv"),r["segments"])
            csvout(out/(tag+"_events.csv"),r["events"])
            diagram(out/(tag+"_map.svg"),r)
            timeline(out/(tag+"_timeline.svg"),r)
            m=r["metrics"]
            print(f"{name} {policy:9} inspection {m['inspection_pass']}/{m['inspection_total']} patrol {m['patrol_pass']}/{m['patrol_total']} reshoot {m['reshoot_done']}/{m['reshoot_requested']} handoffs {m['handoffs']} travel {m['travel']}")
    csvout(out/"comparison.csv",[r["metrics"] for r in results])
    (out/"results.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")
    print(out)
if __name__=="__main__": main()
