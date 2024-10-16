import math
import pigpio
import time
import sys
import json
from os import path

import pathlib
import asyncio

pi = pigpio.pi()

BALL_VALVE_TIME = 4.5
CARBONATION_TIME = 20
VENT_TIME = 3
DRAIN_TIME = 3

CO2_CLOSE_PIN = 11
VENT_CLOSE_PIN = 10
TOP_CLOSE_PIN = 4
BOTTOM_CLOSE_PIN = 9
REPUMP_PIN = 26

MAX_VOLUME = 200

pi.set_mode(CO2_CLOSE_PIN, pigpio.OUTPUT)
pi.set_mode(VENT_CLOSE_PIN, pigpio.OUTPUT)
pi.set_mode(TOP_CLOSE_PIN, pigpio.OUTPUT)
pi.set_mode(BOTTOM_CLOSE_PIN, pigpio.OUTPUT)


async def close():
    print('carbonator close bottom')
    pi.write(BOTTOM_CLOSE_PIN, 1)
    print('carbonator open vent')
    pi.write(VENT_CLOSE_PIN, 0)
    await asyncio.sleep(BALL_VALVE_TIME)
    

async def seal():
    print('carbonator close top')
    pi.write(TOP_CLOSE_PIN, 1)
    print('carbonator close vent')
    pi.write(VENT_CLOSE_PIN, 1)
    await asyncio.sleep(BALL_VALVE_TIME)
    # print('carbonator open CO2')
    # pi.write(CO2_CLOSE_PIN, 0)
    # await asyncio.sleep(CARBONATION_TIME-1)
    # print('carbonator close CO2')
    # pi.write(CO2_CLOSE_PIN, 1)
    # await asyncio.sleep(1)


async def pressurize():
    # for i in range(20):
    pi.write(VENT_CLOSE_PIN, 1)
    await asyncio.sleep(0.1)
    print('carbonator open CO2')
    pi.write(CO2_CLOSE_PIN, 0)
        # await asyncio.sleep(30)
        # pi.write(CO2_CLOSE_PIN, 1)
        # await asyncio.sleep(0.1)
        # pi.write(VENT_CLOSE_PIN, 0)
        # await asyncio.sleep(3)
    # for j in range(20):
    #     pi.write(CO2_CLOSE_PIN, 0)
    #     await asyncio.sleep(0.006)
    #     pi.write(CO2_CLOSE_PIN, 1)
    #     await asyncio.sleep(0.1)
    print('carbonator close CO2')
    # await asyncio.sleep(1)


async def vent():
    pi.write(CO2_CLOSE_PIN, 1)
    await asyncio.sleep(0.1)
    print('carbonator open vent')
    pi.write(VENT_CLOSE_PIN, 0)
    # await asyncio.sleep(VENT_TIME)
    # pi.write(VENT_CLOSE_PIN, 1)

async def open():
    print('carbonator open bottom')
    pi.write(BOTTOM_CLOSE_PIN, 0)
    print('carbonator open top')
    pi.write(TOP_CLOSE_PIN, 0)
    await asyncio.sleep(BALL_VALVE_TIME)
    await asyncio.sleep(DRAIN_TIME)
    # print('carbonator close vent')
    # pi.write(VENT_CLOSE_PIN, 1)


def reset():
    pi.write(CO2_CLOSE_PIN, 1)
    pi.write(VENT_CLOSE_PIN, 1)
    pi.write(TOP_CLOSE_PIN, 0)
    pi.write(BOTTOM_CLOSE_PIN, 0)


if __name__ == "__main__":
    import argparse
    import signal

    parser = argparse.ArgumentParser()
    parser.add_argument('--pulse', default=False, action='store_true')
    parser.add_argument('--pump', default=False, action='store_true')
    parser.add_argument('--reset', default=False, action='store_true')
    parser.add_argument('--disable', default=False, action='store_true')
    parser.add_argument('--close', default=False, action='store_true')
    parser.add_argument('--seal', default=False, action='store_true')
    parser.add_argument('--pressurize', default=False, action='store_true')
    parser.add_argument('--vent', default=False, action='store_true')
    parser.add_argument('--open', default=False, action='store_true')
    args = parser.parse_args()

    def signal_handler(sig, frame):
        print('Ctrl+C')
        # reset()
        pi.write(CO2_CLOSE_PIN, 1)
        pi.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)

    # pi.write(VENT_CLOSE_PIN, 1)

    async def start_async():
        if args.pulse:
            pi.write(VENT_CLOSE_PIN, 1)
            pi.write(CO2_CLOSE_PIN, 0)
            # await asyncio.sleep(0.01)
            input()
            pi.write(CO2_CLOSE_PIN, 1)
        if args.pump:
            pi.write(REPUMP_PIN, 1)
            input()
            pi.write(REPUMP_PIN, 0)
        if args.reset:
            reset()
        if args.disable:
            pi.write(CO2_CLOSE_PIN, 1)
            pi.write(VENT_CLOSE_PIN, 1)
        if args.close:
            await close()
        if args.seal:
            await seal()
        if args.pressurize:
            await pressurize()
        if args.vent:
            await vent()
        if args.open:
            await open()

    asyncio.run(start_async())
