import threading
from types import new_class
import pigpio
import time
import sys
import json
import signal
import pathlib
import asyncio
import websockets
import http.server
import tracking
import subprocess
# import vlc
# from omxplayer.player import OMXPlayer
from enum import Enum
import argparse
from flow_tick_helper import amount_to_flow_ticks
import os
import math
from os import path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from ports import ports


class State(Enum):
    UNWATCHED = 0
    STANDBY = 1
    QUEUED = 2
    POURING = 3
    CANCELLING = 4
    FINISHED = 5
    CLEANING = 6

clear_time = {
    "basement": 10,
    "hottub": 100
}

def get_drinks(uuid):
    user_drinks = users[uuid]['drinks']
    sum = 0
    while len(user_drinks) > 0 and user_drinks[0]['time'] < time.time() - 43200:
        user_drinks.pop(0)
    for drink in user_drinks:
        sum += drink['amount']
    return sum

def get_bac(uuid):
    user = users[uuid]
    # bac = (1 mg of alcohol) / (100 ml of blood)
    if len(user['drinks']) > 0 and user['weight'] > 0:
        if user['sex'] == "male":
            blood = user['weight'] * 0.453592 * 75
        elif user['sex'] == "female":
            blood = user['weight'] * 0.453592 * 65
        else:
            return 0

        user_drinks = user['drinks']
        #alcohol_mult = 17.74 # ml of alcohol per drink
        alcohol_mult = 14 # grams of alcohol per drink
        alcohol = user_drinks[0]['amount'] * alcohol_mult

        for i in range(1, len(user_drinks)):
            alcohol -= (0.015 * (blood / 10) * ((user_drinks[i]['time']-user_drinks[i-1]['time'])/3600))
            if alcohol < 0:
                alcohol = 0
            alcohol += user_drinks[i]['amount'] * alcohol_mult
            
        alcohol -= (0.015 * (blood / 10) * ((time.time()-user_drinks[len(user_drinks)-1]['time'])/3600))

        if alcohol < 0:
            alcohol = 0

        bac = alcohol / (blood / 10)
        return bac
    else:
        return 0

def add_drink(uuid, amount):
    users[uuid]['drinks'].append({'amount': amount, 'time': time.time()})
    print("add drink")

class AsyncTimer:
    def __init__(self, timeout, callback):
        self._timeout = timeout
        self._callback = callback
        self._task = asyncio.ensure_future(self._job())

    async def _job(self):
        await asyncio.sleep(self._timeout)
        await self._callback()

    def cancel(self):
        self._task.cancel()

connection_list = []
queue = []
users = {}
drinks = {}
ingredients = {}

observer_list = []
# song = vlc.MediaPlayer()
args = False

################################################# Setup pi

VALVE_PIN = 6

ENABLE_PIN = 22
PUMP_PIN = 27
PUMP_FREQ = 400

FLOW_PIN = 17
FLOW_PERIOD = 0.25
FLOW_TIMEOUT = 0.25

PAN_PIN = 12
PAN_SPEED = 500
TILT_PIN = 13
TILT_UP = 1200
TILT_DOWN = 1500
TILT_SPEED = 300
SERVO_PERIOD = 0.02

PUMP_RATE = 0.0010149108485
TUBE_VOLUME = 0.581

pan_curr = ports[18]
tilt_curr = TILT_UP

pi = None

TRIGGER_PIN = 23
ECHO_PIN = 24

trigger_start = 0
cup = True

flow_ticks = 0

dirty = False

save_drinks = False
save_ingredients = False
save_users = False

pump_pulse = None

def echo(pin, level, tick):
    global trigger_start, cup
    if level == 1:
        trigger_start = tick
    elif level == 0:
        distance = pigpio.tickDiff(trigger_start, tick)
        if distance > 50 and distance < 1200:
            cup = True
        else:
            cup = False

####################################################

def flow_rise(pin, level, tick):
    global flow_ticks
    if level < 2:
        flow_ticks += 1

##########################################

async def set_state(new_state):
    global state, save_drinks, save_ingredients, save_users

    old_state = state
    state = new_state

    await broadcast_status()

    if state == State.UNWATCHED or state == State.STANDBY:
        if save_users:
            save_users = False
            save_users_file()
        if save_ingredients:
            save_ingredients = False
            save_ingredients_file()
        if save_drinks:
            save_drinks = False
            save_drinks_file()

####################################

