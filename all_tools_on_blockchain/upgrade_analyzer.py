"""
合约升级安全分析模块
分析可升级合约的安全性和代理模式实现
"""
from typing import List, Dict, Optional, Any, Set, Tuple
from dataclasses import dataclass, field
from enum import Enum
import re
import logging
from .common import get_contract_abi, get_web3_provider, format_address

logger = logging.getLogger(__name__)


class ProxyPattern(Enum):
    """代理模式类型"""
    TRANSPARENT_PROXY = "transparent_proxy"
    UUPS = "uups"
    BEACON_PROXY = "beacon_proxy"
    DIAMOND = "diamond"
    CUSTOM_PROXY = "custom_proxy"
    NO_PROXY = "no_proxy"
    UNKNOWN = "unknown"


class UpgradeRisk(Enum):
    """升级风险类型"""
    NO_INITIALIZATION_LOCK = "no_initialization_lock"
    PUBLIC_UPGRADE_FUNCTION = "public_upgrade_function"
    MISSING_ACCESS_CONTROL = "missing_access_control"
    STORAGE_COLLISION = "storage_collision"
    UNINITIALIZED_PROXY = "uninitialized_proxy"
    SELFDESTRUCT_IN_IMPL = "selfdestruct_in_implementation"
    DELEGATECALL_DANGER = "delegatecall_danger"
    NO_UPGRADE_DELAY = "no_upgrade_delay"
    FUNCTION_CLASH = "function_clash"
    IMPLEMENTATION_NOT_VERIFIED = "implementation_not_verified"


@dataclass
class UpgradeSecurityRisk:
    """升级安全风险"""
    risk_type: UpgradeRisk
    severity: str  # critical, high, medium, low, info
    description: str
    location: str = ""
    recommendation: str = ""
    code_snippet: Optional[str] = None


@dataclass
class StorageSlot:
    """存储槽信息"""
    slot: int
    variable_name: str
    variable_type: str
    contract: str


@dataclass
class ProxyInfo:
    """代理合约信息"""
    proxy_address: str
    implementation_address: Optional[str]
    admin_address: Optional[str]
    pattern_type: ProxyPattern
    is_initialized: bool
    upgrade_count: int = 0
    last_upgrade_block: Optional[int] = None


@dataclass
class UpgradeAnalysisResult:
    """升级分析结果"""
    contract_address: str
    proxy_info: Optional[ProxyInfo]
    risks: List[UpgradeSecurityRisk]
    is_upgradeable: bool
    proxy_pattern: ProxyPattern
    storage_layout: List[StorageSlot]
    implementation_contracts: List[str]
    has_timelock: bool
    has_governance: bool
    
    def get_summary(self) -> Dict[str, Any]:
        """获取分析摘要"""
        critical_count = sum(1 for r in self.risks if r.severity == "critical")
        high_count = sum(1 for r in self.risks if r.severity == "high")
        
        return {
            "contract_address": self.contract_address,
            "is_upgradeable": self.is_upgradeable,
            "proxy_pattern": self.proxy_pattern.value,
            "total_risks": len(self.risks),
            "critical_risks": critical_count,
            "high_risks": high_count,
            "has_timelock": self.has_timelock,
            "has_governance": self.has_governance,
            "implementation_count": len(self.implementation_contracts),
            "storage_slots": len(self.storage_layout)
        }
    
    def get_risk_report(self) -> str:
        """生成风险报告"""
        lines = [
            "=" * 60,
            f"合约升级安全分析报告",
            f"合约地址: {self.contract_address}",
            "=" * 60,
            "",
            f"代理模式: {self.proxy_pattern.value}",
            f"可升级: {'是' if self.is_upgradeable else '否'}",
            f"时间锁: {'有' if self.has_timelock else '无'}",
            f"治理合约: {'有' if self.has_governance else '无'}",
            "",
            "-" * 60,
            "风险摘要:",
            "-" * 60,
        ]
        
        # 按严重程度分组
        by_severity = {
            "critical": [],
            "high": [],
            "medium": [],
            "low": [],
            "info": []
        }
        
        for risk in self.risks:
            by_severity[risk.severity].append(risk)
        
        severity_labels = {
            "critical": "严重",
            "high": "高危",
            "medium": "中危",
            "low": "低危",
            "info": "信息"
        }
        
        for severity in ["critical", "high", "medium", "low", "info"]:
            risks = by_severity[severity]
            if risks:
                lines.append(f"\n{severity_labels[severity]}风险 ({len(risks)}):")
                for risk in risks:
                    lines.append(f"  - {risk.description}")
                    if risk.recommendation:
                        lines.append(f"    建议: {risk.recommendation}")
        
        # 代理信息
        if self.proxy_info:
            lines.extend([
                "",
                "-" * 60,
                "代理合约信息:",
                "-" * 60,
                f"代理地址: {self.proxy_info.proxy_address}",
                f"实现地址: {self.proxy_info.implementation_address or '未知'}",
                f"管理员地址: {self.proxy_info.admin_address or '未知'}",
                f"是否已初始化: {'是' if self.proxy_info.is_initialized else '否'}",
                f"升级次数: {self.proxy_info.upgrade_count}"
            ])
        
        # 实现合约列表
        if self.implementation_contracts:
            lines.extend([
                "",
                "-" * 60,
                "实现合约列表:",
                "-" * 60
            ])
            for impl in self.implementation_contracts:
                lines.append(f"  - {impl}")
        
        lines.append("\n" + "=" * 60)
        
        return "\n".join(lines)


