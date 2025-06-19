import threading
import os
import time
import sys
import json
import signal
import asyncio

import websockets
import pigpio
import http.server
import ssl
import pathlib


from enum import Enum
import argparse
import math
from os import path

import arm_control as arm
import straw_control as straw
import pump_control as pump
import carbonator_control as carbonator
import led_control as led
import ultrasonic_control as ultrasonic
# import voice


straw.disable()
arm.disable()
pump.disable()
carbonator.disable()
led.disable()


async def voice_order(voice_name, voice_ingredients, voice_carbonation):
    print(f"VOICE ORDER RECEIVED")
    print(f"Drink Name: {voice_name}")
    print(f"Ingredients: {voice_ingredients}")
    print(f"Carbonation: {voice_carbonation}%")

    pour = False
    if state == State.UNWATCHED or state == State.STANDBY:
        queue.append('voice')
        pour = True

    if pour:
        full = True
        alcohol = 0
        for ingredient in voice_ingredients:
            alcohol += voice_ingredients[ingredient] * ingredients[ingredient]['abv'] / DRINK_OZ
            if 'empty' in ingredients[ingredient] and ingredients[ingredient]["empty"]:
                full = False
        if full:
            add_drink('voice', alcohol)
            asyncio.create_task(pour_cycle('voice', voice_name, voice_ingredients, voice_carbonation))
            return f"Order confirmed: {voice_name} with {voice_ingredients}"
        else:
            await state_reset()
            return f"Order failed: {voice_name} with {voice_ingredients}, I'm missing ingredients"
    else:
        return f"Order failed: {voice_name} with {voice_ingredients}, I'm busy with another customers drink, please wait"


async def cup_placed():
    global watchers
    print('cup placed')
    # voice.start(voice_order)
    watchers += 1
    if watchers == 1:
        await watched()


async def cup_removed():
    global watchers
    print('cup removed')
    # await voice.stop()
    watchers -= 1
    if watchers == 0:
        await unwatched()


class State(Enum):
    UNWATCHED = 0
    STANDBY = 1
    QUEUED = 2
    POURING = 3
    CANCELLING = 4
    FINISHED = 5
    CLEANING = 6


DRINK_OZ = 0.6

connection_list = []
queue = []
users = {}
drinks = {}
ingredients = {}

curr_order = {
    'uuid': '',
    'num': 0,
    'drink': '',
    'ingredients': []
}

args = False

pi = pigpio.pi()

PRESSURE_EMPTY = 950

# TRIGGER_PIN = 23
# ECHO_PIN = 24

trigger_start = 0
cup = True

save_drinks = False
save_ingredients = False
save_users = False
save_order = False

SLEEP_TIMEOUT = 90
sleep_time = SLEEP_TIMEOUT


async def sleep_timer():
    global sleep_time
    while True:
        sleep_time += 1
        if sleep_time == 5:
            await straw.lift()
        if sleep_time == SLEEP_TIMEOUT:
            arm.disable()
            pump.disable()
            # clear_steps = pump.get_steps(pump.CLEAR_VOLUME, 1, 0)
            # await pump.pump(-clear_steps, frequency=50, zero=True)
            # sleep_time += 1
        await asyncio.sleep(60)


async def wake():
    global sleep_time
    # while sleep_time == SLEEP_TIMEOUT:
    #     await asyncio.sleep(0.1)
    if sleep_time >= SLEEP_TIMEOUT:
        await arm.enable()
        await pump.enable()
    sleep_time = 0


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

##########################################

async def set_state(new_state):
    global state, save_drinks, save_ingredients, save_users, save_order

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
        if save_order:
            save_order = False
            save_order_file()

####################################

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
        return

    while True:
        index = state.value

        led.set(rgb_state[index], 1)
        await asyncio.sleep(0.25)
        led.set(rgb_state[index], 0.3)
        await asyncio.sleep(0.25)

#######################################


