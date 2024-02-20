import math
import time
import argparse
import signal
import sys

import pigpio


def stop():
    pi.write(pin_a, 0)
    pi.write(pin_b, 0)
    pi.stop()

def signal_handler(sig, frame):
    print('Ctrl+C')
    stop()
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)

pi = pigpio.pi()

pin_a = 12
pin_b = 16

pi.set_mode(pin_a, pigpio.OUTPUT)
pi.set_mode(pin_b, pigpio.OUTPUT)

freq = int(sys.argv[2])

pi.set_PWM_frequency(pin_a, freq)
pi.set_PWM_frequency(pin_b, freq)


def straw(vel):
    duty = int(min((abs(vel)*255/100), 255))
    if vel >= 0:
        pi.set_PWM_dutycycle(pin_a, duty)
        pi.write(pin_b, 0)
    else:
        pi.write(pin_a, 0)
        pi.set_PWM_dutycycle(pin_b, duty)


straw(int(sys.argv[1]))

input("Press Enter to continue...")
stop()