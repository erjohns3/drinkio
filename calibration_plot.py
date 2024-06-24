import json

import matplotlib
import matplotlib.pyplot as plt
import pathlib
from os import path

file = 'calibration_data.json'

colors = ['red', 'orange', 'yellow', 'green', 'cyan', 'blue', 'magenta']

directory = str(pathlib.Path(__file__).parent.absolute())

with open(path.join(directory, file), 'r') as f:
    log = json.loads(f.read())

i = 0
for name in log:
    data = log[name]
    x = []
    y = []
    for entry in data['mass']:
        mass = entry[0]
        step = entry[1]
        x.append(step)
        y.append(mass / data['density'])

    plt.plot(x, y, color=colors[i])
    i += 1

plt.savefig("calibration_data.png")
    


