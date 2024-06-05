import threading
import pigpio
import time
import sys
import json
import signal
import pathlib
import asyncio

from enum import Enum
import argparse
import math
from os import path

from scale import *
from pump_control import *

def signal_handler(sig, frame):
    print('Ctrl+C')
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)

step_cases = [200]
for steps in range(600, 15000, 600):
    step_cases.append(steps)

data = []
log = []

loc = pathlib.Path(__file__).parent.absolute()
directory = str(loc)

with open(path.join(directory, 'calibration_data.json'), 'r') as f:
    log = json.loads(f.read())

parser = argparse.ArgumentParser()
parser.add_argument('--name', nargs="*")
parser.add_argument('--density', nargs="*")
parser.add_argument('--viscosity', nargs="*")
parser.add_argument('--carbonation', nargs="*")
args = parser.parse_args()

name = args.name[0]
density = float(args.density[0])
viscosity = float(args.viscosity[0])
carbonation = float(args.carbonation[0])

async def start_async():

    for steps in step_cases:
        mass_high = await scale_read(30)
        await pump(steps)
        await asyncio.sleep(2)
        mass_low = await scale_read(30)
        mass = mass_high - mass_low
        volume = mass / density
        await pump(-steps - 2000)
        await asyncio.sleep(2)
        data.append([mass, steps])
        print(f'steps: {steps}, volume: {mass}')
        if volume > 80:
            break

    log.append({
        "name": name,
        "density": density,
        "viscosity": viscosity,
        "carbonation": carbonation,
        "mass data": data
    })

    with open(path.join(directory, 'calibration_data.json'), 'w') as f:
        json.dump(log, f, indent=4)
    

asyncio.run(start_async())
