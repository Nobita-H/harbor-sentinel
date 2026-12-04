# -*- coding: utf-8 -*-
"""航迹哨兵 技术3：可复现的两机两船调度与反馈补拍教学原型。
执行 python main.py：生成中文可交互指挥台、CSV、JSON。无需第三方依赖。
重要：坐标/耗时/续航均为模拟数据；直线路径不能作为实际飞行规划。
"""
from dataclasses import dataclass, asdict
from pathlib import Path
from math import hypot, ceil
import csv, json, itertools, sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "scheduling"))
from scheduler import choose_joint

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parents[1] / "outputs" / "scheduling"
OUT.mkdir(parents=True, exist_ok=True)
HORIZON = 240
SPEED = 1.0  # 假设的地图单位/秒
MAX_BUDGET = 250 # 教学模拟最大机时预算（含应急返航余量）
RETURN_RESERVE = 12

@dataclass
class Task:
    id: str
    ship: str
    part: str
    x: int
    y: int
    duration: int
    deadline: int
    release: int = 0
    category: str = "巡检"

@dataclass
class Drone:
    id: str
    x: int
    y: int
    home_x: int
    home_y: int
    spent: int = 0
    busy_until: int = 0
    active: str = ""

def scenario():
    tasks = [
        Task("A01", "A船", "右舷水尺", 31, 37, 19, 85),
        Task("B01", "B船", "右舷水尺", 73, 38, 20, 90),
        Task("A02", "A船", "船尾全景", 24, 46, 17, 137),
        Task("B02", "B船", "船首全景", 81, 45, 18, 143),
        Task("P01", "航道", "航道重访", 48, 18, 13, 120, category="巡航"),
        Task("P02", "岸线", "岸线重访", 48, 80, 13, 160, category="巡航"),
        Task("P03", "锚地", "锚地巡航", 25, 75, 12, 190, category="巡航"),
        Task("A03", "A船", "反光补拍", 34, 39, 17, 133, release=55)
    ]
    drones=[Drone("无人机1", 7, 29, 7, 29), Drone("无人机2", 93, 29, 93, 29)]
    return tasks, drones

def fly(d,t):
    return ceil(hypot(d.x-t.x,d.y-t.y)/SPEED)

def feasible(d,t):
    home = ceil(hypot(t.x-d.home_x, t.y-d.home_y)/SPEED)
    return d.spent + fly(d,t)+t.duration+home+RETURN_RESERVE <= MAX_BUDGET

def choose(policy,free,pending,now,drones,tasks):
    if policy=="联合评分":
        return choose_joint(free,pending,now,drones,tasks,SPEED,MAX_BUDGET,RETURN_RESERVE,HORIZON)
    # 基线：逐机选距离最近、满足返航余量的任务。
    if policy=="就近分船":
        rest=pending[:]
        picks=[]
        for d in sorted(free,key=lambda x:x.id):
            valid=[t for t in rest if feasible(d,t)]
            if valid:
                t=min(valid,key=lambda x:(fly(d,x),x.id))
                picks.append((d,t));rest.remove(t)
        return picks
    # 对两架空闲机做联合枚举，一次决定当前派发任务，不是全时域全局最优。
    # 同时考虑任务截止时间、转场时间、航道/岸线重访任务。
    # 明确保留算法可能表现不佳的情况，不能声称普遍优于基线。
    best=(-float("inf"),[])
    choices=pending+[None]
    for combo in itertools.product(choices,repeat=len(free)):
        ids=[t.id for t in combo if t is not None]
        if len(ids)!=len(set(ids)):continue
        if any(t is not None and not feasible(d,t) for d,t in zip(free,combo)):continue
        score=0.
        for d,t in zip(free,combo):
            if t is None:continue
            transit=fly(d,t)
            slack=t.deadline-now-transit-t.duration
            score += (220 if slack>=0 else -180-6*abs(slack)) - transit*1.5
            score += min(80, 100/max(1,slack+15)*30) if slack>=0 else 0
            if t.category=="巡检":score+=12
        if score>best[0]:
            best=(score,[(d,t) for d,t in zip(free,combo) if t is not None])
    return best[1]

