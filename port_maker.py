low = 520
high = 2483
num = 37

ports = []

for i in range(num):
    ports.append(int(low + (i*(high-low)/(num-1))))

print(ports)