class UpgradeSecurityAnalyzer:
    """升级安全分析器"""
    
    # 代理模式特征
    PROXY_PATTERNS = {
        ProxyPattern.TRANSPARENT_PROXY: {
            "admin_functions": ["admin()", "changeAdmin(address)", "upgradeTo(address)", "upgradeToAndCall(address,bytes)"],
            "implementation_slots": [
                "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc",  # EIP-1967
            ]
        },
        ProxyPattern.UUPS: {
            "implementation_functions": ["upgradeTo(address)", "upgradeToAndCall(address,bytes)"],
            "implementation_slots": [
                "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc",
            ]
        },
        ProxyPattern.BEACON_PROXY: {
            "beacon_functions": ["implementation()", "upgradeTo(address)"],
            "beacon_slots": [
                "0xa3f0ad74e5423aebfd80d3ef4346578335a9a72aeaee59ff6cb3582b35133d50",  # EIP-1967 Beacon
            ]
        },
        ProxyPattern.DIAMOND: {
            "diamond_functions": ["diamondCut(address,address,bytes)", "facetAddress(bytes4)", "facetAddresses()", "facetFunctionSelectors(address)"],
            "diamond_storage": "DiamondStorage"
        }
    }
    
    # 危险操作模式
    DANGEROUS_PATTERNS = {
        "selfdestruct": r'selfdestruct\s*\(',
        "delegatecall": r'\.delegatecall\s*\(',
        "suicide": r'suicide\s*\(',
        "public_upgrade": r'function\s+upgradeTo\s*\(',
        "no_access_control": r'function\s+upgradeTo[^}]+\{[^}]+\}'  # 简化匹配
    }
    
    # 初始化相关
    INITIALIZATION_PATTERNS = {
        "initializer_modifier": "initializer",
        "constructor_init": "constructor",
        "initialize_function": r'function\s+initialize\s*\(',
        "initialized_variable": r'bool\s+.*initialized'
    }
    
    # 存储槽标准位置
    EIP1967_SLOTS = {
        "implementation": "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc",
        "admin": "0xb53127684a568b3173ae13b9f8a6016e243e63b6e8ee1178d6a717850b5d6103",
        "beacon": "0xa3f0ad74e5423aebfd80d3ef4346578335a9a72aeaee59ff6cb3582b35133d50"
    }
    
    def __init__(self, provider_url: Optional[str] = None):
        """初始化分析器"""
        self.provider_url = provider_url
        self._w3 = None
    
    @property
    def w3(self):
        """获取 Web3 实例"""
        if self._w3 is None:
            self._w3 = get_web3_provider(self.provider_url)
        return self._w3
    
    def analyze_contract(
        self,
        contract_address: str,
        abi: Optional[List[Dict]] = None,
        source_code: Optional[str] = None
    ) -> UpgradeAnalysisResult:
        """
        分析合约的升级安全性
        
        Args:
            contract_address: 合约地址
            abi: 合约 ABI
            source_code: 源代码
            
        Returns:
            升级分析结果
        """
        risks: List[UpgradeSecurityRisk] = []
        storage_layout: List[StorageSlot] = []
        implementation_contracts: List[str] = []
        
        # 获取 ABI
        if abi is None:
            abi = get_contract_abi(contract_address, self.provider_url)
        abi = abi or []
        
        # 检测代理模式
        proxy_pattern = self._detect_proxy_pattern(abi, source_code or "")
        
        # 检查是否可升级
        is_upgradeable = self._is_upgradeable(abi, source_code or "")
        
        # 获取代理信息
        proxy_info = None
        if proxy_pattern != ProxyPattern.NO_PROXY:
            proxy_info = self._get_proxy_info(contract_address, proxy_pattern)
            if proxy_info and proxy_info.implementation_address:
                implementation_contracts.append(proxy_info.implementation_address)
        
        # 分析源代码
        if source_code:
            source_risks = self._analyze_source_code(source_code, proxy_pattern)
            risks.extend(source_risks)
            
            # 分析存储布局
            storage_layout = self._analyze_storage_layout(source_code)
        
        # 分析 ABI
        abi_risks = self._analyze_abi_for_upgrade(abi, proxy_pattern)
        risks.extend(abi_risks)
        
        # 检查时间锁和治理
        has_timelock = self._check_timelock(source_code or "", abi)
        has_governance = self._check_governance(source_code or "", abi)
        
        return UpgradeAnalysisResult(
            contract_address=contract_address,
            proxy_info=proxy_info,
            risks=risks,
            is_upgradeable=is_upgradeable,
            proxy_pattern=proxy_pattern,
            storage_layout=storage_layout,
            implementation_contracts=implementation_contracts,
            has_timelock=has_timelock,
            has_governance=has_governance
        )
    
    def _detect_proxy_pattern(
        self,
        abi: List[Dict],
        source_code: str
    ) -> ProxyPattern:
        """检测代理模式类型"""
        func_names = {item.get("name", "") for item in abi if item.get("type") == "function"}
        
        # 检查 Diamond 模式
        diamond_funcs = {"diamondCut", "facetAddress", "facetAddresses", "facetFunctionSelectors"}
        if diamond_funcs.intersection(func_names):
            return ProxyPattern.DIAMOND
        
        # 检查 Transparent Proxy
        transparent_funcs = {"admin", "changeAdmin", "upgradeTo", "upgradeToAndCall"}
        if "admin" in func_names and "upgradeTo" in func_names:
            return ProxyPattern.TRANSPARENT_PROXY
        
        # 检查 Beacon Proxy
        if "implementation" in func_names and "upgradeTo" in func_names:
            # 检查是否有 beacon 相关代码
            if source_code and ("BeaconProxy" in source_code or "beacon" in source_code.lower()):
                return ProxyPattern.BEACON_PROXY
        
        # 检查 UUPS
        if "upgradeTo" in func_names or "upgradeToAndCall" in func_names:
            if source_code:
                # UUPS 通常在实现合约中包含升级函数
                if "UUPS" in source_code or "OwnableUpgradeable" in source_code:
                    return ProxyPattern.UUPS
                # 检查是否有授权控制的升级函数
                if re.search(r'function\s+upgradeTo[^}]+onlyOwner', source_code):
                    return ProxyPattern.UUPS
        
        # 从源代码检测
        if source_code:
            if "TransparentUpgradeableProxy" in source_code:
                return ProxyPattern.TRANSPARENT_PROXY
            if "UUPSUpgradeable" in source_code:
                return ProxyPattern.UUPS
            if "BeaconProxy" in source_code:
                return ProxyPattern.BEACON_PROXY
            if "Diamond" in source_code or "diamondCut" in source_code:
                return ProxyPattern.DIAMOND
            # 检查 delegatecall 使用
            if ".delegatecall(" in source_code:
                return ProxyPattern.CUSTOM_PROXY
        
        return ProxyPattern.NO_PROXY
    
    def _is_upgradeable(self, abi: List[Dict], source_code: str) -> bool:
        """检查合约是否可升级"""
        func_names = {item.get("name", "") for item in abi if item.get("type") == "function"}
        
        # 检查升级相关函数
        upgrade_funcs = {"upgradeTo", "upgradeToAndCall", "setImplementation", "upgrade"}
        if upgrade_funcs.intersection(func_names):
            return True
        
        # 检查源代码
        if source_code:
            upgrade_patterns = [
                r'function\s+upgradeTo',
                r'Upgradeable',
                r'_implementation\s*\(',
                r'_upgradeTo\s*\('
            ]
            for pattern in upgrade_patterns:
                if re.search(pattern, source_code):
                    return True
        
        return False
    
    def _get_proxy_info(
        self,
        contract_address: str,
        pattern: ProxyPattern
    ) -> Optional[ProxyInfo]:
        """获取代理合约信息"""
        try:
            addr = format_address(contract_address)
            
            # 读取实现合约地址
            impl_slot = self.EIP1967_SLOTS["implementation"]
            impl_data = self.w3.eth.get_storage_at(addr, impl_slot)
            implementation = None
            if int(impl_data.hex(), 16) != 0:
                implementation = format_address("0x" + impl_data.hex()[-40:])
            
            # 读取管理员地址
            admin_slot = self.EIP1967_SLOTS["admin"]
            admin_data = self.w3.eth.get_storage_at(addr, admin_slot)
            admin = None
            if int(admin_data.hex(), 16) != 0:
                admin = format_address("0x" + admin_data.hex()[-40:])
            
            # 检查是否初始化
            is_initialized = implementation is not None
            
            return ProxyInfo(
                proxy_address=addr,
                implementation_address=implementation,
                admin_address=admin,
                pattern_type=pattern,
                is_initialized=is_initialized
            )
        except Exception as e:
            logger.warning(f"获取代理信息失败: {e}")
            return None
    
    def _analyze_source_code(
        self,
        source_code: str,
        proxy_pattern: ProxyPattern
    ) -> List[UpgradeSecurityRisk]:
        """分析源代码中的升级安全问题"""
        risks: List[UpgradeSecurityRisk] = []
        lines = source_code.split('\n')
        
        for i, line in enumerate(lines, 1):
            # 检查 selfdestruct
            if re.search(self.DANGEROUS_PATTERNS["selfdestruct"], line):
                risks.append(UpgradeSecurityRisk(
                    risk_type=UpgradeRisk.SELFDESTRUCT_IN_IMPL,
                    severity="critical",
                    description=f"第 {i} 行发现 selfdestruct，可能导致合约被永久销毁",
                    location=f"Line {i}",
                    code_snippet=line.strip(),
                    recommendation="移除 selfdestruct 或添加严格的时间锁和多签控制"
                ))
            
            # 检查 delegatecall
            if re.search(self.DANGEROUS_PATTERNS["delegatecall"], line):
                risks.append(UpgradeSecurityRisk(
                    risk_type=UpgradeRisk.DELEGATECALL_DANGER,
                    severity="high",
                    description=f"第 {i} 行使用 delegatecall，需要确保目标合约可信",
                    location=f"Line {i}",
                    code_snippet=line.strip(),
                    recommendation="验证 delegatecall 目标合约的地址和代码安全性"
                ))
            
            # 检查公共升级函数
            if re.search(r'function\s+upgradeTo\s*\(', line):
                # 检查后续几行是否有访问控制
                context = '\n'.join(lines[i:min(i+10, len(lines))])
                has_access_control = any(mod in context for mod in ['onlyOwner', 'onlyAdmin', 'require(msg.sender'])
                
                if not has_access_control:
                    risks.append(UpgradeSecurityRisk(
                        risk_type=UpgradeRisk.PUBLIC_UPGRADE_FUNCTION,
                        severity="critical",
                        description=f"第 {i} 行的升级函数缺少访问控制，任何人都可以升级合约",
                        location=f"Line {i}",
                        code_snippet=line.strip(),
                        recommendation="添加 onlyOwner 或其他访问控制修饰符"
                    ))
        
        # 检查初始化锁定
        if proxy_pattern != ProxyPattern.NO_PROXY:
            has_initializer = bool(re.search(r'modifier\s+initializer|_initialized', source_code))
            if not has_initializer:
                risks.append(UpgradeSecurityRisk(
                    risk_type=UpgradeRisk.NO_INITIALIZATION_LOCK,
                    severity="high",
                    description="未发现初始化锁定机制，可能导致初始化函数被多次调用",
                    recommendation="使用 OpenZeppelin 的 initializer 修饰符或自定义初始化锁定"
                ))
        
        # 检查存储冲突（简化检查）
        if proxy_pattern == ProxyPattern.UUPS:
            # UUPS 需要确保存储位置正确
            if '_implementation' in source_code and 'keccak256' not in source_code:
                risks.append(UpgradeSecurityRisk(
                    risk_type=UpgradeRisk.STORAGE_COLLISION,
                    severity="medium",
                    description="可能使用硬编码存储槽，存在存储冲突风险",
                    recommendation="使用 EIP-1967 标准存储槽或 keccak256 计算的唯一存储槽"
                ))
        
        return risks
    
    def _analyze_abi_for_upgrade(
        self,
        abi: List[Dict],
        proxy_pattern: ProxyPattern
    ) -> List[UpgradeSecurityRisk]:
        """分析 ABI 中的升级安全问题"""
        risks: List[UpgradeSecurityRisk] = []
        
        func_names = {item.get("name", "") for item in abi if item.get("type") == "function"}
        
        # 检查升级函数
        upgrade_funcs = {"upgradeTo", "upgradeToAndCall", "setImplementation", "upgrade"}
        found_upgrade_funcs = upgrade_funcs.intersection(func_names)
        
        if found_upgrade_funcs and proxy_pattern == ProxyPattern.NO_PROXY:
            risks.append(UpgradeSecurityRisk(
                risk_type=UpgradeRisk.CUSTOM_PROXY,
                severity="info",
                description="检测到升级函数但未识别标准代理模式",
                recommendation="确认代理模式实现是否正确"
            ))
        
        # 检查管理员函数
        admin_funcs = {"admin", "changeAdmin", "setAdmin"}
        if admin_funcs.intersection(func_names):
            # 有管理员函数，检查是否有时间锁
            timelock_funcs = {"timelock", "delay", "queue", "schedule"}
            if not timelock_funcs.intersection(func_names):
                risks.append(UpgradeSecurityRisk(
                    risk_type=UpgradeRisk.NO_UPGRADE_DELAY,
                    severity="medium",
                    description="有管理员升级功能但没有时间锁延迟",
                    recommendation="添加时间锁机制，给用户时间响应升级"
                ))
        
        return risks
    
    def _analyze_storage_layout(self, source_code: str) -> List[StorageSlot]:
        """分析存储布局"""
        storage_slots = []
        slot_counter = 0
        
        # 简化的存储变量提取
        var_pattern = r'(uint256|uint128|uint64|uint32|uint16|uint8|int256|int128|address|bool|bytes32|string|mapping)\s+(?:public\s+|private\s+|internal\s+)?(\w+)\s*[;=]'
        
        matches = re.findall(var_pattern, source_code)
        for var_type, var_name in matches:
            # 跳过局部变量和函数参数（简化处理）
            if var_name not in ['msg', 'block', 'tx', 'abi', 'this', 'super']:
                storage_slots.append(StorageSlot(
                    slot=slot_counter,
                    variable_name=var_name,
                    variable_type=var_type,
                    contract="Unknown"
                ))
                slot_counter += 1
        
        return storage_slots[:20]  # 限制返回数量
    
    def _check_timelock(self, source_code: str, abi: List[Dict]) -> bool:
        """检查是否有时间锁"""
        timelock_patterns = [
            "TimelockController", "timelock", "TimeLock",
            "execute(", "queueTransaction", "schedule(",
            "delay", "MINIMUM_DELAY", "timelockDelay"
        ]
        
        for pattern in timelock_patterns:
            if pattern.lower() in source_code.lower():
                return True
        
        # 检查 ABI
        func_names = {item.get("name", "").lower() for item in abi if item.get("type") == "function"}
        timelock_funcs = {"execute", "queue", "schedule", "timelock"}
        if timelock_funcs.intersection(func_names):
            return True
        
        return False
    
    def _check_governance(self, source_code: str, abi: List[Dict]) -> bool:
        """检查是否有治理合约"""
        governance_patterns = [
            "Governor", "Governance", "DAO", "governance",
            "propose(", "castVote(", "execute(",
            "GovernorAlpha", "GovernorBravo"
        ]
        
        for pattern in governance_patterns:
            if pattern.lower() in source_code.lower():
                return True
        
        # 检查 ABI
        func_names = {item.get("name", "").lower() for item in abi if item.get("type") == "function"}
        gov_funcs = {"propose", "castvote", "execute", "queue"}
        if gov_funcs.intersection(func_names):
            return True
        
        return False


