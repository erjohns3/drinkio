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

with open(path.join(directory, 'viscosity_data.json'), 'r') as f:
    log = json.loads(f.read())

parser = argparse.ArgumentParser()
parser.add_argument('--name', nargs="*")
parser.add_argument('--density', nargs="*")
args = parser.parse_args()

name = args.name[0]
density = float(args.density[0])

VOLUME_STOP = 30
VISCOSITY_WATER = 1


async def start_async():
    start_time = 0
    mass_zero = await scale_read(30)
    volume_low = 0

    while True:
        mass_high = await scale_read()
        mass = mass_high - mass_zero
        volume = mass / density
        if mass > 1 and start_time == 0:
            volume_low = volume
            start_time = time.time()
        if volume > VOLUME_STOP:
            viscosity = (volume - volume_low / (time.time() - start_time)) / VISCOSITY_WATER
            break
        print(f'mass: {steps}, volume: {volume}')

    log.append({
        "name": name,
        "density": density,
        "viscosity": viscosity
    })

    with open(path.join(directory, 'viscosity_data.json'), 'w') as f:
        json.dump(log, f, indent=4)
    

asyncio.run(start_async())
