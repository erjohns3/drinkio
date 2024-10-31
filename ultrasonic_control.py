import time
import sys
import asyncio

import pigpio


pi = pigpio.pi()

TRIGGER_PIN = 7
ECHO_PIN = 8


def echo(pin, level, tick):
    global trigger_start, cup, distance
    if level == 1:
        trigger_start = tick
    elif level == 0:
        distance = pigpio.tickDiff(trigger_start, tick)
        if distance > 50 and distance < 600:
            cup = True
        else:
            cup = False


trigger_start = 0
cup = True
distance = 1200

async def removal():
    global cup
    print("waiting for cup removal...")
    cup = True
    start_time = time.perf_counter()
    while cup and ((time.perf_counter() - start_time) < 90):
        pi.gpio_trigger(TRIGGER_PIN, 10, 1)
        await asyncio.sleep(0.1)


async def poll():
     while True:
        pi.gpio_trigger(TRIGGER_PIN, 10, 1)
        await asyncio.sleep(0.1)
        print(f'distance: {distance}')



pi.set_mode(ECHO_PIN, pigpio.INPUT)
pi.set_pull_up_down(ECHO_PIN, pigpio.PUD_OFF)
pi.callback(ECHO_PIN, pigpio.EITHER_EDGE, echo)

pi.set_mode(TRIGGER_PIN, pigpio.OUTPUT)
pi.write(TRIGGER_PIN, 0)


if __name__ == "__main__":
    import argparse
    import signal

    parser = argparse.ArgumentParser()
    parser.add_argument('--poll', default=False, action='store_true')
    parser.add_argument('--wait', default=False, action='store_true')
    args = parser.parse_args()

    def stop():
        pi.stop()

    def signal_handler(sig, frame):
        print('Ctrl+C')
        stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)

    async def start_async():
        if args.poll:
            await poll()
        elif args.wait:
            await removal()

    asyncio.run(start_async())
    