# -*- coding: utf-8 -*-
from all_tools_on_blockchain.argparse import (
    read_argparse, access_control_argparse, similarity_argparse,
    deploy_time_argparse, bytecode_verify_argparse, tx_info_argparse,
    privilege_escalation_argparse, token_approval_argparse, upgrade_analyzer_argparse,
)
from all_tools_on_blockchain.read import read_contract_storage_data, read_contract_onchain_public_view_data
from all_tools_on_blockchain.access_control import display_access_control, export_results
from all_tools_on_blockchain.contract_similarity import compare_contracts, compare_two_directories
from all_tools_on_blockchain.deploy_time import query_deploy_time
from all_tools_on_blockchain.bytecode_verify import verify_bytecode
from all_tools_on_blockchain.tx_info import query_tx_info
from all_tools_on_blockchain.common import setup_proxy, set_chain_id, set_rpc_url, create_web3
from all_tools_on_blockchain.privilege_escalation import analyze_privilege_escalation
from all_tools_on_blockchain.token_approval import analyze_token_approvals
from all_tools_on_blockchain.upgrade_analyzer import analyze_upgrade_safety
from all_tools_on_blockchain.config import load_config


def _init_common(args):
    """统一初始化代理、链 ID 和 RPC URL"""
    if getattr(args, "proxy", None):
        setup_proxy(args.proxy)
    if getattr(args, "chainId", None):
        set_chain_id(args.chainId)
    if getattr(args, "rpc", None):
        set_rpc_url(args.rpc)


def read_contract():
    args = read_argparse()
    try:
        if not args.inputAddress and not args.slot:
            print("Please input address or read slot")
            return
        _init_common(args)
        web3 = create_web3()
        if args.slot:
            read_contract_storage_data(args.inputAddress, args.slot, web3)
        else:
            read_contract_onchain_public_view_data(args.inputAddress, web3)
    except Exception as e:
        print(e)


def query_access_control():
    args = access_control_argparse()
    try:
        _init_common(args)
        web3 = create_web3()
        result = display_access_control(args.inputAddress, web3, args.roleFilter)
        if result and args.output:
            export_results(*result, args.output)
    except Exception as e:
        print(e)


def query_similarity():
    args = similarity_argparse()
    try:
        if args.directory2:
            compare_two_directories(args.directory, args.directory2, args.threshold, args.output)
        else:
            compare_contracts(args.directory, args.threshold, args.output)
    except Exception as e:
        print(e)


def query_deploy():
    args = deploy_time_argparse()
    try:
        _init_common(args)
        query_deploy_time(args.inputAddress, create_web3())
    except Exception as e:
        print(e)


def query_bytecode_verify():
    args = bytecode_verify_argparse()
    try:
        _init_common(args)
        verify_bytecode(args.inputAddress, args.filepath, create_web3(),
                        ignore_metadata=not args.strict)
    except Exception as e:
        print(e)


def query_tx_info_cli():
    args = tx_info_argparse()
    try:
        _init_common(args)
        query_tx_info(args.txHash, create_web3(), decode_input=args.decode)
    except Exception as e:
        print(e)


def query_privilege_escalation():
    args = privilege_escalation_argparse()
    try:
        _init_common(args)
        web3 = create_web3()
        result = analyze_privilege_escalation(args.inputAddress, web3)
        if result and args.output:
            export_results(result, args.output)
    except Exception as e:
        print(e)


def query_token_approval():
    args = token_approval_argparse()
    try:
        _init_common(args)
        web3 = create_web3()
        result = analyze_token_approvals(args.inputAddress, web3, args.tokenAddress)
        if result and args.output:
            export_results(result, args.output)
    except Exception as e:
        print(e)


def query_upgrade_analyzer():
    args = upgrade_analyzer_argparse()
    try:
        _init_common(args)
        web3 = create_web3()
        result = analyze_upgrade_safety(args.inputAddress, web3, args.newImplementation)
        if result and args.output:
            export_results(result, args.output)
    except Exception as e:
        print(e)
