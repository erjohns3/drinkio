import math
import time
import matplotlib.pyplot as plt


waist_angle = 0 
shoulder_angle = 0
elbow_angle = 0

l1 = 1
l2 = 1


def hypotenuse(a, b):
    return math.sqrt(a**2 + b**2)

def cosine_angle(a, b, c):
    return math.acos((a**2 + b**2 - c**2) / (2 * a * b))

def cosine_opposite(a, b, y):
    return math.sqrt(a**2 + b**2 - 2*a*b*math.cos(y))

def cosine_adjacent(b, c, y):
    return b*math.cos(y) * math.sqrt(c**2 - b**2 * math.sin(y)**2)
    

    
def get_flat_angle(x, y):
    d = pow(x**2 + y**2, 0.5)
    if y == 0:
        y = 0.00000001
    a0 = math.atan(x / y)
    a1 = math.asin((l2 - d) / l1) + (math.pi / 2)
    a2 = math.pi - a1
    a3 = -a1 - a2
    return [a0, a1, a2, a3]



# def inverse_angle(horo, elbow):



def get_waist(x, y):
    if y == 0:
        return math.pi / 2
    return math.atan(x / y)

def get_shoulder_coord(d, z):
    return cosine_angle(l1, d, l2) + math.asin(z / d)

def get_shoulder_angle(horo, elbow):
    d = cosine_opposite(l1, l2, elbow)
    return math.acos(horo/d) + cosine_angle(l1, d, l2)

def get_elbow_coord(d):
    return cosine_angle(l1, l2, d)

def get_elbow_angle_2(horo, shoulder):
    d = cosine_opposite(l1, horo, shoulder)
    angle1 = cosine_angle(horo, d, l1)
    z = cosine_adjacent(d, l2, math.pi/2 - angle1)
    angle2 = cosine_angle(l2, d, z)
    angle3 = math.pi - shoulder - angle1
    return angle2 + angle3

def get_elbow_angle(horo, shoulder):
    flat = math.acos((l1 * math.cos(shoulder) - horo) / l2)
    top = flat - shoulder
    bot = -flat - shoulder
    return top, bot

def get_elbow_angle_top(horo, shoulder):
    flat = math.acos((l1 * math.cos(shoulder) - horo) / l2)
    return flat - shoulder

def get_elbow_angle_bot(horo, shoulder):
    flat = math.acos((l1 * math.cos(shoulder) - horo) / l2)
    return -flat - shoulder

def get_wrist(shoulder, elbow):
    return -shoulder - elbow

joint_enable_pins = [1,2,3,4]
joint_dir_pins = [1,2,3,4]
joint_pul_pins = [1,2,3,4]
joint_mult = [200/(2*math.pi), 51*200/(2*math.pi), 19*200/(2*math.pi), 200/(2*math.pi)]
max_acc = [0.1, 0.1, 0.1, 0.1]
max_vel = [1, 1, 1, 1]

for i in range(4):
    max_vel[i] *= joint_mult[i]
    max_acc[i] *= joint_mult[i]

angles_curr = [0,-math.pi/2,0,0]



def dip(x, y):

    vert = 20
    horo = hypotenuse(x,y)
    dist = hypotenuse(horo, vert)

    angles_target = inverse_kinematics(x, y, top)
    angles_diff = [x - y for x, y in zip(angles_curr, angles_target)]
    angles_puls = [x * y for x, y in zip(angles_diff, angles_mult)]

    angles_flat = get_flat_angle(x, y)
    angles_diff = [x - y for x, y in zip(angles_curr, angles_target)]

    bottom = 1
    angles_target = inverse_kinematics(x, y, bottom)
    angles_diff = [x - y for x, y in zip(angles_curr, angles_target)]

    # pump

# print(end_time - start_time)

# print(flat_angle(1.4142, 0))
# a = inverse_kinematics(1.4142, 0, 0.6)
# b = inverse_kinematics(1.4142, 0, 0.3)
# c = inverse_kinematics(1.4142, 0, 0.0)

# diffC = [x - y for x, y in zip(a, c)]
# diffB = [x - y for x, y in zip(a, b)]

# per = [x / (y+0.0001) for x, y in zip(diffB, diffC)]


# def inverse_kinematics(x, y, z):
#     d = pow(x**2 + y**2 + z**2, 0.5)
#     # d = np.linalg.norm(pos)
#     if y == 0:
#         y = 0.00000001
#     waist = math.atan(x / y)
#     shoulder = cosine_angle(l1, d, l2) + math.asin(z / d)
#     elbow = cosine_angle(l1, l2, d)
#     wrist = -shoulder - elbow
#     return [waist, shoulder, elbow, wrist]


