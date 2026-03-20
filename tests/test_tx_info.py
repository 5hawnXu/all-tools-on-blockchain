# -*- coding: utf-8 -*-
"""Tests for tx_info.py"""
import pytest
from unittest.mock import patch, MagicMock
from web3 import Web3
from all_tools_on_blockchain.tx_info import (
    _lookup_event_name,
    _decode_input,
    _fetch_tx_via_etherscan,
    query_tx_info,
    KNOWN_EVENTS,
)


class TestLookupEventName:
    def test_known_transfer(self):
        topic0 = "0x" + Web3.keccak(text="Transfer(address,address,uint256)").hex()
        assert "Transfer" in _lookup_event_name(topic0)

    def test_known_approval(self):
        topic0 = "0x" + Web3.keccak(text="Approval(address,address,uint256)").hex()
        assert "Approval" in _lookup_event_name(topic0)

    def test_unknown_event(self):
        result = _lookup_event_name("0x" + "ab" * 32)
        assert "unknown" in result

    def test_without_0x_prefix(self):
        raw = Web3.keccak(text="Paused(address)").hex()
        result = _lookup_event_name(raw)  # no leading "0x"
        assert "Paused" in result


class TestDecodeInput:
    def test_empty_input(self):
        mock_w3 = MagicMock()
        result = _decode_input("0x", "0xAddr", mock_w3)
        assert "no calldata" in result

    def test_none_input(self):
        mock_w3 = MagicMock()
        result = _decode_input(None, "0xAddr", mock_w3)
        assert "no calldata" in result

    def test_short_input(self):
        mock_w3 = MagicMock()
        result = _decode_input("0x1234", "0xAddr", mock_w3)
        assert "raw data" in result

    @patch("all_tools_on_blockchain.tx_info.etherscan_get")
    def test_abi_fetch_fails(self, mock_escan):
        mock_escan.return_value = {"status": "0", "result": "Contract source code not verified"}
        mock_w3 = MagicMock()
        result = _decode_input("0xa9059cbb" + "00" * 60, "0xAddr", mock_w3)
        assert "selector" in result

    @patch("all_tools_on_blockchain.tx_info.etherscan_get")
    def test_decode_success(self, mock_escan):
        # Minimal ERC-20 transfer ABI
        abi = [
            {
                "name": "transfer",
                "type": "function",
                "inputs": [
                    {"name": "to", "type": "address"},
                    {"name": "amount", "type": "uint256"},
                ],
                "outputs": [{"name": "", "type": "bool"}],
                "stateMutability": "nonpayable",
            }
        ]
        import json
        mock_escan.return_value = {"status": "1", "result": json.dumps(abi)}

        mock_w3 = MagicMock()
        to_addr = "0xdAC17F958D2ee523a2206206994597C13D831ec7"
        mock_w3.to_checksum_address.return_value = to_addr

        # Build real calldata using web3
        real_w3 = Web3()
        contract = real_w3.eth.contract(
            address=Web3.to_checksum_address(to_addr), abi=abi
        )
        calldata = contract.encode_abi("transfer", args=[
            Web3.to_checksum_address("0x" + "aa" * 20), 1000
        ])

        mock_w3.eth.contract.return_value = contract
        result = _decode_input(calldata, to_addr, mock_w3)
        assert "transfer" in result


class TestFetchTxViaEtherscan:
    @patch("all_tools_on_blockchain.tx_info.etherscan_get")
    def test_success(self, mock_escan):
        mock_escan.side_effect = [
            {"result": {"blockNumber": "0x10", "gas": "0x5208",
                        "gasPrice": "0x3b9aca00", "value": "0x0",
                        "from": "0xAAA", "to": "0xBBB", "input": "0x"}},
            {"result": {"status": "0x1", "gasUsed": "0x5208",
                        "blockNumber": "0x10", "logs": []}},
            {"status": "1", "result": {"timeStamp": "1609459200"}},
        ]
        tx, receipt, timestamp = _fetch_tx_via_etherscan("0xhash")
        assert tx is not None
        assert receipt is not None
        assert timestamp == 1609459200

    @patch("all_tools_on_blockchain.tx_info.etherscan_get")
    def test_api_failure(self, mock_escan):
        mock_escan.return_value = None
        tx, receipt, timestamp = _fetch_tx_via_etherscan("0xhash")
        assert tx is None
        assert receipt is None


class TestQueryTxInfo:
    def _make_mock_w3(self, status=1, value=0, gas_price=10**9,
                      gas=21000, gas_used=21000, logs=None):
        """构建模拟 Web3 实例"""
        mock_w3 = MagicMock()
        mock_tx = MagicMock()
        mock_tx.__getitem__ = lambda s, k: {
            "from": "0xSender",
            "to": "0xRecipient",
            "value": value,
            "gas": gas,
            "gasPrice": gas_price,
            "input": "0x",
        }[k]
        mock_tx.get = lambda k, d=None: {
            "from": "0xSender",
            "to": "0xRecipient",
            "value": value,
            "gas": gas,
            "gasPrice": gas_price,
            "input": "0x",
        }.get(k, d)

        mock_receipt = MagicMock()
        mock_receipt.__getitem__ = lambda s, k: {
            "blockNumber": 12345,
            "status": status,
            "gasUsed": gas_used,
            "logs": logs or [],
        }[k]
        mock_receipt.get = lambda k, d=None: {
            "blockNumber": 12345,
            "status": status,
            "gasUsed": gas_used,
            "logs": logs or [],
        }.get(k, d)

        mock_block = MagicMock()
        mock_block.get = lambda k, d=None: {"timestamp": 1609459200}.get(k, d)

        mock_w3.eth.get_transaction.return_value = mock_tx
        mock_w3.eth.get_transaction_receipt.return_value = mock_receipt
        mock_w3.eth.get_block.return_value = mock_block
        return mock_w3

    def test_success_tx(self, capsys):
        mock_w3 = self._make_mock_w3(status=1)
        query_tx_info("0xabc123", mock_w3)
        out = capsys.readouterr().out
        assert "SUCCESS" in out
        assert "0xSender" in out
        assert "0xRecipient" in out
        assert "2021-01-01" in out

    def test_failed_tx(self, capsys):
        mock_w3 = self._make_mock_w3(status=0)
        query_tx_info("0xabc123", mock_w3)
        out = capsys.readouterr().out
        assert "FAILED" in out

    def test_with_known_event_log(self, capsys):
        transfer_topic = Web3.keccak(text="Transfer(address,address,uint256)")
        log = MagicMock()
        log.get = lambda k, d=None: {
            "topics": [transfer_topic],
            "address": "0xTokenContract",
        }.get(k, d)
        mock_w3 = self._make_mock_w3(logs=[log])
        query_tx_info("0xabc123", mock_w3)
        out = capsys.readouterr().out
        assert "Transfer" in out
        assert "0xTokenContract" in out

    def test_rpc_failure_fallback(self, capsys):
        mock_w3 = MagicMock()
        mock_w3.eth.get_transaction.side_effect = Exception("connection error")

        with patch("all_tools_on_blockchain.tx_info._fetch_tx_via_etherscan") as mock_fallback:
            mock_fallback.return_value = (None, None, None)
            query_tx_info("0xabc123", mock_w3)

        out = capsys.readouterr().out
        assert "Failed to fetch" in out or "RPC error" in out
