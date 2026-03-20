# all-tools-on-blockchain

一站式区块链智能合约分析工具集。读取链上数据、查询访问控制角色、比较合约相似度、检查部署时间、验证字节码、分析交易。

[![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

[English](README.md) | 中文

## 功能特性

- 📖 **链上数据读取** - 读取合约公开视图函数和存储槽
- 🔐 **访问控制分析** - 查询 OpenZeppelin AccessControl 角色和成员
- 🔍 **合约相似度比较** - 比较 Solidity 合约代码相似度
- ⏱️ **部署时间查询** - 查询合约部署时间
- ✅ **字节码验证** - 验证链上字节码与本地编译产物是否匹配
- 📊 **交易分析** - 分析链上交易状态、Gas、解码调用数据和事件
- 🛡️ **权限提升分析** - 分析合约中的权限提升路径和危险模式
- 💰 **代币授权检查** - 检查代币授权风险和可疑授权
- 🔄 **可升级合约分析** - 分析可升级合约的安全性

## 安装

```bash
pip install all-tools-on-blockchain
```

## 配置

API 密钥和 RPC 端点可以通过环境变量配置，无需依赖内置默认值：

| 环境变量 | 描述 |
|----------|------|
| `ETHERSCAN_API_KEY` | 你的 Etherscan API 密钥 |
| `WEB3_RPC_URL` | 自定义 RPC 端点（如 Alchemy / Infura） |

设置示例：

```bash
# Windows
set ETHERSCAN_API_KEY=your_api_key_here
set WEB3_RPC_URL=https://eth-mainnet.g.alchemy.com/v2/your_key

# Linux/Mac
export ETHERSCAN_API_KEY=your_api_key_here
export WEB3_RPC_URL=https://eth-mainnet.g.alchemy.com/v2/your_key
```

## 工具列表

| 命令 | 描述 |
|------|------|
| `cread` | 读取链上合约公开视图数据和存储槽 |
| `acl` | 查询 OpenZeppelin AccessControl 角色和成员 |
| `solsim` | 比较目录中 Solidity 合约的相似度 |
| `deploytime` | 查询合约部署时间 |
| `bcverify` | 验证链上字节码与本地编译产物是否匹配 |
| `txinfo` | 分析链上交易（状态、Gas、解码调用数据、事件） |
| `privcheck` | 分析合约中的权限提升路径 |
| `approval` | 检查代币授权风险和可疑授权 |
| `upgcheck` | 分析可升级合约的安全性 |

### 通用选项

以下选项适用于所有访问链上数据的工具（`cread`、`acl`、`deploytime`、`bcverify`、`txinfo`）：

| 选项 | 描述 |
|------|------|
| `-p / --proxy` | HTTP/SOCKS 代理（如 `http://127.0.0.1:7890`） |
| `-c / --chain` | 链 ID（默认：1，以太坊主网） |
| `--rpc` | 自定义 RPC URL（覆盖 `WEB3_RPC_URL` 环境变量） |

---

## 使用说明

### cread — 读取合约数据

读取所有公开视图函数和默认代理存储槽：

```bash
cread -a 0xb916F7A2233C90f7ca7B09f4Ece6aF9feafB8E38
```

读取指定存储槽：

```bash
cread -a 0xb916F7A2233C90f7ca7B09f4Ece6aF9feafB8E38 -s 0x0
```

使用自定义 RPC 和非主网链：

```bash
cread -a 0xYourContract --rpc https://arb1.arbitrum.io/rpc -c 42161
```

输出示例：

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

### acl — 查询访问控制

```bash
acl -a 0xYourContractAddress
```

选项：
- `-r / --role` — 按角色名称或哈希过滤（部分匹配）
- `-o / --output` — 导出结果为 `.json` 或 `.md` 格式
- `-p / --proxy`、`-c / --chain`、`--rpc` — 参见通用选项

---

### solsim — 合约相似度

比较单个目录中的所有 `.sol` 文件：

```bash
solsim -d ./contracts
```

跨目录比较 `.sol` 文件：

```bash
solsim -d ./contracts-v1 -d2 ./contracts-v2
```

导出结果为 CSV 或 JSON：

```bash
solsim -d ./contracts -o results.csv
solsim -d ./contracts-v1 -d2 ./contracts-v2 -o diff.json
```

选项：
- `-d2 / --dir2` — 第二个目录，用于与第一个目录进行交叉比较
- `-t / --threshold` — 最小相似度比率（0.0–1.0，默认 0.0）
- `-o / --output` — 导出结果为 `.csv` 或 `.json` 格式

---

### deploytime — 部署时间

```bash
deploytime -a 0xYourContractAddress
```

---

### bcverify — 字节码验证

验证链上字节码与本地编译产物是否匹配：

```bash
bcverify -a 0xYourContractAddress -f ./artifacts/Contract.json
```

选项：
- `-f / --file` — 本地字节码文件（Hardhat/Foundry JSON 产物，或 `.bin`/`.hex` 文件）
- `--strict` — 严格模式：不忽略元数据差异

---

### txinfo — 交易分析器

通过哈希分析链上交易：

```bash
txinfo -t 0xYourTxHash
```

使用 Etherscan ABI 解码调用数据：

```bash
txinfo -t 0xYourTxHash --decode
```

输出示例：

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

选项：
- `-t / --tx` — 交易哈希（必填）
- `--decode` — 尝试使用 Etherscan ABI 解码调用数据
- `-p / --proxy`、`-c / --chain`、`--rpc` — 参见通用选项

---

### privcheck — 权限提升分析

分析智能合约中的权限提升路径和危险模式：

```bash
privcheck -a 0xYourContractAddress
```

检测内容：
- 未受保护的 `onlyOwner` / `onlyAdmin` 函数
- 中心化风险（单点故障）
- 升级代理风险（UUPS、Transparent、Beacon）
- 自毁功能
- 未检查的 delegatecall 使用
- 闪电贷治理攻击向量
- 多签绕过模式

导出完整安全报告：

```bash
privcheck -a 0xYourContractAddress --report -o security_report.md
```

选项：
- `-a / --address` — 合约地址（必填）
- `--abi` — 本地 ABI JSON 文件（可选，否则从 Etherscan 获取）
- `--report` — 生成完整安全报告
- `-o / --output` — 输出文件路径（支持 `.json`、`.md`、`.html`、`.pdf`）
- `-p / --proxy`、`-c / --chain`、`--rpc` — 参见通用选项

---

### approval — 代币授权风险检查

检查代币授权风险并检测可疑授权：

```bash
approval -a 0xYourAddress
```

检测内容：
- 无限制代币授权（`type(uint256).max`）
- 对未验证合约的授权
- 对具有危险函数合约的授权（sweep、drain 等）
- 与已知跑路技术相关的授权模式
- 授权交易中的抢跑风险

按特定代币过滤：

```bash
approval -a 0xYourAddress --token 0xTokenContract
```

选项：
- `-a / --address` — EOA 或合约地址（必填）
- `--token` — 按特定代币合约地址过滤
- `--proxy`、`-c / --chain`、`--rpc` — 参见通用选项

---

### upgcheck — 可升级合约安全分析器

分析可升级合约的实现安全性和存储布局风险：

```bash
upgcheck -a 0xProxyAddress
```

检测内容：
- 代理和实现之间的存储冲突风险
- 缺失的初始化器/重新初始化器模式
- 未检查的 `upgradeTo` / `upgradeToAndCall` 访问控制
- 实现合约自毁风险
- Beacon 代理中心化风险
- UUPS 实现缺失 `_authorizeUpgrade`

比较两个实现的存储布局安全性：

```bash
upgcheck -a 0xProxyAddress --impl-old 0xOldImpl --impl-new 0xNewImpl
```

选项：
- `-a / --address` — 代理合约地址（必填）
- `--impl-old` — 旧实现地址（用于升级比较）
- `--impl-new` — 新实现地址（用于升级比较）
- `--proxy`、`-c / --chain`、`--rpc` — 参见通用选项

---

## 支持的链

支持 Etherscan V2 API 支持的任何 EVM 兼容链。使用 `-c` 指定链 ID：

| 链 | ID |
|----|----|
| 以太坊 | 1 |
| BSC | 56 |
| Polygon | 137 |
| Arbitrum | 42161 |
| Optimism | 10 |
| Base | 8453 |
| ... | ... |

## 许可证

MIT