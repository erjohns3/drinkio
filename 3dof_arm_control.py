import math
import time
import argparse
import pigpio
import matplotlib.pyplot as plt


joint_enable_pins = [5, 25, 22, 12]
joint_dir_pins =    [6, 24, 27, 16]
joint_pul_pins =    [13, 23, 17, 26]

joint_mult = [200/(2*math.pi), 51*200/(2*math.pi), 19*200/(2*math.pi), 200/(2*math.pi)]

max_acc = [50, 1, 2.5, 50]
max_vel = [50, 1, 2.5, 50]
for joint in range(4):
    max_vel[joint] *= joint_mult[joint]
    max_acc[joint] *= joint_mult[joint]

link = [1,1]

curr_pos = [0, 0.1, 1.9]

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
    step_count = 0
    for joint in range(4):
        step_gap_1[joint].pop()
        step_gap.append([0]*len(step_gap_1[joint]))
        step_time.append([0])
        step_num.append([step_init[joint]])
        step_count += len(step_dir[joint])
        for i, step in enumerate(step_dir[joint]):
            step_gap[joint][i] = max(step_gap_1[joint][i], step_gap_2[joint][i])
            step_time[joint].append(step_time[joint][-1] + step_gap[joint][i])
            step_num[joint].append(step_num[joint][-1] + step)
        total_time = max(total_time, step_time[joint][-1])

    end_time = time.time()

    print(f'time: {(end_time - start_time):.3f}')
    print(f'steps: {step_count}')

    if args.plot:
        for joint in range(4):
            step_num[joint].append(step_num[joint][-1])
            step_time[joint].append(total_time)
            plt.plot(step_time[joint], step_num[joint], linestyle='-', color=colors[joint])
        plt.show()


    if not args.nopi:

        for joint in range(4):
            pass
            # pi.write(joint_enable_pins[joint], 0)
        pi.wave_clear()
        buffer = 100
        for joint in range(1,2):
            pulses = [pigpio.pulse(0, 0, buffer)]
            gaps = buffer
            for i in range(len(step_dir[joint])):
                gap = int(step_gap[joint][i] * 1000000)
                gaps += gap
                low = 0
                high = 1<<joint_pul_pins[joint]
                if step_dir[joint][i] > 0:
                    high = high | 1<<joint_dir_pins[joint]
                else:
                    low = low | 1<<joint_dir_pins[joint]
                pulses.append(pigpio.pulse(high, low, gap-buffer))
                pulses.append(pigpio.pulse(0, 1<<joint_pul_pins[joint], buffer))
                if len(pulses) >= 5000:
                    pi.wave_add_generic(pulses)
                    pulses = [pigpio.pulse(0, 0, gaps)]
                    gaps = 0

            pi.wave_add_generic(pulses)
        joint_wave = pi.wave_create()
        # pi.wave_send_once(joint_wave)

        print(f'cbs: {pi.wave_get_cbs()} / {pi.wave_get_max_cbs()}')
        print(f'time: {(pi.wave_get_micros()/1000000):.2f} / {pi.wave_get_max_micros()//1000000}')
        print(f'pulses: {pi.wave_get_pulses()} / {pi.wave_get_max_pulses()}')

        while pi.wave_tx_busy():
            time.sleep(0.1)

        for joint in range(4):
            pi.write(joint_enable_pins[joint], 1)


move([0, 0.1, 0])