def signal_handler(sig, frame):
    print('SIG Handler: ' + str(sig), flush=True)
    if pi is None:
        print('signal_handler skipped for testing', flush=True)
    else:
        straw.disable()
        arm.disable()
        pump.disable()
        carbonator.disable()
        led.disable()
        pi.stop()

    # tracking.DB.backup_db()
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

#####################################

loc = pathlib.Path(__file__).parent.absolute()
drink_io_folder = str(loc)


def load_config():
    global drinks, ingredients, songs, users, curr_order

    with open(path.join(drink_io_folder, 'ingredients_2.json'), 'r') as f:
        ingredients = json.loads(f.read())
        ingredients = dict(sorted(ingredients.items()))

    with open(path.join(drink_io_folder, 'recipes.json'), 'r') as f:
        drinks = json.loads(f.read())
        # volumes = []
        # for drink in drinks:
        #     volume = 0
        #     for ingredient in drinks[drink]:
        #         volume += drinks[drink][ingredient]
        #     volumes.append((drink, volume))
        # volumes = sorted(volumes, key=lambda x: x[1])
        # for i in range(len(volumes)):
        #     print(f'{volumes[i][0]}: {volumes[i][1]}')

    # with open(path.join(drink_io_folder, 'songs.json'), 'r') as f:
    #     songs = json.loads(f.read())

    with open(path.join(drink_io_folder, 'users.json'), 'r') as f:
        users = json.loads(f.read())

    with open(path.join(drink_io_folder, 'order.json'), 'r') as f:
        curr_order = json.loads(f.read())
        curr_order['num'] += 1

# helper functions

def standardize_config():
    for name in ingredients:
        if 'abv' not in ingredients[name]:
            ingredients[name]['abv'] = 0
        if 'density' not in ingredients[name]:
            ingredients[name]['density'] = 1
        if 'carbonation' not in ingredients[name]:
            ingredients[name]['carbonation'] = 0
        if 'input_carbonation' not in ingredients[name]:
            ingredients[name]['input_carbonation'] = 0

def sort_ingredients():
    global ingredients
    ingredients_sorted = {}
    # for k, v in ingredients.values():
    for k in sorted(list(ingredients.keys()), key = lambda x: ingredients[x]['square']):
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
    with open(path.join(drink_io_folder, 'ingredients_2.json'), 'w') as f:
        json.dump(ingredients, f, indent=4)
        print("----save ingredients done----", flush=True)

def save_users_file():
    print("----save user start----", flush=True)
    with open(path.join(drink_io_folder, 'users.json'), 'w') as f:
        json.dump(users, f, indent=4)
        print("----save user done----", flush=True)

def save_order_file():
    print("----save order start----", flush=True)
    with open(path.join(drink_io_folder, 'order.json'), 'w') as f:
        json.dump(curr_order, f, indent=4)
        print("----save order done----", flush=True)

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

def save_order_safe():
    global save_order
    if state == State.UNWATCHED or state == State.STANDBY:
        save_order = False
        save_order_file()
    else:
        save_order = True


load_config()
standardize_config()
save_ingredients_file()
# sort_ingredients()
# save_ingredients_file()

cancel_pour = False


# try:
#     sys.path.insert(0, str(pathlib.Path(__file__).parent.joinpath('secrets').resolve()))
#     import secret_keys
# except:
#     print_red('no secrets found for discord')

# intents = discord.Intents.default()
# # https://discordpy.readthedocs.io/en/stable/ext/commands/api.html#discord.ext.commands.Bot
# intents.message_content = True
# bot = commands.Bot(command_prefix='!', intents=intents)

# connected_channel = None
# drink maker channel id: 1158614956107894854
# @bot.event
# async def on_ready():
#     global connected_channel
#     print_green(f'{bot.user.name} has connected to Discord!')
#     connected_channel = bot.get_channel(1158614956107894854)
#     await connected_channel.send(f'drink maker started at {time.time()}')

# await connected_channel.send(f'message to send')
# bot.run(secret_keys.DISCORD_HOUSE_BOT_TOKEN)