RED_PIN = 9
GREEN_PIN = 10
BLUE_PIN = 11

rgb_state = [0] * len(State)
rgb_state[State.UNWATCHED.value] = [0,0,0]
rgb_state[State.STANDBY.value] = [64,64,64]
rgb_state[State.QUEUED.value] = [255,0,255]
rgb_state[State.POURING.value] = [0,0,255]
rgb_state[State.FINISHED.value] = [0,255,0]
rgb_state[State.CANCELLING.value] = [255,0,0]
rgb_state[State.CLEANING.value] = [255,64,0]

async def light():
    if args.testing:
        print('Exiting light thread for testing')
        return

    while True:
        index = state.value
        red = rgb_state[index][0]
        green = rgb_state[index][1]
        blue = rgb_state[index][2]

        pi.set_PWM_dutycycle(RED_PIN, red)
        pi.set_PWM_dutycycle(GREEN_PIN, green)
        pi.set_PWM_dutycycle(BLUE_PIN, blue)
        await asyncio.sleep(0.25)
        pi.set_PWM_dutycycle(RED_PIN, red*0.3)
        pi.set_PWM_dutycycle(GREEN_PIN, green*0.3)
        pi.set_PWM_dutycycle(BLUE_PIN, blue*0.3)
        await asyncio.sleep(0.25)
    

#######################################

def setup_pigpio():
    global pi, pump_pulse

    pi = pigpio.pi()
    if not pi.connected:
        exit()

    pulse_len = round(1000000/PUMP_FREQ/2)
    pi.wave_add_generic([
        pigpio.pulse(1<<PUMP_PIN, 0, pulse_len),
        pigpio.pulse(0, 1<<PUMP_PIN, pulse_len)
    ])
    pump_pulse = pi.wave_create()

    pi.set_mode(ENABLE_PIN, pigpio.OUTPUT)
    pi.write(ENABLE_PIN, 1)

    pi.set_mode(VALVE_PIN, pigpio.OUTPUT)
    pi.write(VALVE_PIN, 1)

    pi.set_mode(FLOW_PIN, pigpio.INPUT)
    pi.set_pull_up_down(FLOW_PIN, pigpio.PUD_OFF)
    pi.callback(FLOW_PIN, pigpio.EITHER_EDGE, flow_rise)
    # pi.set_watchdog(FLOW_PIN, int(FLOW_TIMEOUT*1000))

    pi.set_mode(ECHO_PIN, pigpio.INPUT)
    pi.set_pull_up_down(ECHO_PIN, pigpio.PUD_OFF)
    pi.callback(ECHO_PIN, pigpio.EITHER_EDGE, echo)

    pi.set_mode(TRIGGER_PIN, pigpio.OUTPUT)
    pi.write(TRIGGER_PIN, 0)

    pi.set_mode(RED_PIN, pigpio.OUTPUT)
    pi.set_mode(GREEN_PIN, pigpio.OUTPUT)
    pi.set_mode(BLUE_PIN, pigpio.OUTPUT)

    pi.set_PWM_dutycycle(RED_PIN, 0)
    pi.set_PWM_dutycycle(GREEN_PIN, 0)
    pi.set_PWM_dutycycle(BLUE_PIN, 0)

    pi.set_PWM_frequency(RED_PIN, 200)
    pi.set_PWM_frequency(GREEN_PIN, 200)
    pi.set_PWM_frequency(BLUE_PIN, 200)


def signal_handler(sig, frame):
    print('SIG Handler: ' + str(sig), flush=True)
    if pi is None:
        print('signal_handler skipped for testing', flush=True)
    else:
        pi.wave_tx_stop()
        pi.write(ENABLE_PIN, 1)

        pi.write(VALVE_PIN, 1)
        
        pi.set_PWM_dutycycle(RED_PIN, 0)
        pi.set_PWM_dutycycle(GREEN_PIN, 0)
        pi.set_PWM_dutycycle(BLUE_PIN, 0)

        pi.stop()

    tracking.DB.backup_db()
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

#####################################

loc = pathlib.Path(__file__).parent.absolute()
drink_io_folder = str(loc)


def load_config():

    global drinks, ingredients, songs, users

    with open(path.join(drink_io_folder, 'ingredients.json'), 'r') as f:
        ingredients = json.loads(f.read())

    with open(path.join(drink_io_folder, 'recipes.json'), 'r') as f:
        drinks = json.loads(f.read())

    with open(path.join(drink_io_folder, 'songs.json'), 'r') as f:
        songs = json.loads(f.read())

    with open(path.join(drink_io_folder, 'users.json'), 'r') as f:
        users = json.loads(f.read())

