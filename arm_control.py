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
    

    
def flat_angle(x, y):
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
    return cosine_law(l1, l2, d)

def get_elbow_angle(horo, shoulder):
    d = cosine_opposite(l1, horo, shoulder)
    angle1 = cosine_angle(horo, d, l1)
    z = cosine_adjacent(d, l2, math.pi/2 - angle1)
    angle2 = cosine_angle(l2, d, z)
    angle3 = math.pi - shoulder - angle1
    return angle2 + angle3

def get_wrist(shoulder, elbow):
    return -shoulder - elbow

joint_enable_pins = [1,2,3,4]
joint_dir_pins = [1,2,3,4]
joint_pul_pins = [1,2,3,4]
joint_mult = [50, 200, 100, 30]
joint_accel = 1.5

angles_curr = [0,-math.pi/2,0,0]


get_elbow_angle(1, 1)


def dip(x, y):

    vert = 20
    horo = hypotenuse(x,y)
    dist = hypotenuse(horo, vert)

    angles_target = inverse_kinematics(x, y, top)
    angles_diff = [x - y for x, y in zip(angles_curr, angles_target)]
    angles_puls = [x * y for x, y in zip(angles_diff, angles_mult)]

    angles_flat = flat_angle(x, y)
    angles_diff = [x - y for x, y in zip(angles_curr, angles_target)]

    bottom = 1
    angles_target = inverse_kinematics(x, y, bottom)
    angles_diff = [x - y for x, y in zip(angles_curr, angles_target)]

    # pump

start_time = time.time() 

end_time = time.time()

# print(end_time - start_time)

# print(flat_angle(1.4142, 0))
# a = inverse_kinematics(1.4142, 0, 0.6)
# b = inverse_kinematics(1.4142, 0, 0.3)
# c = inverse_kinematics(1.4142, 0, 0.0)

# diffC = [x - y for x, y in zip(a, c)]
# diffB = [x - y for x, y in zip(a, b)]

# per = [x / (y+0.0001) for x, y in zip(diffB, diffC)]



def inverse_kinematics(x, y, z):
    d = pow(x**2 + y**2 + z**2, 0.5)
    if y == 0:
        y = 0.00000001
    a0 = math.atan(x / y)
    a1 = cosine_angle(l1, d, l2) + math.asin(z / d)
    a2 = cosine_angle(l1, l2, d)
    a3 = -a1 - a2
    return a0, a1, a2, a3


z = 0
b0, b1, b2, b3 = 0,0,0,0
c0, c1, c2, c3 = 0,0,0,0
d = 0.01
while z < 2:
    
    a0, a1, a2, a3 = b0, b1, b2, b3
    b0, b1, b2, b3 = c0, c1, c2, c3
    c0, c1, c2, c3 = inverse_kinematics(0.00001, 0, z)
    z += d
    # print(f'{z},\t{c1},\t{c2},\t{(c1-b1)/d},\t{(c2-b2)/d},\t{(((c1-b1)/d)-((b1-a1)/d))/d},\t{(((c2-b2)/d)-((b2-a2)/d))/d}')
    print(f'{z},\t{(c1-b1)/(c2-b2)}')
    plt.plot(z, (c1-b1)/(c2-b2), marker='o', linestyle='-')  # 'o' for markers, '-' for lines

plt.show()