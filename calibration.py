import time
import sys
import json
import signal
import pathlib
import asyncio
import datetime

import argparse
from os import path

from scale import *
from pump_control import *


def signal_handler(sig, frame):
    print('Ctrl+C')
    scale_close()
    write()
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)

data = [[0,0]]
log = []
file = 'calibration_data.json'

directory = str(pathlib.Path(__file__).parent.absolute())

with open(path.join(directory, file), 'r') as f:
    log = json.loads(f.read())

parser = argparse.ArgumentParser()
parser.add_argument('--name', type=str, default='unknown')
parser.add_argument('--density', type=float, default=1)
parser.add_argument('--viscosity', type=float, default=1)
parser.add_argument('--carbonation', type=float, default=0)
args = parser.parse_args()


def write():
    log[args.name] = {
        'density': args.density,
        'viscosity': args.viscosity,
        'carbonation': args.carbonation,
        'date': str(datetime.datetime.now()),
        'mult': SCALE_MULT,
        'mass': data
    }

    with open(path.join(directory, file), 'w') as f:
        json.dump(log, f, indent=4)


async def start_async():
    print('calibrating...')
    steps = 200
    volume = 0

    await pump(-400)
    await asyncio.sleep(5)

    while steps < 16000 and volume < 200:
        mass_high = scale_read(50)
        await pump(steps)
        await asyncio.sleep(5)
        mass_low = scale_read(50)
        mass = mass_high - mass_low
        volume = mass / args.density
        data.append([mass, steps])
        print(f'mass: {mass}, steps: {steps}')
        await pump(-steps - 2000)
        if steps < 600:
            steps += 200 
        elif volume < 80:
            steps += 600
        else:
            steps += 3600
        await asyncio.sleep(5)

    scale_close()
    write()
    

asyncio.run(start_async())
