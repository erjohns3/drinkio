import math
import threading
import pigpio
import time
import sys
import json
import signal
from os import path

import argparse
import pathlib
import pigpio

from arm_control import *
from straw_control import *
from pump_control import *

parser = argparse.ArgumentParser()
parser.add_argument('--testing', action='store_true', default=False)
parser.add_argument('--nocal', action='store_true', default=False)
parser.add_argument('--pos', type=float, nargs=2)
parser.add_argument('--volume', type=float)
args = parser.parse_args()

pi = pigpio.pi()

def stop():
    pi.wave_tx_stop()
    pi.stop()

def signal_handler(sig, frame):
    print('Ctrl+C')
    stop()
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)


CUP_POS = [0, -12]
RINSE_POS = [7, -7]

bottles_pos = [
    [-18.8, 2.8],
    [19, -2.8]
]

async def check_cancel():
    global cancel_pour

    if args.testing:
        if cancel_pour:
            cancel_pour = False
            await asyncio.sleep(1)
            return True
        return False

    if cancel_pour:
        cancel_pour = False
        await straw_up()
        return True
    return False


async def start_async():

    volume = float(args.volume)
    density = 1
    carbonation = 0
    print(f'volume: {volume}')

    dirty = False
    total_volume = 0

    await straw_up()

    if not args.nocal:
        cal_shoulder = asyncio.create_task(cal_joint(0))
        cal_elbow = asyncio.create_task(cal_joint(1))
        await cal_shoulder
        await cal_elbow

    save_positions()

    for i in range(len(bottles_pos)):
        if await check_cancel(): return
        await move(bottles_pos[i])
        
        if await check_cancel(): return
        dirty = True
        await straw_drive()

        if await check_cancel(): return
        total_volume += volume
        steps = get_pump_steps(volume, density, carbonation)
        pressure = await pump_steps(steps)

        await straw_up()
        
        if await check_cancel(): return
        clear_steps = get_pump_steps(PUMP_PRIME_VOLUME, density, carbonation)
        clear_steps += (200 - (steps + clear_steps % 200)) % 200
        clear_pressure = await pump_steps(clear_steps)
        pressure = min(pressure, clear_pressure)

        # if pressure >= PRESSURE_AIR and ingredients[ingredient]["emptiable"]:
        #     print("ingredient empty", flush=True)
        #     # send discord message to channel: 1158614956107894854
        #     ingredients[ingredient]["empty"] = True
        #     save_ingredients_safe()
        #     await broadcast_config()
 
        # cleaning outside
        if i < len(bottles_pos)-1:
            if await check_cancel(): return
            await move(RINSE_POS)
            if await check_cancel(): return
            await straw_lower()
            await straw_up()

    if not dirty: return

    await move(CUP_POS)

    await straw_lower()

    total_volume = volume + PUMP_PRIME_VOLUME

    pour_steps = get_pump_steps(total_volume, 1, 0) + 2000
    pour_steps += ((200 - (pour_steps % 200)) % 200)
    await pump_steps(-pour_steps)
    
    await straw_up()

    # cleaning inside and outside
    await move(RINSE_POS)

    await straw_lower()

    clean_steps = get_pump_steps(PUMP_CLEAN_VOLUME, 1, 0)
    clean_steps += ((200 - (clean_steps % 200)) % 200)
    await pump_steps(clean_steps)
    
    clean_steps += 2000
    await pump_steps(-clean_steps)

    # await straw_up()

asyncio.run(start_async())