# helper functions

def sort_ingredients():
    global ingredients
    ingredients_sorted = {}
    # for k, v in ingredients.values():
    for k in sorted(list(ingredients.keys()), key = lambda x: ingredients[x]['port']):
        v = ingredients[k]
        ingredients_sorted[k] = v.copy()
    ingredients = ingredients_sorted

def save_drinks_file():
    print("----save drinks start----", flush=True)
    with open(path.join(drink_io_folder, 'recipes.json'), 'w') as f:
        json.dump(drinks, f, indent=4)
        print("----save drinks done----", flush=True)

def save_ingredients_file():
    print("----save ingredients start----", flush=True)
    with open(path.join(drink_io_folder, 'ingredients.json'), 'w') as f:
        json.dump(ingredients, f, indent=4)
        print("----save ingredients done----", flush=True)

def save_users_file():
    print("----save user start----", flush=True)
    with open(path.join(drink_io_folder, 'users.json'), 'w') as f:
        json.dump(users, f, indent=4)
        print("----save user done----", flush=True)

def save_users_safe():
    global save_users
    if state == State.UNWATCHED or state == State.STANDBY:
        save_users = False
        save_users_file()
    else:
        save_users = True

def save_ingredients_safe():
    global save_ingredients
    if state == State.UNWATCHED or state == State.STANDBY:
        save_ingredients = False
        save_ingredients_file()
    else:
        save_ingredients = True

def save_drinks_safe():
    global save_drinks
    if state == State.UNWATCHED or state == State.STANDBY:
        save_drinks = False
        save_drinks_file()
    else:
        save_drinks = True


class MyWatchdogMonitor(FileSystemEventHandler):
    def __init__(self, f_load_config_from_files):
        self.file_to_watch = 'ingredients.json'
        self.f_load_config_from_files = f_load_config_from_files
        
    def on_modified(self, event):
        if event.src_path.endswith(self.file_to_watch):
            print('{} has been changed, refreshing config with up to date values'.format(self.file_to_watch), flush=True)
            self.f_load_config_from_files()

#event_handler = MyWatchdogMonitor(load_config_from_files)
#observer = Observer()
#observer.schedule(event_handler, path=drink_io_folder, recursive=False)
#observer.start()

load_config()
sort_ingredients()
save_ingredients_file()

cancel_pour = False

clean = {
    "water": 3
}

async def check_cancel():
    if pi is None:
        return False
    global cancel_pour, tilt_curr

    if cancel_pour:
        cancel_pour = False
        
        while tilt_curr != TILT_UP:
            tilt_curr = max(tilt_curr - (TILT_SPEED * SERVO_PERIOD), TILT_UP)
            pi.set_servo_pulsewidth(TILT_PIN, int(tilt_curr))
            await asyncio.sleep(SERVO_PERIOD)
        print("tilt up", flush=True)
        
        # await asyncio.sleep(1)

        pi.wave_tx_stop()
        pi.write(ENABLE_PIN, 1)
        
        return True
    return False

