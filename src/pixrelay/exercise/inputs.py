"""Generate reproducible metering workloads with alternating cold starts."""
from random import Random
from pixrelay.measurements import integer


def settings(data):
    return (integer(data.get('blocks',24),2,500,'block count'),
            integer(data.get('runs',8),1,100,'run count'),
            integer(data.get('seed',381),0,2**32-1,'seed'))


def source(count,seed,*,imbalance=False):
    random=Random(seed)
    observed=[]
    for index in range(count):
        name=f'gray-{index:05}'
        first=random.randint(30,150)
        cache=random.randint(5,20)
        gain=random.randint(1,8)
        candidate=first-gain
        observed.extend([{'block':name,'order':'LN','ticks':[first,candidate-cache]},
                        {'block':name,'order':'NL','ticks':[candidate,first-cache]}])
    if imbalance:
        observed.extend({'block':f'timeout-{i}','order':'NL','ticks':[30,7]} for i in range(count))
    random.shuffle(observed)
    return {'run':f'bench-{seed}-{count}','rack':'line-a','generation':1,'profile':'listing','pairs':observed}
