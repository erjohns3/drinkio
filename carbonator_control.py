import math
import pigpio
import time
import sys
import json
from os import path

import pathlib
import asyncio

pi = pigpio.pi()

BALL_VALVE_TIME = 6
CARBONATION_TIME = 10
VENT_TIME = 3
DRAIN_TIME = 3

CO2_OPEN_PIN = 23
VENT_OPEN_PIN = 24
TOP_CLOSE_PIN = 25
BOTTOM_CLOSE_PIN = 25

CARBONATOR_MAX_VOLUME = 200

pi.set_mode(CO2_OPEN_PIN, pigpio.OUTPUT)
pi.set_mode(VENT_OPEN_PIN, pigpio.OUTPUT)
pi.set_mode(TOP_CLOSE_PIN, pigpio.OUTPUT)
pi.set_mode(BOTTOM_CLOSE_PIN, pigpio.OUTPUT)


async def carbonator_close():
    pi.write(BOTTOM_CLOSE_PIN, 1)
    pi.write(VENT_OPEN_PIN, 1)
    await asyncio.sleep(BALL_VALVE_TIME)
    

async def carbonator_fill():
    pi.write(TOP_CLOSE_PIN, 1)
    pi.write(VENT_OPEN_PIN, 0)
    await asyncio.sleep(BALL_VALVE_TIME)
    pi.write(CO2_OPEN_PIN, 1)
    await asyncio.sleep(CARBONATION_TIME-1)
    pi.write(CO2_OPEN_PIN, 0)
    await asyncio.sleep(1)
    pi.write(VENT_OPEN_PIN, 1)
    await asyncio.sleep(VENT_TIME)


async def carbonator_open():
    pi.write(BOTTOM_CLOSE_PIN, 0)
    pi.write(TOP_CLOSE_PIN, 0)
    await asyncio.sleep(BALL_VALVE_TIME)
    await asyncio.sleep(DRAIN_TIME)
    pi.write(VENT_OPEN_PIN, 0)


def carbonator_reset():
    pi.write(CO2_OPEN_PIN, 0)
    pi.write(VENT_OPEN_PIN, 0)
    pi.write(TOP_CLOSE_PIN, 0)
    pi.write(BOTTOM_CLOSE_PIN, 0)


if __name__ == "__main__":
    import argparse
    import signal

    parser = argparse.ArgumentParser()
    parser.add_argument('--steps', type=int)
    parser.add_argument('--volume', type=float)
    parser.add_argument('--density', type=float, default=1)
    parser.add_argument('--carbonation', type=float, default=0)
    parser.add_argument('--frequency', type=float, default=1000)
    args = parser.parse_args()

    def signal_handler(sig, frame):
        print('Ctrl+C')
        carbonator_reset()
        pi.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)


    # async def start_async():
    #     if args.volume:
    #         steps = get_pump_steps(args.volume, args.density, args.carbonation)
    #         await pump(steps)
    #     elif args.steps:
    #         steps = args.steps
    #         if steps == 0:
    #             pump_disable()
    #             return
    #         await pump(steps, frequency=args.frequency)

    # asyncio.run(start_async())