async def pour_drink(drink, outlet):
    global pan_curr, tilt_curr, ingredients, dirty, flow_ticks, save_ingredients
    try:
        
        if pi is None:
            print("pour_drink() skipped for testing", flush=True)
            return

        if outlet == 'basement':
            pi.write(VALVE_PIN, 1)
            print("outlet: basement")
        elif outlet == 'hottub':
            pi.write(VALVE_PIN, 0)
            print("outlet: hot tub")

        pi.write(ENABLE_PIN, 0)

        for ingredient in drink:
            if await check_cancel(): return
            if drink[ingredient] <= 0: continue
            pan_goal = ports[ingredients[ingredient]["port"]]
            print("Ingredient: {}, Angle: {}, Amount: {}".format(ingredient, ports[ingredients[ingredient]["port"]], drink[ingredient]), flush=True)
            print("pan align: {} -> {}".format(pan_curr, pan_goal), flush=True)

            await asyncio.sleep(0.5)
            pause = 2
            while pan_curr != pan_goal:
                if await check_cancel(): return
                if pan_goal > pan_curr:
                    pan_curr = min(pan_curr + (PAN_SPEED * SERVO_PERIOD), pan_goal)
                else:
                    pan_curr = max(pan_curr - (PAN_SPEED * SERVO_PERIOD), pan_goal)
                pi.set_servo_pulsewidth(PAN_PIN, int(pan_curr))
                await asyncio.sleep(SERVO_PERIOD)
                pause -= SERVO_PERIOD

            await asyncio.sleep(max(pause, 0.5))

            pi.wave_tx_stop()

            pump_rises = round((drink[ingredient] + TUBE_VOLUME) / PUMP_RATE)
            flow_min = (drink[ingredient] * 21.38) - 8
            print("pump time: {} - {}".format(drink[ingredient], pump_rises), flush=True)

            while tilt_curr != TILT_DOWN:
                if await check_cancel(): return
                tilt_curr = min(tilt_curr + (TILT_SPEED * SERVO_PERIOD), TILT_DOWN)
                pi.set_servo_pulsewidth(TILT_PIN, int(tilt_curr))
                await asyncio.sleep(SERVO_PERIOD)

            dirty = True
            flow_ticks = 0

            pi.wave_chain([
                255, 0, 
                pump_pulse,
                255, 1, pump_rises & 255, pump_rises >> 8
            ])

            while pi.wave_tx_busy():
                if await check_cancel(): return
                await asyncio.sleep(FLOW_PERIOD)

            pi.wave_tx_stop()
            print(f'flow min: {flow_min}, actual : {flow_ticks}')

            while tilt_curr != TILT_UP:
                tilt_curr = max(tilt_curr - (TILT_SPEED * SERVO_PERIOD), TILT_UP)
                pi.set_servo_pulsewidth(TILT_PIN, int(tilt_curr))
                await asyncio.sleep(SERVO_PERIOD)

            print("tilt up done", flush=True)

            pi.wave_chain([
                255, 0, 
                pump_pulse,
                255, 3
            ])

            if flow_ticks < flow_min:
                print("ingredient empty", flush=True)
                ingredients[ingredient]["empty"] = True
                save_ingredients_safe()
                await broadcast_config()

        await asyncio.sleep(clear_time[outlet])
        pi.wave_tx_stop()
        pi.write(ENABLE_PIN, 1)

        print(f'actual: {time.time() - pour_time}, target: {pour_duration}', flush=True)

    except:
        print("pour drink exception", flush=True)


def estimate_time(drink, outlet):
    global pour_time, pour_duration

    pour_time = time.time()
    pour_duration = 0
    est_pan_curr = pan_curr
    for ingredient in drink:
        if drink[ingredient] > 0:
            pour_duration += 1 # buffer
            est_pan_goal = ports[ingredients[ingredient]["port"]]
            pour_duration += 1 + max(2, math.ceil(abs(est_pan_goal - est_pan_curr) / PAN_SPEED / SERVO_PERIOD) * SERVO_PERIOD) # panning time
            est_pan_curr = est_pan_goal
            pour_duration += round((drink[ingredient] + TUBE_VOLUME) / PUMP_RATE) / PUMP_FREQ
            pour_duration += 2 * math.ceil((TILT_DOWN - TILT_UP) / TILT_SPEED / SERVO_PERIOD) * SERVO_PERIOD
            pour_duration += 0.36
    pour_duration += clear_time[outlet]


async def pour_cycle(drink_name, ingredient_list, outlet):
    global cancel_pour, song, cup, dirty

    #################################
    print(drink_name, flush=True)
    # song.stop()
    # print(songs, flush=True)
    # if drink_name in songs:
    #     song = vlc.MediaPlayer("songs/"+songs[drink_name]+".mp4")
    #     print("playing custom", flush=True)
    # else:
    #     song = vlc.MediaPlayer("songs/luigi.mp4")
    #     print("playing default", flush=True)
    # song.play()
    ##############################

    print("pour drink:", flush=True)
    print(ingredient_list, flush=True)

    estimate_time(ingredient_list, outlet)
    await set_state(State.POURING)

    await pour_drink(ingredient_list, outlet)
    #await asyncio.sleep(10)
    print("drink done", flush=True)
    #song.stop()

    if dirty:
        await set_state(State.FINISHED)

        if outlet == 'basement':
            print("waiting for cup remove...")
            cup = True
            timeout = 0
            while cup and timeout < 180:
                pi.gpio_trigger(TRIGGER_PIN, 10, 1)
                timeout += 0.5
                await asyncio.sleep(0.5)
                
            print("cup removed")

        cancel_pour = False

        estimate_time(clean, outlet)
        await set_state(State.CLEANING)
        queue[0] = "cleaning"

        print("pour clean:")
        print(clean, flush=True)
        await pour_drink(clean, outlet)
        print("clean done", flush=True)

        dirty = False

    await state_reset()

