import random

def run(task):
    rng = random.Random(task["seed"])
    n = task["params"]["points"]
    return 4*sum(rng.random()**2+rng.random()**2 <= 1 for _ in range(n))/n