async def pour_cycle(uuid, drink_name, recipe, carbonation):
    global cancel_pour, ingredients

    curr_order['uuid'] = uuid
    curr_order['num'] += 1
    curr_order['drink'] = drink_name
    curr_order['ingredients'] = recipe

    dirty = False
    total_volume = 0

    await set_state(State.POURING)

    # await wake()
    await arm.enable()
    await pump.enable()

    await straw.lift()

    await pump.pump(-pump.TIP_CLEAR, zero=True)
    await pump.pump(pump.TIP_CLEAR, zero=True)

    if carbonation > 0:
        await carbonator.catch()

    for ingredient in recipe:
        if await check_cancel(): break

        volume = pump.get_ml(recipe[ingredient])
        density = ingredients[ingredient]["density"]
        input_carbonation = ingredients[ingredient]["input_carbonation"]

        print(f'Ingredient: {ingredient}, Square: {ingredients[ingredient]["square"]}, Volume(ml): {volume}')

        if volume <= 0: continue

        total_volume += volume

        if await check_cancel(): break
        await arm.move_square(ingredients[ingredient]["square"])
        
        if await check_cancel(): break
        dirty = True
        await straw.lower()

        if await check_cancel(): break
        steps = pump.get_steps(volume, density, input_carbonation)
        pressure = await pump.pump(steps)
        print(f'pressure: {pressure}')

        await straw.lift()

        if pressure >= PRESSURE_EMPTY and volume >= 14.5:
            print(f"ingredient empty", flush=True)
            # send discord message to channel: 1158614956107894854
            # ingredients[ingredient]["empty"] = True
            # save_ingredients_safe()
            # await broadcast_config()
 
        # cleaning outside
        # move over bucket first because of dripping when pumping
        if await check_cancel(): break
        await arm.move_square(ingredients['water']["square"])

        if await check_cancel(): break
        clear_steps = pump.get_steps(pump.CLEAR_VOLUME, density, input_carbonation)
        await pump.pump(clear_steps, zero=True)

        if await check_cancel(): break
        await straw.lower()
        await straw.lift()
        await pump.pump(-pump.TIP_CLEAR, zero=True)
        await pump.pump(pump.TIP_CLEAR, zero=True)


    if carbonation > 0:
        if not await check_cancel():
            await carbonator.carbonate(carbonation * 0.01)
        await carbonator.vent()
        await carbonator.open()
        clear_steps = pump.get_steps(carbonator.CLEAR_VOLUME, 1, 0)
        await pump.pump(clear_steps, zero=True)

    await set_state(State.FINISHED)

    await ultrasonic.removal()

    cancel_pour = False
    queue[0] = "cleaning"
    await set_state(State.CLEANING)

    if dirty:
        # cleaning inside and outside
        await arm.move_square(ingredients['dunk water']["square"])

        await straw.lower()

        if carbonation > 0:
            await carbonator.catch()
            clean_steps = pump.get_steps(total_volume, 1, 0)
            await pump.pump(clean_steps, zero=True)
        else:
            clean_steps = pump.get_steps(pump.CLEAN_VOLUME, 1, 0)
            await pump.pump(clean_steps, zero=True)

        await straw.lift()

        clear_steps = pump.get_steps(pump.CLEAR_VOLUME, density, input_carbonation)
        await pump.pump(clear_steps, zero=True)

        if carbonation > 0:
            await carbonator.open()
            clear_steps = pump.get_steps(carbonator.CLEAR_VOLUME, 1, 0)
            await pump.pump(clear_steps, zero=True)

    carbonator.disable()

    pump.disable()

    await arm.stow()
    arm.disable()

    save_order_safe()

    await state_reset()


async def check_cancel():
    global cancel_pour

    if args.testing:
        if cancel_pour:
            await asyncio.sleep(1)
            return True
        return False

    if cancel_pour:
        await straw.lift()
        return True
    return False


#################################################

