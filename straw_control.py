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

limit_pin = 21

pi.set_mode(pin_a, pigpio.OUTPUT)
pi.set_mode(pin_b, pigpio.OUTPUT)

pi.set_mode(limit_pin, pigpio.INPUT)
pi.set_pull_up_down(limit_pin, pigpio.PUD_UP)

# freq = int(sys.argv[2])
freq = 300

pi.set_PWM_frequency(pin_a, freq)
pi.set_PWM_frequency(pin_b, freq)


def straw(vel):
    duty = int(min((abs(vel)*255/100), 255))
    if vel >= 0:
        pi.write(pin_b, 0)
        pi.set_PWM_dutycycle(pin_a, duty)
        time.sleep(3)
        pi.write(pin_a, 0)
    else:
        pi.write(pin_a, 0)
        pi.set_PWM_dutycycle(pin_b, duty)
        while pi.read(limit_pin) == 1:
            time.sleep(0.1)
        pi.write(pin_b, 0)

def straw_down():
    pi.write(pin_b, 0)
    pi.set_PWM_dutycycle(pin_a, 120)
    time.sleep(4)
    pi.write(pin_a, 0) 

def straw_up():
    pi.write(pin_a, 0)
    pi.set_PWM_dutycycle(pin_b, 180)
    while pi.read(limit_pin) == 1:
        time.sleep(0.1)
    pi.write(pin_b, 0)

# straw(int(sys.argv[1]))
if int(sys.argv[1]) > 0:
    straw_down()
else:
    straw_up()

# input("Press Enter to continue...")
stop()