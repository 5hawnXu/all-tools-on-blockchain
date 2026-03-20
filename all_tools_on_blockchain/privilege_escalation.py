"""
权限提升检测模块
检测智能合约中的权限提升风险
"""
from typing import List, Dict, Optional, Set, Any
from dataclasses import dataclass
from enum import Enum
import logging
from .common import get_contract_abi, get_web3_provider
from .read import get_solidity_source

logger = logging.getLogger(__name__)


class RiskLevel(Enum):
    """风险等级"""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


@dataclass
class PrivilegeEscalationRisk:
    """权限提升风险检测结果"""
    risk_level: RiskLevel
    vulnerability_type: str
    description: str
    function_name: Optional[str] = None
    recommendation: str = ""
    code_snippet: Optional[str] = None


@dataclass
class PrivilegeAnalysisResult:
    """权限分析结果"""
    contract_address: str
    risks: List[PrivilegeEscalationRisk]
    owner_functions: List[str]
    admin_functions: List[str]
    has_access_control: bool
    has_timelock: bool
    has_multisig: bool
    critical_risk_count: int = 0
    high_risk_count: int = 0
    
    def get_summary(self) -> Dict[str, Any]:
        """获取分析摘要"""
        return {
            "contract_address": self.contract_address,
            "total_risks": len(self.risks),
            "critical_risks": self.critical_risk_count,
            "high_risks": self.high_risk_count,
            "has_access_control": self.has_access_control,
            "has_timelock": self.has_timelock,
            "has_multisig": self.has_multisig,
            "owner_functions_count": len(self.owner_functions),
            "admin_functions_count": len(self.admin_functions)
        }