# class MyHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
#     def end_headers(self):
#         self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
#         self.send_header("Pragma", "no-cache")
#         self.send_header("Expires", "0")
#         http.server.SimpleHTTPRequestHandler.end_headers(self)
        

PORT = 8080

def http_server():
    this_file_directory = pathlib.Path(__file__).parent.resolve().absolute()
    # class CustomHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    #     def translate_path(self, path):
    #         original_path_transformation = super().translate_path(path)
    #         print('path', path, 'original', original_path_transformation)
    #         return os.path.join(str(this_file_directory), original_path_transformation.lstrip("/"))
    # httpd = http.server.ThreadingHTTPServer(('', PORT), CustomHTTPRequestHandler)
    httpd = http.server.ThreadingHTTPServer(('', PORT), http.server.SimpleHTTPRequestHandler)

    httpd.socket = ssl_context.wrap_socket(httpd.socket, server_side=True)

    # httpd.socket = ssl.wrap_socket(httpd.socket, certfile='cert.pem', keyfile='key.pem', server_side=True)
    # print(f'Serving from {this_file_directory}')
    httpd.serve_forever()


#################################################

state = State.UNWATCHED
READY_DURATION = 20
ready_timer = False
ready_time = 0

pour_time = 0
pour_duration = 0

async def ready_start(duration = READY_DURATION):
    global ready_timer, ready_time

    ready_timer = AsyncTimer(duration, ready_end)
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


# userState = NOLINE, OUTLINE, INLINE, FRONTLINE, POURING
async def send_status(socket, uuid):
    message = {
        'type': 'status',
        'queue': queue,
        'state': state.name,
    }
    if state == State.QUEUED:
        message['progress'] = max(0, time.time() - ready_time)
        message['total'] = READY_DURATION
    elif state == State.POURING or state == State.CLEANING:
        message['progress'] = max(0, time.time() - pour_time)
        message['total'] = pour_duration

    if state == State.POURING:
        drinker_uuid = curr_order['uuid']
        message['drink'] = curr_order['drink']
        message['ingredients'] = curr_order['ingredients']
        message['order_num'] = curr_order['num']

        message['drinker_uuid'] = drinker_uuid
        message['drinker_name'] = users[drinker_uuid]['name']
        message['drinker_admin'] = users[drinker_uuid]['admin']
        message['drinker_sex'] = users[drinker_uuid]['sex']
        message['drinker_bac'] = get_bac(drinker_uuid)
        message['drinker_drinks'] = get_drinks(drinker_uuid)
        message['drinker_order_count'] = len(users[drinker_uuid]['drinks'])

    dump = json.dumps(message)
    try:
        await socket.send(dump)
    except:
        print("socket send failed", flush=True)


async def broadcast_status():
    for connection in connection_list:
        if connection['uuid'] is not False:
            await send_status(connection['socket'], connection['uuid'])


async def broadcast_config():
    for connection in connection_list:
        if connection['uuid'] is not False:
            await send_config(connection['socket'])

async def send_config(socket):
    message = {
        'type': 'config',
        'drinks': drinks,
        'ingredients': ingredients,
    }
    dump = json.dumps(message)
    try:
        await socket.send(dump)
    except:
        print("socket send failed", flush=True)


