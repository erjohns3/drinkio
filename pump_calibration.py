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

# import RPi.GPIO as GPIO
# from hx711v0_5_1 import HX711

from pump_control import *


def tare():
    return

def read():
    return 1

if __name__ == "__main__":
    import argparse
    import signal

    parser = argparse.ArgumentParser()
    parser.add_argument('--name', nargs="*")
    args = parser.parse_args()
    
    def stop():
        pi.write(PUMP_ENABLE_PIN, 1)
        pi.stop()

    def signal_handler(sig, frame):
        print('Ctrl+C')
        stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)

    lut = []

    async def start_async():
        global frequency

        for steps in range(200, 8001, 200):
            tare()
            await pump(steps)
            await asyncio.sleep(3)
            lut.append((steps, read()))
            await pump(-steps - 10000)
            await asyncio.sleep(3)


    asyncio.run(start_async())
    