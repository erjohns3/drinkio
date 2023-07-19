import math


waist_angle = 0 
shoulder_angle = 0
elbow_angle = 0

l1 = 19.5
l2 = 19.5



def cosine_law(a, b, c):
    return math.acos((a**2 + b**2 - c**2) / (2 * a * b))
    

def inverse_kinematics(x, y, z):
    d = pow(x**2 + y**2 + z**2, 0.5)
    a0 = math.atan(x / y)
    a1 = cosine_law(l1, d, l2) + math.asin(z / d)
    a2 = cosine_law(l1, l2, d)
    a3 = -a1 - a2
    return [a0, a1, a2, a3]


joint_enable_pins = [1,2,3,4]
joint_dir_pins = [1,2,3,4]
joint_pul_pins = [1,2,3,4]
joint_mult = [50, 200, 100, 30]
joint_accel = 1.5

angles_curr = [0,0,0,0]

def dip(x, y):

    z = 20
    angles_target = inverse_kinematics(x, y, z)
    angles_diff = [x - y for x, y in zip(angles_curr, angles_target)]