class PrivilegeEscalationDetector:
    """权限提升检测器"""
    
    # 常见的危险函数签名
    DANGEROUS_FUNCTIONS = {
        "transferOwnership(address)": "所有权转移",
        "setOwner(address)": "设置所有者",
        "changeOwner(address)": "变更所有者",
        "renounceOwnership()": "放弃所有权",
        "upgradeTo(address)": "合约升级",
        "upgradeToAndCall(address,bytes)": "合约升级并调用",
        "setImplementation(address)": "设置实现合约",
        "initialize(address,address,uint256)": "初始化",
        "mint(address,uint256)": "铸造代币",
        "burn(address,uint256)": "销毁代币",
        "pause()": "暂停合约",
        "unpause()": "恢复合约",
        "setPause(bool)": "设置暂停状态",
        "setMinter(address,bool)": "设置铸造者",
        "addMinter(address)": "添加铸造者",
        "removeMinter(address)": "移除铸造者",
        "setAdmin(address,bool)": "设置管理员",
        "grantRole(bytes32,address)": "授予角色",
        "revokeRole(bytes32,address)": "撤销角色",
        "setGovernance(address)": "设置治理合约",
        "setTimelock(address)": "设置时间锁",
        "setFee(uint256)": "设置手续费",
        "setFeeRecipient(address)": "设置手续费接收者",
        "withdraw(address)": "提取资金",
        "emergencyWithdraw()": "紧急提取",
        "setOracle(address)": "设置预言机",
        "setRouter(address)": "设置路由器",
        "setBridge(address)": "设置跨链桥"
    }
    
    # 权限修饰符
    AUTH_MODIFIERS = {
        "onlyOwner", "onlyAdmin", "onlyGovernance", "onlyMinter",
        "onlyRole", "onlyAuthorized", "requiresAuth", "restricted"
    }
    
    # 访问控制模式
    ACCESS_CONTROL_PATTERNS = [
        "AccessControl", "Ownable", "Pausable",
        "require(msg.sender == owner", "require(msg.sender == admin",
        "require(hasRole(", "require(roles["
    ]
    
    # 时间锁相关
    TIMELOCK_PATTERNS = [
        "TimelockController", "timelock", "delay", "execute(",
        "queueTransaction", "cancelTransaction"
    ]
    
    # 多签相关
    MULTISIG_PATTERNS = [
        "MultiSig", "multisig", "threshold", "required",
        "confirmTransaction", "revokeConfirmation"
    ]
    
    def __init__(self, provider_url: Optional[str] = None):
        """
        初始化检测器
        
        Args:
            provider_url: Web3 提供者 URL
        """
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
    ) -> PrivilegeAnalysisResult:
        """
        分析合约的权限提升风险
        
        Args:
            contract_address: 合约地址
            abi: 合约 ABI
            source_code: 源代码（可选）
            
        Returns:
            权限分析结果
        """
        risks: List[PrivilegeEscalationRisk] = []
        owner_functions: List[str] = []
        admin_functions: List[str] = []
        
        # 获取 ABI
        if abi is None:
            abi = get_contract_abi(contract_address, self.provider_url)
        
        # 如果没有提供源代码，尝试获取
        if source_code is None:
            source_code = get_solidity_source(contract_address, self.provider_url)
        
        # 分析 ABI 中的函数
        abi_risks, owners, admins = self._analyze_abi(abi or [])
        risks.extend(abi_risks)
        owner_functions.extend(owners)
        admin_functions.extend(admins)
        
        # 如果有源代码，进行更深入的分析
        if source_code:
            source_risks = self._analyze_source_code(source_code)
            risks.extend(source_risks)
        
        # 检查访问控制
        has_access_control = self._check_access_control(abi or [], source_code or "")
        has_timelock = self._check_timelock(abi or [], source_code or "")
        has_multisig = self._check_multisig(abi or [], source_code or "")
        
        # 统计风险数量
        critical_count = sum(1 for r in risks if r.risk_level == RiskLevel.CRITICAL)
        high_count = sum(1 for r in risks if r.risk_level == RiskLevel.HIGH)
        
        return PrivilegeAnalysisResult(
            contract_address=contract_address,
            risks=risks,
            owner_functions=list(set(owner_functions)),
            admin_functions=list(set(admin_functions)),
            has_access_control=has_access_control,
            has_timelock=has_timelock,
            has_multisig=has_multisig,
            critical_risk_count=critical_count,
            high_risk_count=high_count
        )
    
    def _analyze_abi(
        self,
        abi: List[Dict]
    ) -> tuple:
        """分析 ABI 中的权限风险"""
        risks: List[PrivilegeEscalationRisk] = []
        owner_functions: List[str] = []
        admin_functions: List[str] = []
        
        for item in abi:
            if item.get("type") != "function":
                continue
            
            func_name = item.get("name", "")
            inputs = item.get("inputs", [])
            state_mutability = item.get("stateMutability", "nonpayable")
            
            # 构建函数签名
            input_types = [inp.get("type", "") for inp in inputs]
            signature = f"{func_name}({','.join(input_types)})"
            
            # 检查是否是危险函数
            if signature in self.DANGEROUS_FUNCTIONS:
                description = self.DANGEROUS_FUNCTIONS[signature]
                
                # 评估风险等级
                risk_level = self._evaluate_risk_level(func_name, state_mutability)
                
                # 添加建议
                recommendation = self._get_recommendation(func_name, state_mutability)
                
                risks.append(PrivilegeEscalationRisk(
                    risk_level=risk_level,
                    vulnerability_type="权限函数",
                    description=f"发现危险权限函数: {description} ({signature})",
                    function_name=func_name,
                    recommendation=recommendation
                ))
                
                # 分类函数
                if "owner" in func_name.lower() or "transfer" in func_name.lower():
                    owner_functions.append(func_name)
                else:
                    admin_functions.append(func_name)
            
            # 检查是否有状态变更但缺少访问控制
            elif state_mutability not in ["view", "pure"] and inputs:
                # 检查是否有地址参数（可能是特权操作）
                has_address_input = any(
                    inp.get("type") == "address" for inp in inputs
                )
                
                if has_address_input and self._is_sensitive_function(func_name):
                    risks.append(PrivilegeEscalationRisk(
                        risk_level=RiskLevel.MEDIUM,
                        vulnerability_type="潜在权限函数",
                        description=f"函数 {func_name} 可能涉及权限操作，需要检查访问控制",
                        function_name=func_name,
                        recommendation="确保该函数有适当的访问控制修饰符"
                    ))
                    admin_functions.append(func_name)
        
        return risks, owner_functions, admin_functions
    
    def _analyze_source_code(self, source_code: str) -> List[PrivilegeEscalationRisk]:
        """分析源代码中的权限风险"""
        risks: List[PrivilegeEscalationRisk] = []
        
        lines = source_code.split('\n')
        
        for i, line in enumerate(lines, 1):
            # 检查 selfdestruct
            if "selfdestruct" in line and ("msg.sender" in line or "owner" in line):
                risks.append(PrivilegeEscalationRisk(
                    risk_level=RiskLevel.CRITICAL,
                    vulnerability_type="自毁风险",
                    description=f"第 {i} 行发现 selfdestruct 调用，可能导致合约被销毁",
                    code_snippet=line.strip(),
                    recommendation="移除 selfdestruct 或添加严格的时间锁和多签控制"
                ))
            
            # 检查 delegatecall
            if "delegatecall" in line.lower():
                risks.append(PrivilegeEscalationRisk(
                    risk_level=RiskLevel.HIGH,
                    vulnerability_type="Delegatecall 风险",
                    description=f"第 {i} 行使用 delegatecall，可能导致存储冲突",
                    code_snippet=line.strip(),
                    recommendation="确保 delegatecall 的目标合约是可信的，且存储布局兼容"
                ))
            
            # 检查硬编码地址
            if "0x" in line and len(line) > 10:
                # 简单检查硬编码地址
                import re
                addresses = re.findall(r'0x[a-fA-F0-9]{40}', line)
                for addr in addresses:
                    if addr.lower() != "0x0000000000000000000000000000000000000000":
                        risks.append(PrivilegeEscalationRisk(
                            risk_level=RiskLevel.INFO,
                            vulnerability_type="硬编码地址",
                            description=f"第 {i} 行发现硬编码地址: {addr}",
                            code_snippet=line.strip(),
                            recommendation="考虑使用可配置的地址参数"
                        ))
        
        return risks
    
    def _evaluate_risk_level(
        self,
        func_name: str,
        state_mutability: str
    ) -> RiskLevel:
        """评估风险等级"""
        critical_funcs = {
            "selfdestruct", "suicide", "emergencyWithdraw",
            "initialize", "upgradeTo", "setImplementation"
        }
        
        high_funcs = {
            "transferOwnership", "setOwner", "changeOwner",
            "mint", "burn", "pause", "unpause",
            "grantRole", "revokeRole", "setAdmin"
        }
        
        if func_name in critical_funcs:
            return RiskLevel.CRITICAL
        elif func_name in high_funcs:
            return RiskLevel.HIGH
        elif state_mutability == "nonpayable":
            return RiskLevel.MEDIUM
        else:
            return RiskLevel.LOW
    
    def _get_recommendation(
        self,
        func_name: str,
        state_mutability: str
    ) -> str:
        """获取安全建议"""
        recommendations = {
            "transferOwnership": "添加 onlyOwner 修饰符，考虑使用双步所有权转移",
            "upgradeTo": "添加时间锁机制，使用多签钱包控制",
            "initialize": "确保只能调用一次，添加初始化检查",
            "mint": "限制铸造权限，考虑总量上限",
            "burn": "确保只能销毁自己的代币",
            "pause": "添加恢复机制，设置暂停时间限制",
            "emergencyWithdraw": "添加多签控制，设置提取限额"
        }
        
        return recommendations.get(
            func_name,
            "确保该函数有适当的访问控制"
        )
    
    def _is_sensitive_function(self, func_name: str) -> bool:
        """判断是否是敏感函数"""
        sensitive_keywords = [
            "set", "add", "remove", "update", "change",
            "grant", "revoke", "admin", "governance",
            "config", "initialize", "setup"
        ]
        
        func_lower = func_name.lower()
        return any(keyword in func_lower for keyword in sensitive_keywords)
    
    def _check_access_control(
        self,
        abi: List[Dict],
        source_code: str
    ) -> bool:
        """检查是否有访问控制"""
        # 检查 ABI 中的修饰符（如果有的话）
        for item in abi:
            if item.get("type") == "function":
                # 某些 ABI 可能包含 modifiers 信息
                if "modifiers" in item:
                    for modifier in item["modifiers"]:
                        if modifier in self.AUTH_MODIFIERS:
                            return True
        
        # 检查源代码
        if source_code:
            for pattern in self.ACCESS_CONTROL_PATTERNS:
                if pattern in source_code:
                    return True
        
        return False
    
    def _check_timelock(
        self,
        abi: List[Dict],
        source_code: str
    ) -> bool:
        """检查是否有时间锁"""
        if source_code:
            for pattern in self.TIMELOCK_PATTERNS:
                if pattern in source_code:
                    return True
        
        # 检查 ABI 中的函数
        for item in abi:
            if item.get("type") == "function":
                func_name = item.get("name", "")
                if any(pattern.lower() in func_name.lower() 
                       for pattern in ["timelock", "delay", "queue"]):
                    return True
        
        return False
    
    def _check_multisig(
        self,
        abi: List[Dict],
        source_code: str
    ) -> bool:
        """检查是否有多签"""
        if source_code:
            for pattern in self.MULTISIG_PATTERNS:
                if pattern in source_code:
                    return True
        
        # 检查 ABI 中的函数
        for item in abi:
            if item.get("type") == "function":
                func_name = item.get("name", "")
                if any(pattern.lower() in func_name.lower()
                       for pattern in ["multisig", "confirm", "revoke"]):
                    return True
        
        return False


def analyze_privilege_escalation(
    contract_address: str,
    abi: Optional[List[Dict]] = None,
    source_code: Optional[str] = None,
    provider_url: Optional[str] = None
) -> PrivilegeAnalysisResult:
    """
    分析合约的权限提升风险
    
    Args:
        contract_address: 合约地址
        abi: 合约 ABI
        source_code: 源代码
        provider_url: Web3 提供者 URL
        
    Returns:
        权限分析结果
    """
    detector = PrivilegeEscalationDetector(provider_url)
    return detector.analyze_contract(contract_address, abi, source_code)