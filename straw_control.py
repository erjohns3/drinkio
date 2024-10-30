import time
import sys
import asyncio

import pigpio


pi = pigpio.pi()

A_PIN = 12
B_PIN = 16
LIMIT_PIN = 21

FREQ = 20

def init():
    pi.set_mode(A_PIN, pigpio.OUTPUT)
    pi.set_mode(B_PIN, pigpio.OUTPUT)
    pi.set_PWM_frequency(A_PIN, FREQ)
    pi.set_PWM_frequency(B_PIN, FREQ)
    pi.write(A_PIN, 0)
    pi.write(B_PIN, 0)

    pi.set_mode(LIMIT_PIN, pigpio.INPUT)
    pi.set_pull_up_down(LIMIT_PIN, pigpio.PUD_UP)


async def lift():
    print(f'straw lift')
    pi.write(A_PIN, 0)
    pi.set_PWM_dutycycle(B_PIN, 255)
    start_time = time.time()
    while pi.read(LIMIT_PIN) == 1:
        if time.time() - start_time > 5:
            break
        await asyncio.sleep(0.1)
    pi.write(B_PIN, 0)
    await asyncio.sleep(0.2)
    pi.set_PWM_dutycycle(B_PIN, 120)
    await asyncio.sleep(0.3)
    pi.write(B_PIN, 0)


async def inject():
    print(f'straw inject')
    pi.write(B_PIN, 0)
    pi.set_PWM_dutycycle(A_PIN, 100)
    await asyncio.sleep(2.5)
    pi.set_PWM_dutycycle(A_PIN, 255)
    await asyncio.sleep(4)
    pi.write(A_PIN, 0)


async def dip():
    print(f'straw dip')
    pi.write(B_PIN, 0)
    pi.set_PWM_dutycycle(A_PIN, 120)
    await asyncio.sleep(4)
    pi.write(A_PIN, 0) 


def disable():
    pi.write(A_PIN, 0)
    pi.write(B_PIN, 0)


if __name__ == "__main__":
    import argparse
    import signal

    parser = argparse.ArgumentParser()
    parser.add_argument('--lift', default=False, action='store_true')
    parser.add_argument('--dip', default=False, action='store_true')
    parser.add_argument('--inject', default=False, action='store_true')
    parser.add_argument('--disable', default=False, action='store_true')
    args = parser.parse_args()

    def stop():
        disable()
        pi.stop()

    def signal_handler(sig, frame):
        print('Ctrl+C')
        stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    
    init()

    async def start_async():
        global start_time
        start_time = time.time()

        if args.lift:
            await lift()

        if args.dip:
            await dip()

        if args.inject:
            await inject()

        if args.disable:
            disable()

        stop()

    asyncio.run(start_async())

    