def inverse_kinematics(a, r, z):
    d = pow(r**2 + z**2, 0.5)
    waist = a
    shoulder = cosine_angle(l1, d, l2) + math.asin(z / d)
    elbow = cosine_angle(l1, l2, d)
    wrist = -shoulder - elbow
    return [waist, shoulder, elbow, wrist]


def test1(x, y, z):
    x = 1.41
    y = 0
    z = 1.41

    horo = hypotenuse(x,y)

    top1, top2, top3, top4 = inverse_kinematics(x, y, z)
    flat1, flat2, flat3, flat4 = get_flat_angle(x, y)
    bot1, bot2, bot3, bot4 = inverse_kinematics(x, y, 0)

    ticks2a = (top2 - flat2) * joint_mult[1]
    ticks2b = (flat2 - bot2) * joint_mult[1]
    ticks3 = (top3 - bot3) * joint_mult[2]

    times2a = [0] * ticks2a
    times2b = [0] * ticks2b
    times3 = [0] * ticks3

    curr_time = 0
    curr_vel = 0
    ticks_accel = min(max_vel[1] // max_accel[1], len(times2a)//2)

    for i in range(len(times2a)):
        times2a[i] = curr_time
        if i < ticks_accel:
            curr_vel += max_accel[1]
        elif i > len(times2a) - ticks_accel:
            curr_vel -= max_accel[1]
        curr_time += 1 / curr_vel

    curr_vel = 0
    ticks_accel = min(max_vel[1] // max_accel[1], len(times2b)//2)
    for i in range(len(times2b)):
        times2b[i] = curr_time
        if i < ticks_accel:
            curr_vel += max_accel[1]
        elif i > len(times2a) - ticks_accel:
            curr_vel -= max_accel[1]
        curr_time += 1 / curr_vel

    times2 = times2a + times2b

    elbow_tick = 0
    prev_time = 0

    for i in range(len(times2a)):
        curr_time = times2a[i]
        diff_time = curr_time - prev_time
        shoulder = top2 - (i / joint_mult[1])
        elbow  = get_elbow_angle_top(horo, shoulder)
        ticks = int((top3 - elbow) * joint_mult[2])
        for j in range(ticks):
            times3[elbow_tick] = ((j+1) / ticks) * diff_time + prev_time
            elbow_tick += 1
        prev_time = curr_time

    for i in range(len(times2b)):
        curr_time = times2b[i]
        diff_time = curr_time - prev_time
        shoulder = top2 - (i / joint_mult[1])
        elbow  = get_elbow_angle_bot(horo, shoulder)
        ticks = int((top3 - elbow) * joint_mult[2])
        for j in range(ticks):
            times3[elbow_tick] = ((j+1) / ticks) * diff_time + prev_time
            elbow_tick += 1
        prev_time = curr_time


def interpolate(curr, next, t):
    return [(next[0]-curr[0])*t+curr[0], (next[1]-curr[1])*t+curr[1], (next[2]-curr[2])*t+curr[2]]


# polar = [a, r, z]

curr_pos = [0, 1.4, 1.4]

# next_pos = [0.3, 0.5, 0.4]


def move(next_pos):
    curr_angles = inverse_kinematics(curr_pos[0], curr_pos[1], curr_pos[2])
    
    ticks = []

    joint_ticks = [0]*4
    joint_dirs = [0]*4
    for i in range(4):
        joint_ticks[i] = []
        joint_dirs[i] = []
    
    t = 0.0001
    while t <= 1:
        pos = interpolate(curr_pos, next_pos, t)
        angles = inverse_kinematics(pos[0], pos[1], pos[2])
        for j in range(4):
            diff = (angles[j] - curr_angles[j]) * joint_mult[j]
            if abs(diff) >= 1:
                curr_angles[j] = angles[j]
                if diff > 0:
                    ticks.append(j+1)
                else:
                    ticks.append(-j-1)
                joint_ticks[j].append(0)
                joint_dirs[j].append(0)
        t += 0.0001
    # print(ticks)
    tick_time = 0
    elapsed = 0
    joint_step = [0]*4
    start = 0
    stop = len(ticks)
    change = 1

    # joint_step = []
    # for joint in range(4):
    #     joint_step.append(len(joint_ticks[joint])-1)
    # start = len(ticks)-1
    # stop = -1
    # change = -1

    for x in range(1):
        tick_time = 0
        joint_time = [0]*4
        curr_vel = [0]*4

        for i in range(start, stop, change):
            joint = abs(ticks[i])-1
            dir = ticks[i] // abs(ticks[i])
            prev_step = joint_step[joint] - change
            if prev_step >= 0 and prev_step < len(joint_dirs[joint]) and dir != joint_dirs[joint][prev_step]:
                curr_vel[joint] = 0
            acc = max_acc[joint] * dir
            if curr_vel[joint] >= max_vel[joint]:
                curr_vel[joint] = max_vel[joint]
                acc = 0
            elif curr_vel[joint] <= -max_vel[joint]:
                curr_vel[joint] = -max_vel[joint]
                acc = 0
            vel = curr_vel[joint]
            if acc == 0:
                t = dir / vel
            else:
                root = math.sqrt(vel*vel + 2*acc*dir)
                t = max((-vel + root) / acc, (-vel - root) / acc)
            # prev_time = tick_time

            tick_time = max(tick_time, joint_time[joint] + t)
            t = tick_time - joint_time[joint]

            # diff_time = tick_time - prev_time
            # elapsed += diff_time * change
            
            # print(elapsed)
            # if t == 0:
            #     acc = 0
            # else:
            #     acc = 2*(1 - vel*t)/(t*t)

            # if joint == 1:
            #     print(f'{tick_time=}, {t=}, {acc=}, {vel=}, {dir=}, {x=}')

            max_t = max(t, joint_ticks[joint][joint_step[joint]])
            joint_ticks[joint][joint_step[joint]] = max_t
            tick_time = max(tick_time, joint_time[joint] + max_t)

            curr_vel[joint] = dir / max_t

            joint_time[joint] = tick_time

            if change == 1:
                joint_dirs[joint][joint_step[joint]] = dir
            joint_step[joint] += change
        
        print(tick_time)
        joint_step = []
        for joint in range(4):
            joint_step.append(len(joint_ticks[joint])-1)
        start = len(ticks)-1
        stop = -1
        change = -1
    
    colors = ['red', 'green', 'blue', 'purple']
    total_time = 0

    for joint in range(4):
        time = 0
        for tick in range(len(joint_ticks[joint])):
            time += joint_ticks[joint][tick]
        if time > total_time:
            total_time = time

    print(total_time)

    for joint in range(4):
        step = 0
        time = 0
        x = [step]
        y = [time]
        for tick in range(len(joint_ticks[joint])):
            time += joint_ticks[joint][tick]
            step += joint_dirs[joint][tick]
            x.append(time)
            y.append(step)
        x.append(tick_time)
        y.append(step)
        plt.plot(x, y, linestyle='-', color=colors[joint])

    plt.show()




def move2(next_pos):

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
    elapsed = 0

    c = 0.0001

    intervals = [0] * int(1/c + 1)
    for i in range(len(intervals)):
        intervals[i] = i * c

    prev_angles = inverse_kinematics(curr_pos[0], curr_pos[1], curr_pos[2])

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

            for joint in range(4):
                disp = curr_disp[joint]
                if disp == 0:
                    continue
                acc = abs(disp) // disp * max_acc[joint]
                vel = prev_vel[joint]

                root = math.sqrt(vel*vel + 2*acc*disp)
                t = max(t, (-vel + root) / acc)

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
        step_num.append([0])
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


move2([0, 1.4, 0])

# start_time = time.time()
# end_time = time.time()
# print(end_time - start_time)

exit()

z = 0.01
b0, b1, b2, b3 = inverse_kinematics(1.41, 0, z)
c0, c1, c2, c3 = b0, b1, b2, b3
d = 0.01

x = []
y0 = []
y1 = []
y2 = []


while z < 1.41:
    z += d
    a0, a1, a2, a3 = b0, b1, b2, b3
    b0, b1, b2, b3 = c0, c1, c2, c3
    c0, c1, c2, c3 = inverse_kinematics(1.41, 0, z)
    # print(f'{z},\t{c1},\t{c2},\t{(c1-b1)/d},\t{(c2-b2)/d},\t{(((c1-b1)/d)-((b1-a1)/d))/d},\t{(((c2-b2)/d)-((b2-a2)/d))/d}')
    # print(f'{z},\t{(c1-b1)/d}')
    
    x.append(z)
    y0.append(c1-b1)
    y1.append(c2-b2)
    y2.append((c1-b1)/(c2-b2))

plt.plot(x, y0, linestyle='-', color='r')
plt.plot(x, y1, linestyle='-', color='g')
# plt.plot(x, y2, linestyle='-', color='b')

plt.show()

