import time
import sys
import asyncio

import pigpio


pi = pigpio.pi()

RED_PIN = 15
GREEN_PIN = 14
BLUE_PIN = 18

FREQ = 200

def init():
    pi.set_mode(RED_PIN, pigpio.OUTPUT)
    pi.set_mode(GREEN_PIN, pigpio.OUTPUT)
    pi.set_mode(BLUE_PIN, pigpio.OUTPUT)

    pi.set_PWM_frequency(RED_PIN, FREQ)
    pi.set_PWM_frequency(GREEN_PIN, FREQ)
    pi.set_PWM_frequency(BLUE_PIN, FREQ)


def set(rgb, mult=1):
    r, g, b = rgb
    pi.set_PWM_dutycycle(RED_PIN, round(r * mult))
    pi.set_PWM_dutycycle(GREEN_PIN, round(g * mult))
    pi.set_PWM_dutycycle(BLUE_PIN, round(b * mult))


def disable():
    set([0,0,0])


if __name__ == "__main__":
    import signal

    def stop():
        disable()
        pi.stop()

    def signal_handler(sig, frame):
        print('Ctrl+C')
        stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)

    init()

    if len(sys.argv) == 4:
        set([int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])])
    else:
        disable()
    