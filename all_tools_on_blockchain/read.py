"""读取链上合约公开视图数据和存储槽"""
from __future__ import annotations

from prettytable import PrettyTable
import json
from all_tools_on_blockchain.common import etherscan_get

DEFAULT_SLOTS = [
    {"name": "_ROLLBACK_SLOT",        "value": "0x4910fdfa16fed3260ed0e7147f7cc6da11a60208b5b9406d12a635614ffd9143"},
    {"name": "_IMPLEMENTATION_SLOT",  "value": "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc"},
    {"name": "_ADMIN_SLOT",           "value": "0xb53127684a568b3173ae13b9f8a6016e243e63b6e8ee1178d6a717850b5d6103"},
    {"name": "_BEACON_SLOT",          "value": "0xa3f0ad74e5423aebfd80d3ef4346578335a9a72aeaee59ff6cb3582b35133d50"},
]


def has_data(table: PrettyTable) -> bool:
    """判断 PrettyTable 是否有行数据"""
    empty_len = len(table.get_string(start=0, end=0))
    one_row_len = len(table.get_string(end=1))
    return one_row_len > empty_len


def is_contract(web3, address) -> bool:
    """判断地址是否为合约"""
    code = web3.eth.get_code(address)
    return code != b'' and code != b'0x'


def _read_contract_by_slot(web3, address, slot) -> str | None:
    """通过 slot 读取合约存储数据"""
    try:
        storage_value = web3.eth.get_storage_at(address, slot)
        return storage_value.hex()
    except Exception as e:
        print(f"Error reading slot {slot}: {e}")
        return None


def _read_default_slot(web3, address) -> list:
    """读取所有预置 proxy slot"""
    result = []
    for slot in DEFAULT_SLOTS:
        value = _read_contract_by_slot(web3, address, slot["value"])
        result.append({"slot": slot["name"], "value": value})
    return result


def _get_contract_params_info(web3, address, check_proxy_flag, table, extra_data):
    """读取合约 ABI 公开视图函数结果，填充 table 和 extra_data"""
    contract_address = web3.to_checksum_address(address)
    if not is_contract(web3, contract_address):
        print("The address entered is EOA! ! !")
        return

    imp = contract_address
    check_proxy = etherscan_get("", {
        "module": "contract", "action": "getsourcecode", "address": contract_address,
    })
    if not check_proxy or not check_proxy.get("result"):
        print("Failed to fetch contract source info from Etherscan.")
        return

    result = check_proxy["result"][0]

    if check_proxy_flag:
        print(f"Contract Address: {contract_address}")
        print(f"Contract Name: {result['ContractName']}")
        if result.get("Implementation"):
            print(f"Proxy detected.\nImplementation contract: {result['Implementation']}")
            imp = result["Implementation"]
            # 递归读取代理合约本身的 slot 和 ABI（不再递归 check_proxy）
            _get_contract_params_info(web3, contract_address, False, table, extra_data)

        print("Reading data...", end="", flush=True)
        # 读取标准 proxy slot
        for slot_item in _read_default_slot(web3, contract_address):
            table.add_row([contract_address, "slot", slot_item["slot"], slot_item["value"]])

    # 获取实现合约 ABI
    req = etherscan_get("", {
        "module": "contract", "action": "getabi", "address": imp,
    })
    if not req or req.get("status") != "1":
        print(f"\nFailed to fetch ABI for {imp}.")
        return

    contract_abi = json.loads(req["result"])
    contract = web3.eth.contract(address=contract_address, abi=contract_abi)

    for item in contract_abi:
        if item.get("type") != "function":
            continue
        if item.get("stateMutability") not in ("view", "pure"):
            continue

        inputs = item.get("inputs", [])
        try:
            if not inputs:  # 无参数函数
                value = contract.functions[item["name"]]().call()
                if isinstance(value, bytes):
                    value = value.hex()
                if len(str(value)) > 100:
                    extra_data[item["name"]] = value
                    value = f"type: {type(value).__name__}, length: {len(value)} (see extra data)"
                table.add_row([imp, "no params func", item["name"], value])
            else:  # 有参数函数，只展示参数类型提示
                input_types = ", ".join(inp["type"] for inp in inputs)
                table.add_row([imp, "with params func", item["name"], input_types])
        except Exception:
            pass


def read_contract_storage_data(address, slot, web3_instance):
    """读取指定 storage slot 的原始值"""
    if not slot or not address:
        print("Please input address and slot")
        return
    try:
        data = web3_instance.eth.get_storage_at(address, slot)
        print(f"address: {address}\nslot:    {slot}\nvalue:   {data.hex()}")
    except Exception as e:
        print(f"Failed to obtain stored data: {e}")


def read_contract_onchain_public_view_data(address, web3_instance):
    """读取合约所有公开视图函数结果和 proxy slot"""
    table = PrettyTable(["ABI From Which Contract", "Data Type", "Variable Name", "Value｜Input Type"])
    extra_data = {}

    _get_contract_params_info(web3_instance, address, True, table, extra_data)

    print("\r", end="")  # 清除 "Reading data..." 提示

    if has_data(table):
        table.sortby = "Data Type"
        print(table)
    else:
        print("There is no data in the table...")

    if extra_data:
        print("Extra data:", extra_data)
