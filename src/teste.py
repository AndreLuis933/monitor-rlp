import time

from api.socket_client import start_cedro_client, stop_cedro_client

try:
    start_cedro_client()
    while True:
        time.sleep(10)
except KeyboardInterrupt:
    stop_cedro_client()
