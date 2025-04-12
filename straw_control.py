import time
import sys
import asyncio

import pigpio


pi = pigpio.pi()

LOWER_PIN = 12
RAISE_PIN = 16
A_PIN = 21
B_PIN = 26

FREQ = 8000

quad_bit = [0] * 40
quad_bit[A_PIN] = 0
quad_bit[B_PIN] = 1

# quads = [
#     [0, -1, 1, "error"],
#     [1, 0, "error", -1],
#     [-1, "error", 0, 1],
#     ["error", 1, -1, 0]
# ]

quads = [
    [0, 1, -1, "error"],
    [-1, 0, "error", 1],
    [1, "error", 0, -1],
    ["error", -1, 1, 0]
]

# quads = [
#     [-1,1],
#     [1,-1],
#     [1,-1],
#     [1,-1]
# ]


depth = 0
velocity = 0


def quad(pin, level, tick):
    global quad_prev, quad_tick, depth, velocity

    quad_curr = (quad_prev & (~(1 << quad_bit[pin]))) | (level << quad_bit[pin])
    change = quads[quad_prev][quad_curr]
    depth += change

    tick_diff = pigpio.tickDiff(quad_tick, tick)
    if tick_diff > 0:
        # velocity_curr = 1000000 * change / tick_diff
        # velocity = (0.75 * velocity) + (0.25 * velocity_curr)
        velocity = 1000000 * change / tick_diff

    # quads[quad_prev][pin]
    
    # print(f'depth: {depth}, change: {change}, prev: {bin(quad_prev)}, curr: {bin(quad_curr)}, bit: {quad_bit[pin]}, level: {level}')
    print(f'depth: {depth}, velocity: {velocity}')

    quad_prev = quad_curr
    quad_tick = tick

    # if pin == A_PIN:
    #     quad_curr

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


async def lift():
    print(f'straw lift')
    pi.write(LOWER_PIN, 0)
    pi.set_PWM_dutycycle(RAISE_PIN, 120)
    start_time = time.time()
    while depth > -100:
        if time.time() - start_time > 10:
            break
        await asyncio.sleep(0.1)
    pi.write(RAISE_PIN, 0)
    # await asyncio.sleep(0.2)
    # pi.set_PWM_dutycycle(RAISE_PIN, 100)
    # await asyncio.sleep(0.3)
    # pi.write(RAISE_PIN, 0)


async def inject():
    print(f'straw inject')
    pi.write(RAISE_PIN, 0)
    pi.set_PWM_dutycycle(LOWER_PIN, 100)
    await asyncio.sleep(2.5)
    pi.set_PWM_dutycycle(LOWER_PIN, 255)
    await asyncio.sleep(4)
    pi.write(LOWER_PIN, 0)


async def dip():
    print(f'straw dip')
    pi.write(RAISE_PIN, 0)
    pi.set_PWM_dutycycle(LOWER_PIN, 120)
    start_time = time.time()
    while depth < 100:
        if time.time() - start_time > 4:
            break
        await asyncio.sleep(0.1)
    pi.write(LOWER_PIN, 0) 


async def set_depth(depth_target):
    effort = 0
    while True:
        velocity_target = (depth_target - depth) * 0.33
        if (velocity_target > 0 and effort < 0) or (velocity_target < 0 and effort > 0):
            effort= 0
            pi.write(RAISE_PIN, 0)
            pi.write(LOWER_PIN, 0)
            break
        effort += (velocity_target - velocity) * 0.01
        if effort >= 0:
            pi.write(RAISE_PIN, 0)
            pi.set_PWM_dutycycle(LOWER_PIN, effort)
        else:
            pi.write(LOWER_PIN, 0)
            pi.set_PWM_dutycycle(RAISE_PIN, effort)
        await asyncio.sleep(0.02)


def disable():
    pi.write(LOWER_PIN, 0)
    pi.write(RAISE_PIN, 0)


if __name__ == "__main__":
    import argparse
    import signal

    parser = argparse.ArgumentParser()
    parser.add_argument('--lift', default=False, action='store_true')
    parser.add_argument('--dip', default=False, action='store_true')
    parser.add_argument('--inject', default=False, action='store_true')
    parser.add_argument('--disable', default=False, action='store_true')
    parser.add_argument('--listen', default=False, action='store_true')
    parser.add_argument('--level', default=False, action='store_true')
    args = parser.parse_args()

    def stop():
        disable()
        pi.stop()

    def signal_handler(sig, frame):
        print('Ctrl+C')
        stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    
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

        if args.listen:
            input()

        if args.level:
            while True:
                level = int(input('level: '))
                while depth < level:
                    pi.write(RAISE_PIN, 0)
                    pi.set_PWM_dutycycle(LOWER_PIN, max(120, min(255, round((level - depth) * 4))))
                    await asyncio.sleep(0.02)
                while depth > level:
                    pi.write(LOWER_PIN, 0)
                    pi.set_PWM_dutycycle(RAISE_PIN, max(120, min(255, round((depth - level) * 4))))
                    await asyncio.sleep(0.02)
                pi.write(RAISE_PIN, 0)
                pi.write(LOWER_PIN, 0)


        stop()

    asyncio.run(start_async())

    