#################################################

class MyHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        http.server.SimpleHTTPRequestHandler.end_headers(self)
        

PORT = 8080
import traceback
try:
    import socket
    info = socket.gethostbyname_ex(socket.gethostname())
    print(info)
    local_ip = info[2][0]
    # local_ip = socket.gethostbyname(socket.gethostname())
except:
    local_ip = 'cant_resolve_hostbyname'
    print(traceback.format_exc())

Handler = http.server.SimpleHTTPRequestHandler
def http_server(testing=False):
    httpd = http.server.ThreadingHTTPServer(("", PORT), Handler)
    print(f'http://{local_ip}:{PORT}', flush=True)
    httpd.serve_forever()



#################################################

state = State.UNWATCHED
ready_duration = 20
ready_timer = False
ready_time = 0

pour_time = 0
pour_duration = 0

async def ready_start():
    global ready_timer, ready_time

    ready_timer = AsyncTimer(ready_duration, ready_end)
    ready_time = time.time()


async def ready_end():
    await state_reset()

async def state_reset():
    global queue

    queue.pop(0)
    if len(queue) > 0:
        await ready_start()
        await set_state(State.QUEUED)
    elif watchers > 0:
        await set_state(State.STANDBY)
    else:
        await set_state(State.UNWATCHED)



# status = {}

# status["userState"] = "OUTLINE"

# if state == State.UNWATCHED or state == State.STANDBY:
#     status["userState"] = "NOLINE"
# elif state == State.QUEUED:
#     status["progress"] = max(0, time.time() - ready_time)
#     status["total"] = ready_duration
# elif state == State.POURING:
#     status["progress"] = max(0, time.time() - pour_time)
#     status["total"] = pour_duration
# elif state == State.CLEANING:
#     status["progress"] = max(0, time.time() - pour_time)
#     status["total"] = pour_duration

# for i in range(0, len(queue)):
#     if queue[i] == uuid:
#         status["position"] = i+1
#         if i == 0:
#             if state == State.QUEUED:
#                 status["userState"] = "FRONTLINE"
#             elif state == State.POURING:
#                 status["userState"] = "POURING"
#         else:
#             status["userState"] = "INLINE"
#         break


# userState = NOLINE, OUTLINE, INLINE, FRONTLINE, POURING
async def send_status(socket, uuid):
    message = {
        'status': {
            'queue': queue,
            'makerState': state.name,
            'progress': 0,
            'total': 0,
            'drink': ''
        }
    }
    if state == State.QUEUED:
        message['status']['progress'] = max(0, time.time() - ready_time)
        message['status']['total'] = ready_duration
    elif state == State.POURING or state == State.CLEANING:
        message['status']['progress'] = max(0, time.time() - pour_time)
        message['status']['total'] = pour_duration

    dump = json.dumps(message)
    try:
        await socket.send(dump)
    except:
        print("socket send failed", flush=True)


async def broadcast_status():
    for connection in connection_list:
        print('broadcasting status to', connection['uuid'], flush=True)
        if connection['uuid'] is not False:
            await send_status(connection['socket'], connection['uuid'])


async def broadcast_config():
    for connection in connection_list:
        if connection['uuid'] is not False:
            await send_config(connection['socket'])

async def send_config(socket):
    message = {
        'drinks': drinks,
        'ingredients': ingredients
    }
    dump = json.dumps(message)
    try:
        await socket.send(dump)
    except:
        print("socket send failed", flush=True)


async def send_user(socket, uuid):
    user = users[uuid]
    message = {
        'user': {
            'name': user['name'],
            'weight': user['weight'],
            'sex': user['sex'],
            'drinks': get_drinks(uuid),
            'bac': get_bac(uuid),
            'admin': user['admin']
        }
    }
    dump = json.dumps(message)
    try:
        await socket.send(dump)
    except:
        print("socket send failed", flush=True)

watchers = 0

async def watched():
    if state == State.UNWATCHED:
        await set_state(State.STANDBY)
    # print("first watching user on")

async def unwatched():
    if state == State.STANDBY:
        await set_state(State.UNWATCHED)
    # print("last watching user off")

