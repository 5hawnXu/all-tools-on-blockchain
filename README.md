# all-tools-on-blockchain

All-in-one toolset for blockchain smart contract analysis. Read on-chain data, query access control roles, compare contract similarity, check deploy time, verify bytecode, and analyze transactions.

[![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

English | [中文](README_CN.md)

## Install

```bash
pip install all-tools-on-blockchain
```

## Configuration

API keys and RPC endpoints can be provided via environment variables instead of relying on the built-in defaults:

| Variable | Description |
|----------|-------------|
| `ETHERSCAN_API_KEY` | Your Etherscan API key |
| `WEB3_RPC_URL` | Custom RPC endpoint (e.g. Alchemy / Infura) |

## Tools

| Command | Description |
|---------|-------------|
| `cread` | Read on-chain contract public view data and storage slots |
| `acl` | Query OpenZeppelin AccessControl roles and members |
| `solsim` | Compare similarity of Solidity contracts in a directory |
| `deploytime` | Query contract deployment time |
| `bcverify` | Verify on-chain bytecode against a local compiled artifact |
| `txinfo` | Analyze an on-chain transaction (status, gas, decoded calldata, events) |
| `privcheck` | Analyze privilege escalation paths in contracts |
| `approval` | Check token approval risks and suspicious authorizations |
| `upgcheck` | Analyze upgradeable contract safety |

### Common Options

The following options are available on all tools that access on-chain data (`cread`, `acl`, `deploytime`, `bcverify`, `txinfo`):

| Option | Description |
|--------|-------------|
| `-p / --proxy` | HTTP/SOCKS proxy (e.g. `http://127.0.0.1:7890`) |
| `-c / --chain` | Chain ID (default: 1 for Ethereum Mainnet) |
| `--rpc` | Custom RPC URL (overrides `WEB3_RPC_URL` env var) |

---

## Usage

### cread — Read Contract Data

Read all public view functions and default proxy slots:

```bash
cread -a 0xb916F7A2233C90f7ca7B09f4Ece6aF9feafB8E38
```

Read a specific storage slot:

```bash
cread -a 0xb916F7A2233C90f7ca7B09f4Ece6aF9feafB8E38 -s 0x0
```

Use a custom RPC on a non-mainnet chain:

```bash
cread -a 0xYourContract --rpc https://arb1.arbitrum.io/rpc -c 42161
```

Example output:

```
Contract Address: 0xb916F7A2233C90f7ca7B09f4Ece6aF9feafB8E38
Contract Name: TimedLockBox
+--------------------------------------------+------------------+---------------------------+--------------------------------------------------------------------+
|          ABI From Which Contract           |    Data Type     |       Variable Name       |                         Value|Input Type                          |
+--------------------------------------------+------------------+---------------------------+--------------------------------------------------------------------+
| 0xb916F7A2233C90f7ca7B09f4Ece6aF9feafB8E38 |  no params func  |           owner           |             0x1590a7dc3485cE3D32cDAA7cB60E9F2D68116003             |
| 0xb916F7A2233C90f7ca7B09f4Ece6aF9feafB8E38 |  no params func  |     penaltyPercentage     |                                 5                                  |
| 0xb916F7A2233C90f7ca7B09f4Ece6aF9feafB8E38 |       slot       |        _ADMIN_SLOT        | 0x0000000000000000000000000000000000000000000000000000000000000000 |
| 0xb916F7A2233C90f7ca7B09f4Ece6aF9feafB8E38 | with params func | getUnlockTimeAndLockedEth |                              address                               |
+--------------------------------------------+------------------+---------------------------+--------------------------------------------------------------------+
```

---

### acl — Query Access Control

```bash
acl -a 0xYourContractAddress
```

Options:
- `-r / --role` — Filter by role name or hash (partial match)
- `-o / --output` — Export results to `.json` or `.md`
- `-p / --proxy`, `-c / --chain`, `--rpc` — See Common Options

---

### solsim — Contract Similarity

Compare all `.sol` files within a single directory:

```bash
solsim -d ./contracts
```

Cross-compare `.sol` files between two directories:

```bash
solsim -d ./contracts-v1 -d2 ./contracts-v2
```

Export results to CSV or JSON:

```bash
solsim -d ./contracts -o results.csv
solsim -d ./contracts-v1 -d2 ./contracts-v2 -o diff.json
```

Options:
- `-d2 / --dir2` — Second directory to cross-compare against the first
- `-t / --threshold` — Minimum similarity ratio (0.0–1.0, default 0.0)
- `-o / --output` — Export results to `.csv` or `.json`

---

### deploytime — Deploy Time

```bash
deploytime -a 0xYourContractAddress
```

---

### bcverify — Bytecode Verify

Verify on-chain bytecode matches a local compiled artifact:

```bash
bcverify -a 0xYourContractAddress -f ./artifacts/Contract.json
```

Options:
- `-f / --file` — Local bytecode file (Hardhat/Foundry JSON artifact, or `.bin`/`.hex`)
- `--strict` — Strict mode: do not ignore metadata differences

---

### txinfo — Transaction Analyzer

Analyze an on-chain transaction by hash:

```bash
txinfo -t 0xYourTxHash
```

Decode calldata using Etherscan ABI:

```bash
txinfo -t 0xYourTxHash --decode
```

Example output:

```
Querying transaction: 0xabc...

================================================================
  Transaction Details
================================================================
  Hash       : 0xabc...
  Status     : SUCCESS ✓
  Block      : 19500000
  Timestamp  : 2024-03-14 12:00:00 UTC
  From       : 0xSenderAddress
  To         : 0xRecipientAddress
  Value      : 0.5 ETH
  Gas Used   : 21,000 / 21,000
  Gas Price  : 20.0000 Gwei
  TX Fee     : 0.00042000 ETH
  Method     : transfer(to=0xAAA..., amount=1000000000)

  Logs (1 event(s)):
    [0] 0xTokenContractAddress
         Event : Transfer(address,address,uint256)
         Topic0: 0xddf252ad...
================================================================
```

Options:
- `-t / --tx` — Transaction hash (required)
- `--decode` — Attempt to decode calldata using Etherscan ABI
- `-p / --proxy`, `-c / --chain`, `--rpc` — See Common Options

### privcheck — Privilege Escalation Analysis *(new)*

Analyze smart contracts for privilege escalation paths and dangerous patterns:

```bash
privcheck -a 0xYourContractAddress
```

Detects:
- Unprotected `onlyOwner` / `onlyAdmin` functions
- Centralization risks (single point of failure)
- Upgrade proxy risks (UUPS, Transparent, Beacon)
- Self-destruct capabilities
- Unchecked delegatecall usage
- Flash loan governance attack vectors
- Multi-sig bypass patterns

Export full security report:

```bash
privcheck -a 0xYourContractAddress --report -o security_report.md
```

Options:
- `-a / --address` — Contract address (required)
- `--abi` — Local ABI JSON file (optional, otherwise fetch from Etherscan)
- `--report` — Generate full security report
- `-o / --output` — Output file path (supports `.json`, `.md`, `.html`, `.pdf`)
- `-p / --proxy`, `-c / --chain`, `--rpc` — See Common Options

---

### approval — Token Approval Risk Checker *(new)*

Check token approval risks and detect suspicious authorizations:

```bash
approval -a 0xYourAddress
```

Detects:
- Unlimited token approvals (`type(uint256).max`)
- Approvals to unverified contracts
- Approvals to contracts with dangerous functions (sweep, drain, etc.)
- Approval patterns associated with known rug-pull techniques
- Front-running risks in approval transactions

Filter by specific token:

```bash
approval -a 0xYourAddress --token 0xTokenContract
```

Options:
- `-a / --address` — EOA or contract address (required)
- `--token` — Filter by specific token contract address
- `--proxy`, `-c / --chain`, `--rpc` — See Common Options

---

### upgcheck — Upgradeable Contract Safety Analyzer *(new)*

Analyze upgradeable contracts for implementation safety and storage layout risks:

```bash
upgcheck -a 0xProxyAddress
```

Detects:
- Storage collision risks between proxy and implementation
- Missing initializer / reinitializer patterns
- Unchecked `upgradeTo` / `upgradeToAndCall` access control
- Implementation contract selfdestruct risks
- Beacon proxy centralization risks
- UUPS implementation missing `_authorizeUpgrade`

Compare two implementations for storage layout safety:

```bash
upgcheck -a 0xProxyAddress --impl-old 0xOldImpl --impl-new 0xNewImpl
```

Options:
- `-a / --address` — Proxy contract address (required)
- `--impl-old` — Old implementation address (for upgrade comparison)
- `--impl-new` — New implementation address (for upgrade comparison)
- `--proxy`, `-c / --chain`, `--rpc` — See Common Options

---

## Supported Chains

Any EVM-compatible chain supported by Etherscan V2 API. Use `-c` to specify the chain ID:

| Chain | ID |
|-------|----|
| Ethereum | 1 |
| BSC | 56 |
| Polygon | 137 |
| Arbitrum | 42161 |
| Optimism | 10 |
| Base | 8453 |
| ... | ... |

## License

MIT
