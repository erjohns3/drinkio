import math
import pigpio
import time
import sys
import json
from os import path

import pathlib
import asyncio

pi = pigpio.pi()

BALL_VALVE_TIME = 5
PRESSURIZE_TIME = 5
PUMP_TIME = 60
VENT_TIME = 3
DRAIN_TIME = 12

CO2_CLOSE_PIN = 11 # PUMP and CO2 valve are same pin now
VENT_CLOSE_PIN = 9
TOP_CLOSE_PIN = 4
BOTTOM_CLOSE_PIN = 10
# PUMP_PIN = 26

CLEAN_VOLUME = 200

CLEAR_VOLUME = 50

pi.set_mode(CO2_CLOSE_PIN, pigpio.OUTPUT)
pi.set_mode(VENT_CLOSE_PIN, pigpio.OUTPUT)
pi.set_mode(TOP_CLOSE_PIN, pigpio.OUTPUT)
pi.set_mode(BOTTOM_CLOSE_PIN, pigpio.OUTPUT)
# pi.set_mode(PUMP_PIN, pigpio.OUTPUT)


async def catch():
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


async def carbonate(amount = 1):
    print('carbonator close top')
    pi.write(TOP_CLOSE_PIN, 1)
    print('carbonator close vent')
    pi.write(VENT_CLOSE_PIN, 1)
    await asyncio.sleep(BALL_VALVE_TIME)
    print('carbonator open CO2')
    pi.write(CO2_CLOSE_PIN, 0)
    # await asyncio.sleep(PRESSURIZE_TIME)
    # print('carbonator start pump')
    # pi.write(PUMP_PIN, 0)
    await asyncio.sleep(PUMP_TIME * amount)
    # print('carbonator stop pump')
    # pi.write(PUMP_PIN, 1)
    print('carbonator close CO2')
    pi.write(CO2_CLOSE_PIN, 1)
    await asyncio.sleep(0.5)
    # print('carbonator open vent')
    # pi.write(VENT_CLOSE_PIN, 0)
    # await asyncio.sleep(VENT_TIME)


async def vent():
    # pi.write(PUMP_PIN, 1)
    pi.write(CO2_CLOSE_PIN, 1)
    await asyncio.sleep(0.1)
    print('carbonator open vent')
    pi.write(VENT_CLOSE_PIN, 0)
    await asyncio.sleep(VENT_TIME)
    # pi.write(VENT_CLOSE_PIN, 1)

async def open():
    print('carbonator open bottom')
    pi.write(BOTTOM_CLOSE_PIN, 0)
    await asyncio.sleep(BALL_VALVE_TIME)
    print('carbonator open top')
    pi.write(TOP_CLOSE_PIN, 0)
    await asyncio.sleep(BALL_VALVE_TIME)
    await asyncio.sleep(DRAIN_TIME)
    print('carbonator close vent')
    pi.write(VENT_CLOSE_PIN, 1)


def disable():
    # pi.write(PUMP_PIN, 1)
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
    parser.add_argument('--disable', default=False, action='store_true')
    parser.add_argument('--catch', default=False, action='store_true')
    parser.add_argument('--seal', default=False, action='store_true')
    parser.add_argument('--carbonate', type=float)
    parser.add_argument('--vent', default=False, action='store_true')
    parser.add_argument('--open', default=False, action='store_true')
    args = parser.parse_args()

    def signal_handler(sig, frame):
        print('Ctrl+C')
        # pi.write(PUMP_PIN, 1)
        pi.write(CO2_CLOSE_PIN, 1)
        pi.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)


    async def start_async():
        if args.pulse:
            pi.write(VENT_CLOSE_PIN, 1)
            pi.write(CO2_CLOSE_PIN, 0)
            input()
            pi.write(CO2_CLOSE_PIN, 1)
        # if args.pump:
        #     pi.write(PUMP_PIN, 0)
        #     input()
        #     pi.write(PUMP_PIN, 1)
        if args.disable:
            disable()
        if args.catch:
            await catch()
        if args.seal:
            await seal()
        if args.carbonate != None:
            await carbonate(args.carbonate)
        if args.vent:
            await vent()
        if args.open:
            await open()

    asyncio.run(start_async())
