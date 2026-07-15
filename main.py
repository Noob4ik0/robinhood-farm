import os, random, time
from web3 import Web3
from eth_account import Account
from dotenv import load_dotenv

load_dotenv()

RPC_URL  = os.getenv("RPC_URL", "https://robinhood-testnet.g.alchemy.com/v2/RhK-ujj2gFJkZhEGX806p")
CHAIN_ID = int(os.getenv("CHAIN_ID", 46630))

PRIVATE_KEYS = [k.strip() for k in os.getenv("PRIVATE_KEYS", "").split(",") if k.strip()]

MIN_DELAY_ACTION  = int(os.getenv("MIN_DELAY_ACTION",  90))
MAX_DELAY_ACTION  = int(os.getenv("MAX_DELAY_ACTION",  420))
MIN_DELAY_ACCOUNT = int(os.getenv("MIN_DELAY_ACCOUNT", 2400))
MAX_DELAY_ACCOUNT = int(os.getenv("MAX_DELAY_ACCOUNT", 4800))
GAS_MULTIPLIER    = float(os.getenv("GAS_MULTIPLIER",  1.3))
MIN_AMOUNT_ETH    = float(os.getenv("MIN_AMOUNT_ETH",  0.0008))
MAX_AMOUNT_ETH    = float(os.getenv("MAX_AMOUNT_ETH",  0.004))

import sys as _sys; _sys.path.insert(0, '/root/bin')
from proxy_utils import load_proxies, find_working_proxy
PROXIES = load_proxies()

WETH_ADDR  = "0x7943e237c7F95DA44E0301572D358911207852Fa"
TSLA_ADDR  = "0xC9f9c86933092BbbfFF3CCb4b105A4A94bf3Bd4E"
AMZN_ADDR  = "0x5884aD2f920c162CFBbACc88C9C51AA75eC09E02"
GM_NFT_ADDR = "0xC21dF1Bb620ebe7f5aE0144df50DE28ce0D47ae7"

WETH_ABI = [
    {"name": "deposit",  "inputs": [], "outputs": [], "type": "function", "stateMutability": "payable"},
    {"name": "withdraw", "inputs": [{"name": "wad", "type": "uint256"}], "outputs": [], "type": "function", "stateMutability": "nonpayable"},
    {"name": "balanceOf","inputs": [{"name": "a", "type": "address"}], "outputs": [{"type": "uint256"}], "type": "function", "stateMutability": "view"},
]
ERC20_ABI = [
    {"name": "approve",  "inputs": [{"name": "_spender", "type": "address"}, {"name": "_value", "type": "uint256"}], "outputs": [{"type": "bool"}], "type": "function", "stateMutability": "nonpayable"},
    {"name": "balanceOf","inputs": [{"name": "a", "type": "address"}], "outputs": [{"type": "uint256"}], "type": "function", "stateMutability": "view"},
]
ERC721_ABI = [
    {"name": "mint", "inputs": [], "outputs": [], "type": "function", "stateMutability": "nonpayable"},
]

DUMMY_BYTECODE = (
    "0x608060405234801561001057600080fd5b5060c0806100206000396000f3fe"
    "6080604052348015600f57600080fd5b506004361060285760003560e01c8063"
    "2e64cec114602d5780636057361d14603f575b600080fd5b60005460405190"
    "815260200160405180910390f35b604e60596004803603810190604a919060"
    "9c565b605b565b005b8060008190555050565b60008135905060968160b2565b"
    "92915050565b60006020828403121560ad5760ac60ad565b5b600060b984828"
    "50160876090565b91505092915050565b60bb8160c1565b811460c557600080"
    "fd5b50565b600081905091905056fea264697066735822122035f1b69e8af68"
    "9f7b15b0b2e6a4df0e9a8d2c7d3f4e5a6b7c8d9e0f1a2b3c464736f6c6343"
    "00081300 33"
).replace(" ", "")

def make_w3(proxy_url):
    return Web3(Web3.HTTPProvider(
        RPC_URL,
        request_kwargs={
            'proxies': {'http': proxy_url, 'https': proxy_url},
            'timeout': 20,
        }
    ))

def get_tx_params(w3, sender, value=0):
    gas_price = int(w3.eth.gas_price * GAS_MULTIPLIER)
    return {
        'from':     sender,
        'nonce':    w3.eth.get_transaction_count(sender),
        'gasPrice': gas_price,
        'chainId':  CHAIN_ID,
        'value':    value,
        'gas':      300_000,
    }

