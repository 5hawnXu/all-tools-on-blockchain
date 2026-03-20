"""分析链上交易详情：基本信息、解码 input、事件日志"""
import json
from datetime import datetime, timezone
from web3 import Web3
from all_tools_on_blockchain.common import etherscan_get


# ─── 常见事件签名 → 名称映射（key 统一带 0x 前缀）────────────────────────────
def _keccak_hex(sig: str) -> str:
    return "0x" + Web3.keccak(text=sig).hex()


KNOWN_EVENTS = {
    _keccak_hex("Transfer(address,address,uint256)"):
        "Transfer(address,address,uint256)",
    _keccak_hex("Approval(address,address,uint256)"):
        "Approval(address,address,uint256)",
    _keccak_hex("OwnershipTransferred(address,address)"):
        "OwnershipTransferred(address,address)",
    _keccak_hex("RoleGranted(bytes32,address,address)"):
        "RoleGranted(bytes32,address,address)",
    _keccak_hex("RoleRevoked(bytes32,address,address)"):
        "RoleRevoked(bytes32,address,address)",
    _keccak_hex("Upgraded(address)"):
        "Upgraded(address)",
    _keccak_hex("AdminChanged(address,address)"):
        "AdminChanged(address,address)",
    _keccak_hex("Paused(address)"):
        "Paused(address)",
    _keccak_hex("Unpaused(address)"):
        "Unpaused(address)",
    _keccak_hex("Deposit(address,uint256)"):
        "Deposit(address,uint256)",
    _keccak_hex("Withdrawal(address,uint256)"):
        "Withdrawal(address,uint256)",
}


def _lookup_event_name(topic0_hex: str) -> str:
    """用 topic0 查找已知事件名称"""
    key = topic0_hex if topic0_hex.startswith("0x") else "0x" + topic0_hex
    return KNOWN_EVENTS.get(key, "(unknown event)")


def _decode_input(input_data: str, to_address: str, web3_instance) -> str:
    """
    尝试通过 Etherscan ABI 解码 calldata。
    成功返回 "funcName(param=value, ...)"，失败返回 selector 字符串。
    """
    if not input_data or input_data in ("0x", "0x0"):
        return "(ETH transfer / no calldata)"
    if len(input_data) < 10:
        return f"(raw data: {input_data})"

    selector = input_data[:10]

    try:
        abi_data = etherscan_get("", {
            "module": "contract", "action": "getabi", "address": to_address,
        })
        if abi_data and abi_data.get("status") == "1":
            abi = json.loads(abi_data["result"])
            checksum = web3_instance.to_checksum_address(to_address)
            contract = web3_instance.eth.contract(address=checksum, abi=abi)
            func_obj, decoded = contract.decode_function_input(input_data)
            params = ", ".join(f"{k}={v}" for k, v in decoded.items())
            return f"{func_obj.fn_name}({params})"
    except Exception:
        pass

    return f"(selector: {selector})"


def _fetch_tx_via_rpc(tx_hash: str, web3_instance):
    """通过 RPC 获取交易、回执和区块"""
    tx = web3_instance.eth.get_transaction(tx_hash)
    receipt = web3_instance.eth.get_transaction_receipt(tx_hash)
    block = web3_instance.eth.get_block(receipt["blockNumber"])
    return tx, receipt, block


def _fetch_tx_via_etherscan(tx_hash: str):
    """
    备选：通过 Etherscan 获取基础交易信息。
    返回 (tx_dict, receipt_dict, block_timestamp) 三元组，部分字段可能为 None。
    """
    tx_data = etherscan_get("", {
        "module": "proxy", "action": "eth_getTransactionByHash",
        "txhash": tx_hash,
    })
    receipt_data = etherscan_get("", {
        "module": "proxy", "action": "eth_getTransactionReceipt",
        "txhash": tx_hash,
    })
    tx = tx_data.get("result") if tx_data else None
    receipt = receipt_data.get("result") if receipt_data else None

    timestamp = None
    if receipt and receipt.get("blockNumber"):
        block_no = int(receipt["blockNumber"], 16)
        bd = etherscan_get("", {
            "module": "block", "action": "getblockreward",
            "blockno": block_no,
        })
        if bd and bd.get("status") == "1":
            timestamp = int(bd["result"]["timeStamp"])
    return tx, receipt, timestamp


