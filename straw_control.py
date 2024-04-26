import time
import sys
import asyncio

import pigpio


pi = pigpio.pi()

STRAW_A_PIN = 12
STRAW_B_PIN = 16
STRAW_LIMIT_PIN = 21

STRAW_FREQ = 20

pi.set_mode(STRAW_A_PIN, pigpio.OUTPUT)
pi.set_mode(STRAW_B_PIN, pigpio.OUTPUT)
pi.set_PWM_frequency(STRAW_A_PIN, STRAW_FREQ)
pi.set_PWM_frequency(STRAW_B_PIN, STRAW_FREQ)
pi.write(STRAW_A_PIN, 0)
pi.write(STRAW_B_PIN, 0)

pi.set_mode(STRAW_LIMIT_PIN, pigpio.INPUT)
pi.set_pull_up_down(STRAW_LIMIT_PIN, pigpio.PUD_UP)


async def straw_up():
    print(f'straw up')
    pi.write(STRAW_A_PIN, 0)
    pi.set_PWM_dutycycle(STRAW_B_PIN, 255)
    # start_time = time.time()
    while pi.read(STRAW_LIMIT_PIN) == 1:
        # if time.time() - start_time > 3:
        #     pi.set_PWM_dutycycle(STRAW_B_PIN, 255)
        # elif time.time() - start_time > 1.5:
        #     pi.set_PWM_dutycycle(STRAW_B_PIN, 225)
        await asyncio.sleep(0.1)
    pi.write(STRAW_B_PIN, 0)
    await asyncio.sleep(0.2)
    pi.set_PWM_dutycycle(STRAW_B_PIN, 120)
    await asyncio.sleep(0.3)
    pi.write(STRAW_B_PIN, 0)


async def straw_drive():
    print(f'straw drive')
    pi.write(STRAW_B_PIN, 0)
    pi.set_PWM_dutycycle(STRAW_A_PIN, 100)
    await asyncio.sleep(2.5)
    pi.set_PWM_dutycycle(STRAW_A_PIN, 255)
    await asyncio.sleep(4)
    pi.write(STRAW_A_PIN, 0) 


async def straw_lower():
    print(f'straw lower')
    pi.write(STRAW_B_PIN, 0)
    pi.set_PWM_dutycycle(STRAW_A_PIN, 120)
    await asyncio.sleep(3)
    pi.write(STRAW_A_PIN, 0) 


if __name__ == "__main__":
    import signal

    def stop():
        pi.write(STRAW_A_PIN, 0)
        pi.write(STRAW_B_PIN, 0)
        pi.stop()

    def signal_handler(sig, frame):
        print('Ctrl+C')
        stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)

    command = int(sys.argv[1])
    
    async def start_async():
        if command == 0:
            await straw_up()
        elif command == 1:
            await straw_drive()
        elif command == 2:
            await straw_lower()

        stop()

    asyncio.run(start_async())

    