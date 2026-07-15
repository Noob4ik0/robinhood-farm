import time
from web3 import Web3

print("Скрипт запущен. Строка 1")

RPC = "https://robinhood-testnet.g.alchemy.com/v2/RhK-ujj2gFJkZhEGX806p"

print("Строка 2: RPC задан")

w3 = Web3(Web3.HTTPProvider(RPC, request_kwargs={'timeout': 8}))

print("Строка 3: w3 создан")

try:
    connected = w3.is_connected()
    print(f"Строка 4: is_connected() = {connected}")
    if connected:
        print(f"Chain ID: {w3.eth.chain_id}")
        print(f"Последний блок: {w3.eth.block_number}")
    else:
        print("Не подключено")
except Exception as e:
    print(f"Ошибка при проверке: {str(e)}")

print("Скрипт дошёл до конца")
time.sleep(1)
print("Конец теста")