def analyze_upgrade_security(
    contract_address: str,
    abi: Optional[List[Dict]] = None,
    source_code: Optional[str] = None,
    provider_url: Optional[str] = None
) -> UpgradeAnalysisResult:
    """
    分析合约的升级安全性
    
    Args:
        contract_address: 合约地址
        abi: 合约 ABI
        source_code: 源代码
        provider_url: Web3 提供者 URL
        
    Returns:
        升级分析结果
    """
    analyzer = UpgradeSecurityAnalyzer(provider_url)
    return analyzer.analyze_contract(contract_address, abi, source_code)


def check_implementation_address(
    proxy_address: str,
    provider_url: Optional[str] = None
) -> Optional[str]:
    """
    快速获取代理合约的实现地址
    
    Args:
        proxy_address: 代理合约地址
        provider_url: Web3 提供者 URL
        
    Returns:
        实现合约地址或 None
    """
    try:
        w3 = get_web3_provider(provider_url)
        addr = format_address(proxy_address)
        
        # EIP-1967 实现存储槽
        impl_slot = "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc"
        impl_data = w3.eth.get_storage_at(addr, impl_slot)
        
        if int(impl_data.hex(), 16) != 0:
            return format_address("0x" + impl_data.hex()[-40:])
        
        return None
    except Exception as e:
        logger.error(f"获取实现地址失败: {e}")
        return None