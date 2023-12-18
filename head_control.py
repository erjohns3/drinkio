import math
import time
import argparse
import pigpio


def setup_args(parser):
    parser.add_argument('--debug', default=False, action='store_true')
    parser.add_argument('--plot', default=False, action='store_true')
    parser.add_argument('--nopi', default=False, action='store_true')
    return parser.parse_args()

parser = argparse.ArgumentParser()
args = setup_args(parser)

if not args.nopi:
    pi = pigpio.pi()

def hypotenuse(a, b):
    return math.sqrt(a**2 + b**2)


curr_polar = [0,0] # [radians, meters]
curr_dir = [1, 1] # backlash detection

motor_mult = [1,1] # [total_step/radian, total_step/meter]
motor_backlash = [0,0] # [extra total_step, extra total_step]
motor_enable_pins = [5, 25, 22]
motor_dir_pins = [6, 24, 27]
motor_pul_pins = [13, 23, 17]

min_vel = [10, 0.2]
max_acc = [50, 1]
max_vel = [50, 1]
for motor in range(2):
    min_vel[motor] *= motor_mult[motor]
    max_vel[motor] *= motor_mult[motor]
    max_acc[motor] *= motor_mult[motor]


def move(x, y):

    theta = math.atan(y / x)
    rad = hypotenuse(x, y)

    next_polar = [theta, rad]

    pi.wave_clear()

    for i in range(2):
        diff = next_polar[i] - curr_polar[i]
        total_step = diff * motor_mult[i]

        high = (1<<motor_enable_pins[i])
        low = 0
        dir = 0
        if total_step > 0:
            high = high | (1<<motor_dir_pins[i])
            dir = 1
        else:
            low = low | (1<<motor_dir_pins[i])
            dir = -1

        pulses = []

        pulses.append(pigpio.pulse(high, low, 0.1))

        total_step = abs(total_step)

        vel = min_vel[i]

        if curr_dir[i] != dir:
            for i in range(motor_backlash[i]):
                gap = 1000000 / vel
                pulses.append(pigpio.pulse(1<<motor_pul_pins[i], 0, gap//2))
                pulses.append(pigpio.pulse(0, 1<<motor_pul_pins[i], gap//2))
        curr_dir[i] = dir

        slow_step = total_step // 2

        for curr_step in range(total_step):
            gap = 1000000 / vel
            pulses.append(pigpio.pulse(1<<motor_pul_pins[i], 0, gap//2))
            pulses.append(pigpio.pulse(0, 1<<motor_pul_pins[i], gap//2))

            if curr_step < slow_step:
                vel += max_acc[i] * gap
            elif curr_step > total_step - slow_step:
                vel -= max_acc[i] * gap

            if vel > max_vel[i]:
                slow_step = curr_step
                vel = max_vel[i]
            elif vel < min_vel[i]:
                vel = min_vel[i]

        pulses.append(pigpio.pulse(0, 1<<motor_enable_pins[i], 0.1))

        pi.wave_add_generic(pulses)

    wave = pi.wave_create()
    # pi.wave_send_once(wave)

    print(f'cbs: {pi.wave_get_cbs()} / {pi.wave_get_max_cbs()}')
    print(f'time: {(pi.wave_get_micros()/1000000):.2f} / {pi.wave_get_max_micros()//1000000}')
    print(f'pulses: {pi.wave_get_pulses()} / {pi.wave_get_max_pulses()}')

    while pi.wave_tx_busy():
        time.sleep(0.1)

move(0, 0.1)