#################################################


async def init_observer(websocket, path):

    observer_list.append({'socket': websocket, 'uuid': False})
    print("init observer - " + websocket.remote_address[0] + " : " + str(websocket.remote_address[1]), flush=True)

    while True:
        try:
            msg_string = await websocket.recv()
        except:
            print("socket recv FAILED - " + websocket.remote_address[0] + " : " + str(websocket.remote_address[1]), flush=True)
            i=0
            while i < len(observer_list):
                if observer_list[i]['socket'] == websocket:
                    connection_list.pop(i)
                    break
                i += 1
            break

        try:
            msg = json.loads(msg_string)
        except:
            print('NOT JSON: SKIP')
            print(f'msg string: {msg_string}', flush=True)
            continue

        if 'uuid' in msg:
            for connection in observer_list:
                if connection['socket'] == websocket:
                    connection['uuid'] = msg['uuid']
                    break


async def broadcast_observer(drink, ingredients):
    for connection in observer_list:
        if connection['uuid'] is not False:
            await send_observer(connection['socket'], drink, ingredients)

async def send_observer(socket, drink, ingredients):
    uuid = queue[0]
    message = {
        'uuid': uuid,
        'name': users[uuid]['name'],
        'admin': users[uuid]['admin'],
        'sex': users[uuid]['sex'],
        'bac': get_bac(uuid),
        'drinks': get_drinks(uuid),
        'drink': drink,
        'ingredients': ingredients
    }

    dump = json.dumps(message)
    try:
        await socket.send(dump)
    except:
        print("socket send failed", flush=True)


