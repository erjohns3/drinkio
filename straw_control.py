import math
import time
import sys
import asyncio
from os import path
import json

import pathlib
import pigpio


pi = pigpio.pi()

LOWER_PIN = 12
RAISE_PIN = 16
A_PIN = 21
B_PIN = 26

PWM_MAX = 255
PWM_MIN = 40

QUAD_RESOLUTION = 0.0649

FREQ = 8000

quad_bit = [0] * 40
quad_bit[A_PIN] = 0
quad_bit[B_PIN] = 1

quads = [
    [0, 1, -1, "error"],
    [-1, 0, "error", 1],
    [1, "error", 0, -1],
    ["error", -1, 1, 0]
]

depth = 0.0
velocity = 0.0
quad_tick = pi.get_current_tick()
quad_depth = depth
quad_event = None
loop = None


def save_positions():
    with open(path.join(folder, 'straw_status.json'), 'w') as f:
        json.dump(depth, f, indent=4)


loc = pathlib.Path(__file__).parent.absolute()
folder = str(loc)

file = pathlib.Path('straw_status.json')
if file.exists():
    with open(path.join(folder, 'straw_status.json'), 'r') as f:
        depth = json.loads(f.read())
else:
    save_positions()


def quad_async(pin, level, tick):
    global quad_prev, quad_tick, quad_depth, depth, velocity

    change = 0

    if level < 2:
        quad_curr = (quad_prev & (~(1 << quad_bit[pin]))) | (level << quad_bit[pin])
        change = quads[quad_prev][quad_curr] * QUAD_RESOLUTION
        depth += change
        quad_prev = quad_curr

    tick_diff = pigpio.tickDiff(quad_tick, tick)
    
    if tick_diff >= 2500:
        quad_tick = tick
        velocity_curr = 1000000 * (depth - quad_depth) / tick_diff
        quad_depth = depth
        velocity = velocity_curr
        # velocity = (0.9 * velocity) + (0.1 * velocity_curr)
        # print(f'depth: {depth:.2f}, velocity: {velocity:.2f} time: {tick_diff}')
    quad_event.set()


def quad(pin, level, tick):
    loop.call_soon_threadsafe(quad_async, pin, level, tick)
    

pi.set_mode(LOWER_PIN, pigpio.OUTPUT)
pi.set_mode(RAISE_PIN, pigpio.OUTPUT)
pi.set_PWM_frequency(LOWER_PIN, FREQ)
pi.set_PWM_frequency(RAISE_PIN, FREQ)
pi.write(LOWER_PIN, 0)
pi.write(RAISE_PIN, 0)

pi.set_mode(A_PIN, pigpio.INPUT)
pi.set_pull_up_down(A_PIN, pigpio.PUD_OFF)

pi.set_mode(B_PIN, pigpio.INPUT)
pi.set_pull_up_down(B_PIN, pigpio.PUD_OFF)

quad_prev = (pi.read(A_PIN) << quad_bit[A_PIN]) | (pi.read(B_PIN) << quad_bit[B_PIN])

pi.callback(A_PIN, pigpio.EITHER_EDGE, quad)
pi.callback(B_PIN, pigpio.EITHER_EDGE, quad)
pi.set_watchdog(A_PIN, 100)


def get_effort_pwm(effort):
    return round((effort / 100 * (PWM_MAX - PWM_MIN)) + PWM_MIN)


def set_effort(effort):
    if effort > 0:
        pi.write(RAISE_PIN, 0)
        pi.set_PWM_dutycycle(LOWER_PIN, get_effort_pwm(effort))
    elif effort < 0:
        pi.write(LOWER_PIN, 0)
        pi.set_PWM_dutycycle(RAISE_PIN, get_effort_pwm(-effort))
    else:
        pi.write(RAISE_PIN, 0)
        pi.write(LOWER_PIN, 0)


async def set_depth(depth_target, velocity_max=1000):
    effort = 0
    start_tick = pi.get_current_tick()
    while True:
        if abs(depth_target - depth) < QUAD_RESOLUTION * 2 or (velocity == 0 and effort == 100 and abs(depth_target - depth) < 1):
            break
        velocity_target = (depth_target - depth) * 2.0
        velocity_target = max(-velocity_max, min(velocity_max, velocity_target))
        effort += (velocity_target - velocity) * 3.0
        if velocity_target >= 0:
            effort = max(0, min(100, effort))
        else:
            effort = max(-100, min(0, effort))
        set_effort(effort)
        print(f'depth: {depth:.2f}, velocity target: {velocity_target:.2f}, velocity: {velocity:.2f}: effort: {effort:.2f}, time: {((pi.get_current_tick() - start_tick)/1000000):.2f}')
        # await asyncio.sleep(0.01)
        await quad_event.wait()
        quad_event.clear()
    disable()
    save_positions()


async def lift():
    await set_depth(0)


async def lower():
    await set_depth(16.8)
    

def disable():
    pi.write(LOWER_PIN, 0)
    pi.write(RAISE_PIN, 0)


def init():
    global loop, quad_event
    quad_event = asyncio.Event()
    loop = asyncio.get_event_loop()


if __name__ == "__main__":
    import argparse
    import signal

    parser = argparse.ArgumentParser()
    parser.add_argument('--lift', default=False, action='store_true')
    parser.add_argument('--lower', default=False, action='store_true')
    parser.add_argument('--disable', default=False, action='store_true')
    parser.add_argument('--listen', default=False, action='store_true')
    parser.add_argument('--depth', default=False, action='store_true')
    parser.add_argument('--effort', default=False, action='store_true')
    args = parser.parse_args()

    def stop():
        disable()
        save_positions()
        pi.stop()

    def signal_handler(sig, frame):
        print('Ctrl+C')
        stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    
    async def start_async():
        global start_time
        init()
        start_time = time.time()

        if args.lift:
            await lift()

        if args.lower:
            await lower()

        if args.disable:
            disable()

        if args.listen:
            input()

        if args.effort:
            while True:
                effort = input('effort: ')
                if effort == '':
                    effort = 0
                else:
                    effort = float(effort)
                set_effort(effort)

        if args.depth:
            while True:
                print(depth)
                depth_target = input('depth: ')
                if depth_target == '':
                    set_effort(0)
                else:
                    depth_target = float(depth_target)
                    await set_depth(depth_target)


        stop()

    asyncio.run(start_async())

else:
    init()