async def send_user(socket, uuid):
    user = users[uuid]
    message = {
        'type': 'user',
        'name': user['name'],
        'weight': user['weight'],
        'sex': user['sex'],
        'drinks': get_drinks(uuid),
        'bac': get_bac(uuid),
        'admin': user['admin'],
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

ONLY_WIFI_REQUESTS = True
async def init_websocket_client(websocket, path=None): # Made path optional
    global state, queue, ready_timer, cancel_pour, ingredients, watchers

    connection_list.append({'socket': websocket, 'uuid': False, 'watching': False})
    address = f'{websocket.remote_address[0]}:{websocket.remote_address[1]}'
    print(f'websocket init - {address}', flush=True)
    
    while True:
        try:
            msg_string = await websocket.recv()
        except:
            print(f'websocket failed - {address}', flush=True)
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
            if msg['type'] == "query" and 'agent' in msg:
                for connection in connection_list:
                    if connection['socket'] == websocket:
                        connection['uuid'] = msg['uuid']
                        break
                if msg['uuid'] in users:
                    print("existing user: " + users[msg['uuid']]['name'])
                    users[msg['uuid']]['agent'] = msg['agent']
                    await send_user(websocket, msg['uuid'])
                else:
                    print("new user")
                    users[msg['uuid']] = {
                        'name': "",
                        'weight': 0,
                        'sex': "",
                        'drinks': [],
                        'admin': False,
                        'agent': msg['agent']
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

            if not args.testing or websocket.remote_address[0] == "192.168.86.1" or users[msg['uuid']]['admin']:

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
                    if name not in drinks or users[msg['uuid']]['admin']:
                        drinks[name] = msg['ingredients']
                        await broadcast_config()
                        save_drinks_safe()
                    print(msg, flush=True)

                elif msg['type'] == 'ingredient-empty' and 'ingredient' in msg and 'empty' in msg:
                    if users[msg['uuid']]['admin']:
                        print(f"{msg['ingredient']} empty: {msg['uuid']}", flush=True)
                        if 'empty' in ingredients[msg['ingredient']]:
                            ingredients[msg['ingredient']]['empty'] = msg['empty']
                            await broadcast_config()
                            save_ingredients_safe()

                elif msg['type'] == 'ingredient-square' and 'ingredient' in msg and 'square' in msg:
                    if users[msg['uuid']]['admin']:
                        print(f"{msg['ingredient']} square: {msg['square']}, {msg['uuid']}", flush=True)
                        if arm.get_coord(msg['square']):
                            ingredients[msg['ingredient']]['square'] = msg['square'].upper()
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

                elif msg['type'] == "pour" and 'name' in msg and 'ingredients' in msg:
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
                            alcohol += msg['ingredients'][ingredient] * ingredients[ingredient]['abv'] / DRINK_OZ
                            if 'empty' in ingredients[ingredient] and ingredients[ingredient]["empty"]:
                                full = False
                        if full:
                            # tracking.DB.record_pour(msg['uuid'], msg['name'], msg['ingredients'])
                            add_drink(msg['uuid'], alcohol)
                            asyncio.create_task(pour_cycle(msg['uuid'], msg['name'], msg['ingredients'], msg['carbonation']))
                            await send_user(websocket, msg['uuid'])
                        else:
                            await state_reset()

                elif msg['type'] == "cancel":
                    if state == State.POURING and queue[0] == msg['uuid']:
                        cancel_pour = True
                        await set_state(State.CANCELLING)


parser = argparse.ArgumentParser()
parser.add_argument('--testing', action='store_true', default=False)
args = parser.parse_args()

ssl_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
ssl_context.load_cert_chain(certfile='fullchain.pem', keyfile='privkey.pem')

threading.Thread(target=http_server, daemon=True).start()

loop = asyncio.new_event_loop()
asyncio.set_event_loop(loop)

async def health_check(path, request_headers):
    print("Health Check Called!")  # To confirm it's reached
    print(f"Path: {path}")
    # request_headers is a websockets.datastructures.Headers object
    print(f"Full Headers: {request_headers}") 
    # origin_header = request_headers.get("Origin")
    # print(f"!!!!!!!! Received Origin in health_check: {origin_header} !!!!!!!!!!") # Make this prominent

    # For this debugging step, always allow the connection if health_check is reached
    return None

async def start_async():
    start_server = await websockets.serve(
        init_websocket_client, 
        "0.0.0.0", 
        8765, 
        ssl=ssl_context,
        # origins=None,
        # process_request=health_check # Add this for debugging
    )
    asyncio.create_task(light())
    asyncio.create_task(ultrasonic.poll(cup_placed, cup_removed))
    # asyncio.create_task(sleep_timer())
    await start_server.wait_closed()

asyncio.run(start_async())
