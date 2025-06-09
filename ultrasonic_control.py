import time
import sys
import asyncio

import pigpio


pi = pigpio.pi()

TRIGGER_PIN = 7
ECHO_PIN = 8


def echo(pin, level, tick):
    global trigger_start, cup_now, distance
    if level == 1:
        trigger_start = tick
    elif level == 0:
        distance = pigpio.tickDiff(trigger_start, tick)
        if distance > 50 and distance < 250:
            cup_now = True
        else:
            cup_now = False


trigger_start = 0
cup_now = False
cup_stable = False
distance = 1200

async def removal():
    print("waiting for cup removal...")
    start_time = time.perf_counter()
    while cup_stable and ((time.perf_counter() - start_time) < 90):
        await asyncio.sleep(0.1)


async def poll_array(placed = None, removed = None):
    cup_history = [False] * 10
    i = 0
    cups = 0
    cups_prev = 0
    x = 0
    while True:
        pi.gpio_trigger(TRIGGER_PIN, 10, 1)
        await asyncio.sleep(0.1)
        if not cup_history[i] and cup_now:
            cups += 1
            if cups >= 10 and cups_prev < 10:
                print(f'cup placed - {x}')
                x += 1
        elif cup_history[i] and not cup_now:
            cups -= 1
            if cups == 0 and cups_prev > 0:
                print(f'cup removed - {x}')
                x += 1
        cup_history[i] = cup_now
        cups_prev = cups
        i = (i + 1) % len(cup_history)
        # print(f'distance: {distance}')


async def poll(placed = None, removed = None):
    global cup_stable
    cups = 0
    SLEEP_TIME = 0.1
    STABLE_COUNT = int(1.5 / SLEEP_TIME)
    while True:
        pi.gpio_trigger(TRIGGER_PIN, 10, 1)
        await asyncio.sleep(SLEEP_TIME)
        if cup_now:
            cups = min(STABLE_COUNT, cups + 1)
            if cups == STABLE_COUNT and not cup_stable:
                cup_stable = True
                await placed()
        else:
            cups = max(0, cups - 1)
            if cups == 0 and cup_stable:
                cup_stable = False
                await removed()
        # print(f'distance: {distance}')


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

    def place():
        print('placed')

    def remove():
        print('removed')

    async def start_async():
        if args.poll:
            await poll(place, remove)
        elif args.wait:
            await removal()

    asyncio.run(start_async())
    