def query_tx_info(tx_hash: str, web3_instance, decode_input: bool = False):
    """
    查询并打印交易详情。

    Parameters
    ----------
    tx_hash      : 交易哈希（0x...）
    web3_instance: Web3 实例
    decode_input : 是否尝试解码 calldata（需要 Etherscan ABI）
    """
    print(f"Querying transaction: {tx_hash}")

    # ── 获取数据 ────────────────────────────────────────────────────────────
    use_rpc = True
    try:
        tx, receipt, block = _fetch_tx_via_rpc(tx_hash, web3_instance)
        timestamp = block.get("timestamp", 0)
        block_number = receipt["blockNumber"]
    except Exception as rpc_err:
        print(f"RPC error ({rpc_err}), falling back to Etherscan...")
        use_rpc = False
        tx, receipt, timestamp = _fetch_tx_via_etherscan(tx_hash)
        if not tx or not receipt:
            print("Failed to fetch transaction data.")
            return
        block_number = int(receipt.get("blockNumber", "0x0"), 16)

    # ── 计算字段 ────────────────────────────────────────────────────────────
    if use_rpc:
        status_code = receipt.get("status", -1)
        gas_used = receipt.get("gasUsed", 0)
        gas_limit = tx.get("gas", 0)
        gas_price_wei = tx.get("gasPrice", 0)
        value_wei = tx.get("value", 0)
        from_addr = tx.get("from", "N/A")
        to_addr = tx.get("to")
        input_data = tx.get("input", "0x")
        logs = receipt.get("logs", [])
    else:
        status_code = int(receipt.get("status", "0x0"), 16)
        gas_used = int(receipt.get("gasUsed", "0x0"), 16)
        gas_limit = int(tx.get("gas", "0x0"), 16)
        gas_price_wei = int(tx.get("gasPrice", "0x0"), 16)
        value_wei = int(tx.get("value", "0x0"), 16)
        from_addr = tx.get("from", "N/A")
        to_addr = tx.get("to")
        input_data = tx.get("input", "0x")
        logs = receipt.get("logs", [])

    status_str = "SUCCESS ✓" if status_code == 1 else "FAILED ✗"
    value_eth = Web3.from_wei(value_wei, "ether")
    tx_fee_eth = Web3.from_wei(gas_used * gas_price_wei, "ether")
    gas_price_gwei = Web3.from_wei(gas_price_wei, "gwei")

    dt_str = "N/A"
    if timestamp:
        dt_str = datetime.fromtimestamp(int(timestamp), tz=timezone.utc).strftime(
            "%Y-%m-%d %H:%M:%S UTC"
        )

    # ── 打印基本信息 ─────────────────────────────────────────────────────────
    sep = "=" * 64
    print(f"\n{sep}")
    print(f"  Transaction Details")
    print(sep)
    print(f"  Hash       : {tx_hash}")
    print(f"  Status     : {status_str}")
    print(f"  Block      : {block_number}")
    print(f"  Timestamp  : {dt_str}")
    print(f"  From       : {from_addr}")
    if to_addr:
        print(f"  To         : {to_addr}")
    else:
        print(f"  To         : (contract creation)")
    print(f"  Value      : {value_eth} ETH")
    print(f"  Gas Used   : {gas_used:,} / {gas_limit:,}")
    print(f"  Gas Price  : {gas_price_gwei:.4f} Gwei")
    print(f"  TX Fee     : {tx_fee_eth:.8f} ETH")

    # ── 解码 calldata ────────────────────────────────────────────────────────
    if to_addr:
        if decode_input:
            method = _decode_input(input_data, to_addr, web3_instance)
        else:
            if not input_data or input_data == "0x":
                method = "(ETH transfer / no calldata)"
            else:
                method = f"(selector: {input_data[:10]})  [use --decode to resolve]"
        print(f"  Method     : {method}")

    # ── 事件日志 ─────────────────────────────────────────────────────────────
    print(f"\n  Logs ({len(logs)} event(s)):")
    if logs:
        for i, log in enumerate(logs):
            topics = log.get("topics", [])
            if topics:
                if use_rpc:
                    topic0 = "0x" + topics[0].hex()
                else:
                    topic0 = topics[0]
            else:
                topic0 = "N/A"
            event_name = _lookup_event_name(topic0)
            log_addr = log.get("address", "N/A")
            print(f"    [{i}] {log_addr}")
            print(f"         Event : {event_name}")
            print(f"         Topic0: {topic0}")
    else:
        print("    (no events emitted)")
    print(sep)
