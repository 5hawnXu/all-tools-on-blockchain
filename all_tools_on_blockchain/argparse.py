"""CLI 参数解析"""
import argparse


def _add_common_args(p: argparse.ArgumentParser):
    """为需要链上访问的工具添加公共参数：proxy、chain、rpc"""
    p.add_argument("-p", "--proxy", default=None, dest="proxy",
                   help="HTTP/SOCKS proxy, e.g. http://127.0.0.1:7890")
    p.add_argument("-c", "--chain", default=1, type=int, dest="chainId",
                   help="Chain ID (default: 1 for Ethereum Mainnet).")
    p.add_argument("--rpc", default=None, dest="rpc",
                   help="Custom RPC URL (overrides WEB3_RPC_URL env var).")


def read_argparse():
    p = argparse.ArgumentParser(description="Read on-chain contract data.")
    p.add_argument("-a", default="", dest="inputAddress", help="Contract address.")
    p.add_argument("-s", default="", dest="slot", help="Storage slot to read (hex).")
    _add_common_args(p)
    return p.parse_args()


def access_control_argparse():
    p = argparse.ArgumentParser(description="Query AccessControl roles for a contract.")
    p.add_argument("-a", required=True, dest="inputAddress", help="Contract address.")
    p.add_argument("-r", "--role", default=None, dest="roleFilter",
                   help="Filter by role name or hash (partial match).")
    p.add_argument("-o", "--output", default=None, dest="output",
                   help="Export to file (.json or .md).")
    _add_common_args(p)
    return p.parse_args()


def similarity_argparse():
    p = argparse.ArgumentParser(description="Compare similarity of Solidity contracts.")
    p.add_argument("-d", "--dir", required=True, dest="directory",
                   help="Directory containing .sol files.")
    p.add_argument("-d2", "--dir2", default=None, dest="directory2",
                   help="Second directory to cross-compare against the first.")
    p.add_argument("-t", "--threshold", default=0.0, type=float, dest="threshold",
                   help="Minimum similarity (0.0-1.0), default 0.0")
    p.add_argument("-o", "--output", default=None, dest="output",
                   help="Export results to file (.csv or .json).")
    return p.parse_args()


def deploy_time_argparse():
    p = argparse.ArgumentParser(description="Query contract deploy time.")
    p.add_argument("-a", required=True, dest="inputAddress", help="Contract address.")
    _add_common_args(p)
    return p.parse_args()


def bytecode_verify_argparse():
    p = argparse.ArgumentParser(description="Verify on-chain bytecode against local file.")
    p.add_argument("-a", required=True, dest="inputAddress", help="Contract address.")
    p.add_argument("-f", "--file", required=True, dest="filepath",
                   help="Local bytecode file (.json artifact or .bin/.hex).")
    p.add_argument("--strict", action="store_true", dest="strict",
                   help="Strict mode: do not ignore metadata differences.")
    _add_common_args(p)
    return p.parse_args()


def tx_info_argparse():
    p = argparse.ArgumentParser(description="Analyze an on-chain transaction.")
    p.add_argument("-t", "--tx", required=True, dest="txHash",
                   help="Transaction hash to analyze.")
    p.add_argument("--decode", action="store_true", dest="decode",
                   help="Attempt to decode input data using Etherscan ABI.")
    _add_common_args(p)
    return p.parse_args()


def privilege_escalation_argparse():
    p = argparse.ArgumentParser(description="Analyze privilege escalation paths in a contract.")
    p.add_argument("-a", required=True, dest="inputAddress", help="Contract address.")
    p.add_argument("-o", "--output", default=None, dest="output",
                   help="Export to file (.json or .md).")
    _add_common_args(p)
    return p.parse_args()


def token_approval_argparse():
    p = argparse.ArgumentParser(description="Analyze token approval risks for an EOA address.")
    p.add_argument("-a", required=True, dest="inputAddress", help="EOA address to analyze.")
    p.add_argument("--token", default=None, dest="tokenAddress",
                   help="Filter by specific token address.")
    p.add_argument("-o", "--output", default=None, dest="output",
                   help="Export to file (.json or .md).")
    _add_common_args(p)
    return p.parse_args()


def upgrade_analyzer_argparse():
    p = argparse.ArgumentParser(description="Analyze proxy contract upgrade safety.")
    p.add_argument("-a", required=True, dest="inputAddress",
                   help="Proxy contract address.")
    p.add_argument("--new-impl", default=None, dest="newImplementation",
                   help="New implementation address to compare against.")
    p.add_argument("-o", "--output", default=None, dest="output",
                   help="Export to file (.json or .md).")
    _add_common_args(p)
    return p.parse_args()