def run(policy):
    tasks,drones=scenario()
    state={t.id:"待执行" for t in tasks}
    state["A03"]="未触发"
    log=[];segments=[];done={}
    feedback_done=False
    for now in range(HORIZON+1):
        for d in drones:
            if d.active and d.busy_until==now:
                t=next(x for x in tasks if x.id==d.active)
                d.x,d.y=t.x,t.y
                done[t.id]=now
                state[t.id]="已完成" if now<=t.deadline else "超时完成"
                log.append({"时间":now,"事件":"任务完成","无人机":d.id,
                            "任务":t.id,"说明":f"{t.part}，{'按时' if now<=t.deadline else '超时'}，完成于{now}秒"})
                d.active=""
        # 质量反馈不可早于原图完成；先产生原图再允许补拍。
        if now>=55 and "A01" in done and not feedback_done:
            feedback_done=True
            state["A03"]="待执行"
            log.append({"时间":now,"事件":"质量反馈","无人机":"岸端复核","任务":"A03",
                        "说明":"模拟：A船A01水尺原图反光不可读，判为退回；A03补拍任务开放"})
        free=[d for d in drones if not d.active]
        pending=[t for t in tasks if state[t.id]=="待执行" and t.release<=now]
        if free and pending:
            for d,t in choose(policy,free,pending,now,drones,tasks):
                distance=fly(d,t)
                finish=now+distance+t.duration
                state[t.id]="执行中"
                d.busy_until=finish; d.active=t.id
                d.spent+=distance+t.duration
                segments.append({
                    "无人机":d.id,"任务":t.id,"任务名称":t.part,"类别":t.category,
                    "起始x":d.x,"起始y":d.y,"目标x":t.x,"目标y":t.y,
                    "派发秒":now,"飞行秒":distance,"拍摄秒":t.duration,
                    "预计完成秒":finish,"截止秒":t.deadline})
                log.append({"时间":now,"事件":"任务分配","无人机":d.id,"任务":t.id,
                            "说明":f"{t.part}；转场{distance}秒，拍摄{t.duration}秒，预计{finish}秒完成，截止{t.deadline}秒；{'预计按时' if finish<=t.deadline else '预计超时'}"})
        if len(done)==len(tasks):break
    # A01为已拍但被退回的原片，不能计入最终合格巡检项。
    inspection=[t for t in tasks if t.category=="巡检" and t.id!="A01"]
    patrol=[t for t in tasks if t.category=="巡航"]
    metrics={
        "策略":policy,
        "按时合格巡检任务":sum(t.id in done and done[t.id]<=t.deadline for t in inspection),
        "巡检总任务":len(inspection),
        "超时或漏巡分段":sum(t.id not in done or done[t.id]>t.deadline for t in patrol),
        "巡航总分段":len(patrol),
        "退回原图数":int(feedback_done),
        "补拍按时":bool("A03" in done and done["A03"]<=next(t.deadline for t in tasks if t.id=="A03")),
        "总转场时间(秒)":sum(s["飞行秒"] for s in segments),
        "已完成任务数":len(done),
        "最后任务完成时间(秒)":max(done.values()) if done else 0,
        "全部完成时间(秒)":max(done.values()) if len(done)==len(tasks) else None
    }
    return {"metrics":metrics,"events":log,"segments":segments,"tasks":[asdict(t) for t in tasks]}

def save_csv(name,rows,fieldnames):
    with (OUT/name).open("w",newline="",encoding="utf-8-sig") as f:
        w=csv.DictWriter(f,fieldnames=fieldnames);w.writeheader();w.writerows(rows)

def main():
    results={policy:run(policy) for policy in ["就近分船","联合评分"]}
    for policy,r in results.items():
        save_csv(policy+"_调度日志.csv",r["events"],["时间","事件","无人机","任务","说明"])
        save_csv(policy+"_航线排程.csv",r["segments"],list(r["segments"][0]))
    compare=[r["metrics"] for r in results.values()]
    save_csv("两种策略对照.csv",compare,list(compare[0]))
    (OUT/"完整模拟数据.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")
    template=(ROOT/"dashboard_template.html").read_text(encoding="utf-8")
    rendered=template.replace("/*__SIM_DATA__*/",json.dumps(results,ensure_ascii=False))
    (OUT/"打开我_中文调度指挥台.html").write_text(rendered,encoding="utf-8")
    print("=== 航迹哨兵 | 技术3中文调度实验 ===")
    for x in compare:
        print(f"{x['策略']}: 按时巡检 {x['按时合格巡检任务']}/{x['巡检总任务']}；"
              f"漏巡或超时 {x['超时或漏巡分段']}/{x['巡航总分段']}；"
              f"转场 {x['总转场时间(秒)']}秒；补拍按时 {x['补拍按时']}")
    print("\n打开以下文件查看交互演示：")
    print(OUT/"打开我_中文调度指挥台.html")
    print("注意：A01原图已退回，不算合格任务；A03补拍才算可复核任务。")
    print("提示：这是模拟演示，不能代表真实飞行或港区实测性能。")

if __name__=="__main__":main()
