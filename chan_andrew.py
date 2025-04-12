import pathlib
import random
import sys
import datetime
import json
import asyncio
import time
import argparse
import threading

import websocket
from seleniumbase import Driver
from selenium.common.exceptions import InvalidSessionIdException, SessionNotCreatedException
from seleniumbase.common.exceptions import NoSuchElementException
from selenium.webdriver.common.by import By

from helpers import *

PORT = 8766
drinkr_server = '192.168.86.54' # drinkr
print_cyan(f'will connect to {drinkr_server}')

recipes = []


def check_messages():
    message_ids = set()
    initialized = False
    user_data_dir = '/home/andrew/.config/seleniumbase=-google-chrome'
    driver = Driver(uc=True, headed=True, user_data_dir=user_data_dir)

    try:
        driver.uc_open("https://chatgpt.com/c/677abff7-abc0-800c-8dc3-9bccd7b8932d")
    except Exception as e:
        print(e)
        driver.quit()
        exit()

    # print('captcha')
    # driver.uc_gui_click_captcha()

    time.sleep(5)

    while driver.is_element_present('button[data-testid="login-button"]'):
        print('needs login')
        time.sleep(5)

    print('loading...')
    time.sleep(10)
    print('ready...')

    while True:
        message_elements = driver.find_elements('div[data-message-author-role="assistant"][data-message-id]')
        for elem in message_elements:
            id = elem.get_attribute("data-message-id")
            
            if id not in message_ids:
                text_elems = elem.find_elements(By.CSS_SELECTOR, "div.prose:not(.result-streaming) > *")
                for text_elem in text_elems:
                    message_ids.add(id)
                    if initialized:
                        message = text_elem.text
                        print(f'message: {message}')
                        start_string = "Okay, one "
                        end_string = " coming right up"
                        start_index = message.find(start_string)
                        if start_index >= 0:
                            start_index += len(start_string)
                            end_index = message.find(end_string, start_index)
                            if end_index >= 0:
                                drink_name = message[start_index:end_index]
                                print(f'make drink: {drink_name}')
                                if drink_name in recipes:
                                    msg = {
                                        'uuid': drinkr_client.uuid,
                                        'type': 'pour',
                                        'name': drink_name,
                                        'ingredients': recipes[drink_name],
                                        'carbonation': recipes[drink_name]['carbonation']
                                    }
                                    drinkr_client.send(msg)
                                else:
                                    print('----drink not available')

                        start_string = "Okay, I cancelled the "
                        end_string = " order"
                        start_index = message.find(start_string)
                        if start_index >= 0:
                            start_index += len(start_string)
                            end_index = message.find(end_string, start_index)
                            if end_index >= 0:
                                drink_name = message[start_index, end_index]
                                print(f'cancel drink: {drink_name}')
                                if drink_name in recipes:
                                    msg = {
                                        'uuid': drinkr_client.uuid,
                                        'type': 'cancel',
                                    }
                                    drinkr_client.send(msg)
                                else:
                                    print('----drink not available')

        initialized = True
        time.sleep(1)



class DrinkrClient():
    def __init__(self, url, port):
        self.url = url
        self.port = port
        self.client = websocket.WebSocketApp(f"ws://{self.url}:{self.port}", on_error=self.on_error, on_open=self.on_open, on_message=self.on_message, on_close=self.on_close)
        self.app = None
        self.connected = False
        self.uuid = f'listener-{random_letters(10)}'

    def send(self, message):
        if self.app:
            try:
                self.app.send(json.dumps(message))
            except:
                print_stacktrace()

    def start(self):
        while True:
            print('started client')
            self.client.run_forever(ping_interval=10, ping_timeout=9, ping_payload="{\"ok\": \"ok2\"}")
            print('stopped client')
            time.sleep(5)

    def on_message(self, wsapp, message):
        try:
            message = json.loads(message)
            if 'drinks' in message and 'ingredients' in message:
                print_blue('Got drinkmaker drinks and ingredients')
            if 'uuid' in message and 'name' in message:
                print(f'got message from drinkmaker "{message}"')
                print_green('vtube time!')
        except:
            print_stacktrace()

    def on_open(self, wsapp):
        self.connected = True
        self.app = wsapp
        print_blue('Is connected to drinkmaker!')
        
    def on_close(self, wsapp):
        self.connected = False

    def on_error(self, wsapp, error):
        self.connected = False
        print_red('drinkr_on_error, retrying in 1 second...')


drinkr_client = DrinkrClient(drinkr_server, PORT)

# threading.Thread(target=drinkr_client.start(), daemon=True).start()
threading.Thread(target=check_messages, daemon=True).start()

while True:
    time.sleep(1)
    