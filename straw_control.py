import time
import sys
import asyncio

import pigpio


pi = pigpio.pi()

A_PIN = 12
B_PIN = 16
LIMIT_PIN = 21

FREQ = 20

pi.set_mode(A_PIN, pigpio.OUTPUT)
pi.set_mode(B_PIN, pigpio.OUTPUT)
pi.set_PWM_frequency(A_PIN, FREQ)
pi.set_PWM_frequency(B_PIN, FREQ)
pi.write(A_PIN, 0)
pi.write(B_PIN, 0)

pi.set_mode(LIMIT_PIN, pigpio.INPUT)
pi.set_pull_up_down(LIMIT_PIN, pigpio.PUD_UP)


async def up():
    print(f'straw up')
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


async def drive():
    print(f'straw drive')
    pi.write(B_PIN, 0)
    pi.set_PWM_dutycycle(A_PIN, 100)
    await asyncio.sleep(2.5)
    pi.set_PWM_dutycycle(A_PIN, 255)
    await asyncio.sleep(4)
    pi.write(A_PIN, 0)


async def lower():
    print(f'straw lower')
    pi.write(B_PIN, 0)
    pi.set_PWM_dutycycle(A_PIN, 120)
    await asyncio.sleep(4)
    pi.write(A_PIN, 0) 


def disable():
    pi.write(A_PIN, 0)
    pi.write(B_PIN, 0)


if __name__ == "__main__":
    import signal

    def stop():
        print(time.time() - start_time)
        disable()
        pi.stop()

    def signal_handler(sig, frame):
        print('Ctrl+C')
        stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)

    command = int(sys.argv[1])
    
    async def start_async():
        global start_time
        start_time = time.time()
        if command == 0:
            await up()
        elif command == 1:
            await drive()
        elif command == 2:
            await lower()

        stop()

    asyncio.run(start_async())

    