async def init(websocket, path):
    global state, queue, ready_timer, cancel_pour, ingredients, watchers, save_ingredients, save_users

    # if len(connection_list) == 0:
    #     print("first user on")
    
    connection_list.append({'socket': websocket, 'uuid': False, 'watching': False})
    print("init - " + websocket.remote_address[0] + " : " + str(websocket.remote_address[1]), flush=True)
    
    while True:
        try:
            msg_string = await websocket.recv()
        except:
            print("socket recv FAILED - " + websocket.remote_address[0] + " : " + str(websocket.remote_address[1]), flush=True)
            i=0
            while i < len(connection_list):
                if connection_list[i]['socket'] == websocket:
                    # if len(connection_list) == 1:
                    #     print("last user off")
                    if connection_list[i]['watching'] == True:
                        watchers -= 1
                        print("watchers: " + str(watchers))
                        if watchers == 0:
                            await unwatched()
                    connection_list.pop(i)
                    break
                i += 1
            break
        try:
            msg = json.loads(msg_string)
        except:
            print('NOT JSON: SKIP')
            print(f'msg string: {msg_string}', flush=True)
            continue
        # print("socket recv - " + websocket.remote_address[0] + " : " + str(websocket.remote_address[1]), flush=True)
        print(msg, flush=True)
        if 'type' in msg and 'uuid' in msg:
            if msg['type'] == "query":
                if 'agent' in msg:
                    agent = msg['agent']
                else:
                    agent = 'unknown'
                for connection in connection_list:
                    if connection['socket'] == websocket:
                        connection['uuid'] = msg['uuid']
                        break
                if msg['uuid'] in users:
                    print("existing user: " + users[msg['uuid']]['name'])
                    users[msg['uuid']]['agent'] = agent
                    await send_user(websocket, msg['uuid'])
                else:
                    print("new user")
                    users[msg['uuid']] = {
                        'name': "",
                        'weight': 0,
                        'sex': "",
                        'drinks': [],
                        'admin': False,
                        'agent': agent
                    }
                # print(f"Agent: {users[msg['uuid']]['agent']}")
                await send_config(websocket)
                await send_status(websocket, msg['uuid'])

            elif msg['type'] == "visible":
                for connection in connection_list:
                    if connection['socket'] == websocket and connection['watching'] == False:
                        connection['watching'] = True
                        watchers += 1
                        print("watchers: " + str(watchers))
                        if watchers == 1:
                            await watched()

            elif msg['type'] == "hidden":
                # print("hidden")
                for connection in connection_list:
                    if connection['socket'] == websocket and connection['watching'] == True:
                        connection['watching'] = False
                        watchers -= 1
                        print("watchers: " + str(watchers))
                        if watchers == 0:
                            await unwatched()

            if not args.local or websocket.remote_address[0] == "192.168.86.1" or users[msg['uuid']]['admin']:

                if msg['type'] == "user" and 'name' in msg and 'weight' in msg and 'sex' in msg:

                    users[msg['uuid']]['name'] = msg['name']
                    try:
                        weight = float(msg['weight'])
                    except:
                        weight = 0
                    users[msg['uuid']]['weight'] = weight
                    users[msg['uuid']]['sex'] = msg['sex']
                    await send_user(websocket, msg['uuid'])
                    print(msg, flush=True)
                    save_users_safe()

                if msg['type'] == "save" and 'name' in msg and 'ingredients' in msg:
                    name = msg['name']
                    if name not in drinks:
                        drinks[name] = msg['ingredients']
                        await broadcast_config()
                        save_drinks_safe()
                    print(msg, flush=True)

                elif msg['type'] == "ingredient" and 'ingredient' in msg and 'empty' in msg:
                    if users[msg['uuid']]['admin']:
                        print(msg['ingredient'] + " empty: "+msg['uuid'], flush=True)
                        ingredients[msg['ingredient']]["empty"] = msg['empty']
                        await broadcast_config()
                        save_ingredients_safe()                

                elif msg['type'] == "queue":
                    print("queue add", flush=True)

                    new_user = True

                    for i in range(0, len(queue)):
                        if queue[i] == msg['uuid']:
                            new_user = False
                            break
                    if new_user:
                        queue.append(msg['uuid'])
                        if state == State.UNWATCHED or state == State.STANDBY:
                            await ready_start()
                            await set_state(State.QUEUED)
                        else:
                            await broadcast_status()

                elif msg['type'] == "remove":
                    print("queue remove", flush=True)
                    for i in range(0, len(queue)):
                        if queue[i] == msg['uuid']:
                            if i > 0:
                                queue.pop(i)
                                await broadcast_status()
                            elif state == State.QUEUED:
                                ready_timer.cancel()
                                await state_reset()
                            break

                elif msg['type'] == "pour" and 'name' in msg and 'ingredients' in msg and 'outlet' in msg:
                    
                    msg['outlet'] = 'basement'    

                    pour = False
                    if state == State.UNWATCHED or state == State.STANDBY:
                        queue.append(msg['uuid'])
                        pour = True
                    elif state == State.QUEUED:
                        # for i in range(0, len(queue)):
                        #     if queue[i] == msg['uuid']:
                        #         ready_timer.cancel()
                        #         pour = True
                        #         break
                        if queue[0] == msg['uuid']:
                            ready_timer.cancel()
                            pour = True
                    print(f'{pour=}')
                    if pour:
                        full = True
                        alcohol = 0
                        for ingredient in msg['ingredients']:
                            alcohol += msg['ingredients'][ingredient] * ingredients[ingredient]['abv'] / 0.6
                            if ingredients[ingredient]["empty"]:
                                full = False
                        if full:
                            tracking.DB.record_pour(msg['uuid'], msg['name'], msg['ingredients'])
                            # await set_state(State.POURING)
                            add_drink(msg['uuid'], alcohol)
                            await send_observer(msg['name'], msg['ingredients'])
                            asyncio.create_task(pour_cycle(msg['name'], msg['ingredients'], msg['outlet']))
                            await send_user(websocket, msg['uuid'])

                elif msg['type'] == "cancel":
                    if state == State.POURING and queue[0] == msg['uuid']:
                        cancel_pour = True
                        queue[0] = "cancelled"
                        await set_state(State.CANCELLING)

    

parser = argparse.ArgumentParser()
parser.add_argument('--testing', action='store_true', default=False, help='To run webserver without drinkmaker attached')
parser.add_argument('--local', action='store_true', default=False, help='To run webserver without drinkmaker attached')
args = parser.parse_args()

if not args.testing:
    setup_pigpio()

http_thread = threading.Thread(target=http_server, args=[args.testing], daemon=True)
http_thread.start()
# allows prints from http_server to finish to not mess up terminal output

loop = asyncio.new_event_loop()
asyncio.set_event_loop(loop)



import ssl
async def start_async():
    start_server = await websockets.serve(init, "0.0.0.0", 8765)
    await websockets.serve(init_observer, "0.0.0.0", 8766)
    # ssl_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    # start_server = await websockets.serve(init, "0.0.0.0", 1235, ssl=ssl_context)
    asyncio.create_task(light())
    await start_server.wait_closed()

asyncio.run(start_async())
