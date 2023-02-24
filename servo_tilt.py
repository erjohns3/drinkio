import sys
import time
import pigpio

pi = pigpio.pi()

TILT_PIN = 13
TILT_SPEED = 200
TILT_PERIOD = 0.02
TILT_UP = 1200
TILT_DOWN = 1500

tilt_curr = TILT_UP

while True:
    tilt_goal = input('new tilt: ')
    print(tilt_goal)
    if tilt_goal == 'up':
        while tilt_curr != TILT_UP:
            tilt_curr = max(tilt_curr - (TILT_SPEED * TILT_PERIOD), TILT_UP)
            pi.set_servo_pulsewidth(TILT_PIN, int(tilt_curr))
            time.sleep(TILT_PERIOD)
    elif tilt_goal == 'down':
        while tilt_curr != TILT_DOWN:
            tilt_curr = min(tilt_curr + (TILT_SPEED * TILT_PERIOD), TILT_DOWN)
            pi.set_servo_pulsewidth(TILT_PIN, int(tilt_curr))
            time.sleep(TILT_PERIOD)

