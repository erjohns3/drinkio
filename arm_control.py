import math
import time
import matplotlib.pyplot as plt


link = [1,1]
curr_pos = [0, 1.4, 1.4]

joint_enable_pins = [1,2,3,4]
joint_dir_pins = [1,2,3,4]
joint_pul_pins = [1,2,3,4]
joint_mult = [20*200/(2*math.pi), 51*200/(2*math.pi), 19*200/(2*math.pi), 20*200/(2*math.pi)]
max_acc = [0.1, 0.1, 0.1, 0.1]
max_vel = [1, 1, 1, 1]

for i in range(4):
    max_vel[i] *= joint_mult[i]
    max_acc[i] *= joint_mult[i]


def hypotenuse(a, b):
    return math.sqrt(a**2 + b**2)

def cosine_angle(a, b, c):
    return math.acos((a**2 + b**2 - c**2) / (2 * a * b))

def cosine_opposite(a, b, y):
    return math.sqrt(a**2 + b**2 - 2*a*b*math.cos(y))

def cosine_adjacent(b, c, y):
    return b*math.cos(y) * math.sqrt(c**2 - b**2 * math.sin(y)**2)


def inverse_kinematics(a, r, z):
    d = pow(r**2 + z**2, 0.5)
    waist = a
    shoulder = cosine_angle(link[0], d, link[1]) + math.asin(z / d)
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

    prev_angles = inverse_kinematics(curr_pos[0], curr_pos[1], curr_pos[2])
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
            curr_angles = inverse_kinematics(pos[0], pos[1], pos[2])    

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

    
    colors = ['red', 'green', 'blue', 'purple']
    total_time = 0
    step_time = []
    step_num = []
    for joint in range(4):
        step_gap_1[joint].pop()
        step_time.append([0])
        step_num.append([step_init[joint]])
        for i, step in enumerate(step_dir[joint]):
            step_time[joint].append(step_time[joint][-1] + max(step_gap_1[joint][i], step_gap_2[joint][i]))
            step_num[joint].append(step_num[joint][-1] + step)
        total_time = max(total_time, step_time[joint][-1])

    end_time = time.time()

    print(f'time: {end_time - start_time}')

    for joint in range(4):
        step_num[joint].append(step_num[joint][-1])
        step_time[joint].append(total_time)
        plt.plot(step_time[joint], step_num[joint], linestyle='-', color=colors[joint])
    
    plt.show()


move([3, 0.5, 0])
