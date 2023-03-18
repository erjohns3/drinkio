import sys
import time
import pigpio
from ports import ports

pi = pigpio.pi()

PAN_PIN = 12
PAN_SPEED = 400
PAN_PERIOD = 0.02

pan_curr = 1500

pi.set_mode(PAN_PIN, pigpio.OUTPUT)

print(pan_curr)

print(ports)

while True:
    pan_goal = input('new pan: ')
    pan_goal = max(min(int(pan_goal), 2500), 480)
    print(pan_goal)
    while pan_curr != pan_goal:
        if pan_goal > pan_curr:
            pan_curr = min(pan_curr + (PAN_SPEED * PAN_PERIOD), pan_goal)
        else:
            pan_curr = max(pan_curr - (PAN_SPEED * PAN_PERIOD), pan_goal)
        pi.set_servo_pulsewidth(PAN_PIN, int(pan_curr))
        print(pan_curr)
        time.sleep(PAN_PERIOD)

