"""Динамическая графовая модель логистической организации."""
from collections import deque
import itertools
import random
import math
import statistics

NODES = ('intake','north','south','pack','delivery')
LABELS = dict(zip(NODES+('done',), ('Приём заказов','Склад Север','Склад Юг','Упаковка','Доставка','Выполнено')))
EDGES = [('intake','north'),('intake','south'),('north','pack'),('south','pack'),('pack','delivery'),('delivery','done')]
BASE = (2,3,2,2,3)
RATE = (14,10,10,12,10)
STAFF = sum(BASE)
POLICIES = {'fixed':'Фиксированный штат', 'routing':'Гибкая маршрутизация', 'adaptive':'Маршрутизация + управление штатом'}


def poisson(rng, lam):
    # Метод Кнута: генерация целочисленного потока заказов.
    p, k, limit = 1.0, 0, math.exp(-lam)
    while p > limit:
        p *= rng.random(); k += 1
    return k-1


def arrivals_series(days=60, seed=42, demand=25, peak=1.6):
    rng = random.Random(seed)
    return [poisson(rng, demand*(peak if 18 <= d <= 35 else 1)) for d in range(1,days+1)]


def effective_rates(day, disruption=True):
    return (14, 4 if disruption and 25 <= day <= 34 else 10, 10, 12, 10)


def allocations(total=STAFF):
    # Все допустимые распределения: минимум один сотрудник на участок.
    for cuts in itertools.combinations(range(1,total), len(NODES)-1):
        yield tuple(b-a for a,b in zip((0,)+cuts,cuts+(total,)))

ALLOCS = list(allocations())


def choose_staff(queues, previous, rates):
    # Не более двух переводов сотрудников в сутки. Приоритет завершающим этапам.
    weights = (1.0, 1.1, 1.1, 1.25, 1.5)
    def score(a):
        moves = sum(abs(x-y) for x,y in zip(a,previous))//2
        served = sum(w*min(q,s*r) for w,q,s,r in zip(weights,queues,a,rates))
        return served - 1.5*moves
    feasible = [a for a in ALLOCS if sum(abs(x-y) for x,y in zip(a,previous)) <= 4]
    return max(feasible,key=lambda a:(score(a),-sum(abs(x-y) for x,y in zip(a,previous)),a))


def simulate(policy='adaptive', days=60, seed=42, demand=25, peak=1.6, disruption=True):
    if policy not in POLICIES or not 1<=days<=180 or not 1<=demand<=80 or not 1<=peak<=3:
        raise ValueError('Недопустимые параметры модели')
    arrivals = arrivals_series(days,seed,demand,peak)
    queues = {n:deque() for n in NODES}
    staff = BASE
    created, completed = {}, {}
    history = []
    next_id = 0
    for day,arr in enumerate(arrivals,1):
        for _ in range(arr):
            created[next_id]=day; queues['intake'].append(next_id); next_id+=1
        rates = effective_rates(day,disruption)
        start = [len(queues[n]) for n in NODES]
        old_staff = staff
        staff = choose_staff(start,staff,rates) if policy=='adaptive' else BASE
        cap = dict(zip(NODES,(a*b for a,b in zip(staff,rates))))
        # Дискретное время: выход участка сегодня поступает на следующий участок завтра.
        served = {n:[queues[n].popleft() for _ in range(min(len(queues[n]),cap[n]))] for n in NODES}
        flow = {f'{u}:{v}':0 for u,v in EDGES}
        def forward(u,v,orders):
            flow[f'{u}:{v}'] += len(orders)
            if v=='done':
                for oid in orders: completed[oid]=day
            else: queues[v].extend(orders)
        for oid in served['intake']:
            if policy=='fixed':
                target='north' if oid%5<3 else 'south'
            else:
                # Ожидаемая нагрузка в рабочих днях (учитывает уже распределённые заказы).
                target=min(('north','south'), key=lambda n:(len(queues[n])+1)/cap[n])
            forward('intake',target,[oid])
        for u,v in EDGES[2:]: forward(u,v,served[u])
        backlog = sum(map(len,queues.values()))
        assert len(created)==len(completed)+backlog
        assert sum(staff)==STAFF and min(staff)>=1
        history.append({'day':day,'arrivals':arr,'completed':len(served['delivery']),
                        'cumulative':len(completed),'backlog':backlog,
                        'queues':{n:len(queues[n]) for n in NODES},'staff':dict(zip(NODES,staff)),
                        'capacity':cap,'served':{n:len(served[n]) for n in NODES},'flow':flow,
                        'moves':sum(abs(x-y) for x,y in zip(staff,old_staff))//2})
    durations=[end-created[oid]+1 for oid,end in completed.items()]
    # SLA: доля заказов с истекшим к концу опыта шестидневным сроком, завершённых вовремя.
    mature=[oid for oid,start in created.items() if start+5<=days]
    timely=sum(oid in completed and completed[oid]-created[oid]+1<=6 for oid in mature)
    metrics={'arrived':len(created),'completed':len(completed),'backlog':history[-1]['backlog'],
             'completion_pct':100*len(completed)/max(1,len(created)),
             'mean_days':statistics.mean(durations) if durations else 0,
             'sla_pct':100*timely/len(mature) if mature else 0,
             'sla_eligible':len(mature),'moves':sum(r['moves'] for r in history),
             'mean_backlog':statistics.mean(r['backlog'] for r in history)}
    return {'policy':policy,'metrics':metrics,'history':history}