def send_tx(w3, account, tx, tag):
    try:
        signed   = account.sign_transaction(tx)
        tx_hash  = w3.eth.send_raw_transaction(signed.raw_transaction)
        receipt  = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=300)
        status   = "✅ OK" if receipt.status == 1 else "❌ FAIL"
        print(f"{tag} {status} | gas: {receipt.gasUsed} | {tx_hash.hex()[:16]}...")
    except Exception as e:
        print(f"{tag} ❌ Ошибка: {str(e)[:120]}")

def action_wrap(w3, acc, tag):
    amt = w3.to_wei(random.uniform(MIN_AMOUNT_ETH, MAX_AMOUNT_ETH), 'ether')
    bal = w3.eth.get_balance(acc.address)
    if amt > bal - w3.to_wei(0.001, 'ether'):
        print(f"{tag} Wrap пропущен: мало ETH")
        return
    c  = w3.eth.contract(WETH_ADDR, abi=WETH_ABI)
    tx = c.functions.deposit().build_transaction(get_tx_params(w3, acc.address, value=amt))
    print(f"{tag} 🔄 Wrap {w3.from_wei(amt, 'ether'):.4f} ETH → WETH")
    send_tx(w3, acc, tx, tag)

def action_unwrap(w3, acc, tag):
    amt  = w3.to_wei(random.uniform(MIN_AMOUNT_ETH, MAX_AMOUNT_ETH), 'ether')
    c    = w3.eth.contract(WETH_ADDR, abi=WETH_ABI)
    wbal = c.functions.balanceOf(acc.address).call()
    if amt > wbal:
        print(f"{tag} Unwrap пропущен: мало WETH ({w3.from_wei(wbal,'ether'):.4f})")
        return
    tx = c.functions.withdraw(amt).build_transaction(get_tx_params(w3, acc.address))
    print(f"{tag} 🔄 Unwrap {w3.from_wei(amt, 'ether'):.4f} WETH → ETH")
    send_tx(w3, acc, tx, tag)

def action_approve_token(w3, acc, tag):
    # Approve TSLA или AMZN на WETH контракт (никогда другой кошелёк)
    token_addr = random.choice([TSLA_ADDR, AMZN_ADDR])
    token_name = "TSLA" if token_addr == TSLA_ADDR else "AMZN"
    amount     = random.randint(1, 1000) * 10**18
    c  = w3.eth.contract(token_addr, abi=ERC20_ABI)
    tx = c.functions.approve(WETH_ADDR, amount).build_transaction(get_tx_params(w3, acc.address))
    print(f"{tag} ✍️ Approve {token_name} ({amount // 10**18})")
    send_tx(w3, acc, tx, tag)

    # Пауза → revoke
    time.sleep(random.randint(60, 180))
    tx2 = c.functions.approve(WETH_ADDR, 0).build_transaction(get_tx_params(w3, acc.address))
    print(f"{tag} ✍️ Revoke {token_name}")
    send_tx(w3, acc, tx2, tag)

def action_mint_nft(w3, acc, tag):
    c  = w3.eth.contract(GM_NFT_ADDR, abi=ERC721_ABI)
    try:
        tx = c.functions.mint().build_transaction(get_tx_params(w3, acc.address))
        print(f"{tag} 🎨 Mint GM NFT")
        send_tx(w3, acc, tx, tag)
    except Exception as e:
        print(f"{tag} Mint недоступен: {str(e)[:60]}")

def action_deploy(w3, acc, tag):
    tx = {'data': DUMMY_BYTECODE, **get_tx_params(w3, acc.address)}
    print(f"{tag} 🚀 Deploy контракта")
    send_tx(w3, acc, tx, tag)

def action_wrap_unwrap_cycle(w3, acc, tag):
    """Wrap → пауза → Unwrap (имитирует реального пользователя)"""
    action_wrap(w3, acc, tag)
    time.sleep(random.randint(90, 300))
    action_unwrap(w3, acc, tag)

def action_multi_mint_nft(w3, acc, tag):
    """Минт 2-3 NFT с паузами между ними"""
    count = random.randint(2, 3)
    c = w3.eth.contract(GM_NFT_ADDR, abi=ERC721_ABI)
    for i in range(count):
        try:
            tx = c.functions.mint().build_transaction(get_tx_params(w3, acc.address))
            print(f"{tag} 🎨 Multi-Mint NFT [{i+1}/{count}]")
            send_tx(w3, acc, tx, tag)
        except Exception as e:
            print(f"{tag} Multi-Mint недоступен: {str(e)[:60]}")
            break
        if i < count - 1:
            time.sleep(random.randint(60, 180))

