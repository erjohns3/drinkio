import math
import time
import argparse
import pigpio
import matplotlib.pyplot as plt


joint_enable_pins = [1,2,3,4]
joint_dir_pins = [1,2,3,4]
joint_pul_pins = [1,2,3,4]

joint_mult = [20*200/(2*math.pi), 51*200/(2*math.pi), 19*200/(2*math.pi), 20*200/(2*math.pi)]

max_acc = [0.1, 0.1, 0.1, 0.1]
max_vel = [1, 1, 1, 1]
for joint in range(4):
    max_vel[joint] *= joint_mult[joint]
    max_acc[joint] *= joint_mult[joint]

link = [1,1]

curr_pos = [0, 1.4, 1.4]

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

def cosine_angle(a, b, c):
    return math.acos((a**2 + b**2 - c**2) / (2 * a * b))

def cosine_opposite(a, b, y):
    return math.sqrt(a**2 + b**2 - 2*a*b*math.cos(y))

def cosine_adjacent(b, c, y):
    return b*math.cos(y) * math.sqrt(c**2 - b**2 * math.sin(y)**2)


def inverse_kinematics(pos):
    d = math.sqrt(pos[1]*pos[1] + pos[2]*pos[2])
    waist = pos[0]
    shoulder = cosine_angle(link[0], d, link[1]) + math.asin(pos[2] / d)
    elbow = cosine_angle(link[0], link[1], d)
    wrist = -shoulder - elbow
    return [waist, shoulder, elbow, wrist]


def interpolate(curr, next, t):
    return [(next[0]-curr[0])*t+curr[0], (next[1]-curr[1])*t+curr[1], (next[2]-curr[2])*t+curr[2]]


def move(next_pos):

    start_time = time.time()
    
    step_gap_1 = []
    step_gap_2 = []
    step_dir = []
    step_tick = []
    for joint in range(4):
        step_gap_1.append([0])
        step_gap_2.append([0])
        step_dir.append([])
        step_tick.append([])

    curr_disp = [0] * 4
    step_disp = [0] * 4

    c = 0.0001

    intervals = [0] * int(1/c + 1)
    for i in range(len(intervals)):
        intervals[i] = i * c

    prev_angles = inverse_kinematics(curr_pos)
    step_init = [0] * 4
    for joint in range(4):
        step_init[joint] = prev_angles[joint] * joint_mult[joint]

    start = 1
    end = len(intervals)
    change = 1
    
    for i in range(2):
        prev_vel = [0] * 4

        for j in range(start, end, change):
            t = 0
            x = intervals[j]
            pos = interpolate(curr_pos, next_pos, x)
            curr_angles = inverse_kinematics(pos)    

            for joint in range(4):
                curr_disp[joint] = (curr_angles[joint] - prev_angles[joint]) * joint_mult[joint]
                prev_angles[joint] = curr_angles[joint]

                disp = curr_disp[joint]
                if disp == 0:
                    continue
                acc = abs(disp) / disp * max_acc[joint]
                vel = prev_vel[joint]

                t = max(t, (-vel + math.sqrt(vel*vel + 2*acc*disp)) / acc)

            for joint in range(4):
                prev_vel[joint] = curr_disp[joint] / t

            if i == 0:
                for joint in range(4):
                    step_disp[joint] += curr_disp[joint]
                    step_gap_1[joint][-1] += t
                    if abs(step_disp[joint]) >= 1:
                        step = abs(step_disp[joint]) // step_disp[joint]
                        step_gap_1[joint].append(0)
                        step_dir[joint].append(step)
                        step_disp[joint] -= step
                        step_tick[joint].append(j)
            else:
                for joint in range(4):
                    step_gap_2[joint][0] += t
                    if j in step_tick[joint]:
                        step_gap_2[joint].insert(0, 0)

        for joint in range(4):
            step_tick[joint] = set(step_tick[joint])
        start = len(intervals)-2
        end = -1
        change = -1

    
    colors = ['red', 'green', 'blue', 'yellow']
    total_time = 0
    step_time = []
    step_num = []
    step_gap = []
    for joint in range(4):
        step_gap_1[joint].pop()
        step_gap.append([0]*len(step_gap_1[joint]))
        step_time.append([0])
        step_num.append([step_init[joint]])
        for i, step in enumerate(step_dir[joint]):
            step_gap[joint][i] = max(step_gap_1[joint][i], step_gap_2[joint][i])
            step_time[joint].append(step_time[joint][-1] + step_gap[joint][i])
            step_num[joint].append(step_num[joint][-1] + step)
        total_time = max(total_time, step_time[joint][-1])

    end_time = time.time()

    print(f'time: {end_time - start_time}')

    if args.plot:
        for joint in range(4):
            print(f'{joint=}: {len(step_gap[joint])}')
            step_num[joint].append(step_num[joint][-1])
            step_time[joint].append(total_time)
            plt.plot(step_time[joint], step_num[joint], linestyle='-', color=colors[joint])
        
        plt.show()

    if not args.nopi:
        print(f'{pi.wave_get_max_cbs()=}')
        print(f'{pi.wave_get_max_micros()=}')
        print(f'{pi.wave_get_max_pulses()=}')

        gap = 1000
        joint_pulses.append(pigpio.pulse(0, 0, gap))
        joint_pulses.append(pigpio.pulse(0, 1<<joint_pul_pins[0], gap))
        joint_pulses.append(pigpio.pulse(1<<joint_pul_pins[0], 0, 0))
        joint_pulses.append(pigpio.pulse(0, 0, gap))
        joint_pulses.append(pigpio.pulse(1<<joint_pul_pins[1], 0, 0))
        joint_pulses.append(pigpio.pulse(0, 0, gap))
        joint_pulses.append(pigpio.pulse(1<<joint_pul_pins[2], 0, 0))
        joint_pulses.append(pigpio.pulse(0, 0, gap))
        joint_pulses.append(pigpio.pulse(1<<joint_pul_pins[3], 0, 0))

        pi.wave_add_generic(joint_pulses[joint])
        joint_wave = pi.wave_create()

        print(f'{pi.wave_get_cbs()=}')
        print(f'{pi.wave_get_micros()=}')
        print(f'{pi.wave_get_pulses()=}')

        # exit()

        joint_pulses = [] * 4
        for joint in range(4):
            joint_pulses.append([])
            for i in range(len(step_dir[joint])):
                gap = int(step_gap[joint][i] * 1000000 / 2)
                low = 1<<joint_pul_pins[joint]
                high = 0
                if step_dir[joint][i] > 0:
                    high = high | 1<<joint_dir_pins[joint]
                else:
                    low = low | 1<<joint_dir_pins[joint]
                joint_pulses.append(pigpio.pulse(0, 0, gap))
                joint_pulses.append(pigpio.pulse(high, low, gap))
                joint_pulses.append(pigpio.pulse(1<<joint_pul_pins[joint], 0, 0))

            pi.wave_add_generic(joint_pulses[joint])
        joint_wave = pi.wave_create()


move([3, 0.5, 0])