def action_full_token_cycle(w3, acc, tag):
    """Wrap → Approve TSLA → Approve AMZN → Unwrap — имитирует DeFi-сессию"""
    action_wrap(w3, acc, tag)
    time.sleep(random.randint(60, 180))

    # approve TSLA
    amount = random.randint(10, 500) * 10**18
    c_tsla = w3.eth.contract(TSLA_ADDR, abi=ERC20_ABI)
    tx = c_tsla.functions.approve(WETH_ADDR, amount).build_transaction(get_tx_params(w3, acc.address))
    print(f"{tag} ✍️ Cycle Approve TSLA ({amount // 10**18})")
    send_tx(w3, acc, tx, tag)
    time.sleep(random.randint(60, 180))

    # approve AMZN
    amount2 = random.randint(10, 500) * 10**18
    c_amzn = w3.eth.contract(AMZN_ADDR, abi=ERC20_ABI)
    tx2 = c_amzn.functions.approve(WETH_ADDR, amount2).build_transaction(get_tx_params(w3, acc.address))
    print(f"{tag} ✍️ Cycle Approve AMZN ({amount2 // 10**18})")
    send_tx(w3, acc, tx2, tag)
    time.sleep(random.randint(90, 240))

    action_unwrap(w3, acc, tag)

ALL_ACTIONS = [
    (action_wrap,             20),
    (action_unwrap,           15),
    (action_approve_token,    18),
    (action_mint_nft,          8),
    (action_deploy,           14),
    (action_wrap_unwrap_cycle, 10),
    (action_multi_mint_nft,    8),
    (action_full_token_cycle,  7),
]

def process(pk, proxy_url, idx):
    pk  = "0x" + pk if not pk.startswith("0x") else pk
    acc = Account.from_key(pk)
    tag = f"[{acc.address[:8]}... w{idx+1:02d}]"

    w3  = make_w3(proxy_url)
    bal = w3.from_wei(w3.eth.get_balance(acc.address), 'ether')

    if bal < 0.001:
        print(f"{tag} Пропущен: мало ETH ({bal:.5f})")
        return

    print(f"\n{tag} 💰 {bal:.5f} ETH | Старт")

    # 3–5 действий за визит, выбираем по весам
    fns, weights = zip(*ALL_ACTIONS)
    num    = random.randint(3, 5)
    chosen = random.choices(fns, weights=weights, k=num)

    for i, fn in enumerate(chosen):
        try:
            fn(w3, acc, tag)
        except Exception as e:
            print(f"{tag} ❌ {fn.__name__}: {str(e)[:100]}")
        if i < num - 1:
            time.sleep(random.randint(MIN_DELAY_ACTION, MAX_DELAY_ACTION))

    print(f"{tag} ✅ Готово\n")

def main():
    if not PRIVATE_KEYS:
        print("Нет ключей в PRIVATE_KEYS!")
        return

    print(f"Robinhood Farm v2 | {len(PRIVATE_KEYS)} кошельков | proxy per-wallet\n")

    while True:
        # Пул индексов — случайно вытаскиваем по одному пока не опустеет
        pool = list(range(len(PRIVATE_KEYS)))

        while pool:
            pick  = random.randrange(len(pool))
            idx   = pool.pop(pick)
            pk    = PRIVATE_KEYS[idx]
            proxy = PROXIES[idx % len(PROXIES)] if PROXIES else None
            delay = random.randint(MIN_DELAY_ACCOUNT, MAX_DELAY_ACCOUNT)
            print(f"⏱ Следующий аккаунт через ~{delay // 60} мин...")
            time.sleep(delay)
            try:
                process(pk, proxy, idx)
            except Exception as e:
                _msg = str(e).lower()
                if any(x in _msg for x in ["proxy","connect","timeout","reset","refused","network","ssl"]):
                    _new = find_working_proxy(exclude=proxy)
                    if _new and _new != proxy:
                        print(f"[wallet-{idx}] 🔄 прокси сменён → {_new.split('@')[-1]}")
                        try:
                            process(pk, _new, idx)
                        except Exception as e2:
                            print(f"[wallet-{idx}] ❌ {e2}")
                    else:
                        print(f"[wallet-{idx}] ❌ {e}")
                else:
                    print(f"[wallet-{idx}] ❌ {e}")

        print("✅ Раунд завершён.\n")

if __name__ == "__main__":
    main()
