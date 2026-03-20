"""
代币授权分析模块
分析智能合约中的代币授权安全问题
"""
from typing import List, Dict, Optional, Any, Tuple
from dataclasses import dataclass
from enum import Enum
import logging
from .common import get_contract_abi, get_web3_provider, format_address

logger = logging.getLogger(__name__)


class ApprovalRisk(Enum):
    """授权风险类型"""
    UNLIMITED_APPROVAL = "unlimited_approval"
    NO_REVOKE = "no_revoke"
    BATCH_APPROVAL = "batch_approval"
    CROSS_CONTRACT = "cross_contract"
    SPENDER_WHITELIST = "spender_whitelist"
    APPROVAL_FRONT_RUNNING = "approval_front_running"


@dataclass
class TokenApprovalRisk:
    """代币授权风险检测结果"""
    risk_type: ApprovalRisk
    severity: str  # critical, high, medium, low
    description: str
    function_name: Optional[str] = None
    recommendation: str = ""
    code_snippet: Optional[str] = None


@dataclass
class ApprovalAnalysisResult:
    """授权分析结果"""
    contract_address: str
    risks: List[TokenApprovalRisk]
    approval_functions: List[str]
    revoke_functions: List[str]
    has_unlimited_approval: bool
    has_approval_limit: bool
    token_standards: List[str]
    
    def get_summary(self) -> Dict[str, Any]:
        """获取分析摘要"""
        critical_count = sum(1 for r in self.risks if r.severity == "critical")
        high_count = sum(1 for r in self.risks if r.severity == "high")
        
        return {
            "contract_address": self.contract_address,
            "total_risks": len(self.risks),
            "critical_risks": critical_count,
            "high_risks": high_count,
            "has_unlimited_approval": self.has_unlimited_approval,
            "has_approval_limit": self.has_approval_limit,
            "approval_functions_count": len(self.approval_functions),
            "revoke_functions_count": len(self.revoke_functions),
            "token_standards": self.token_standards
        }


class TokenApprovalAnalyzer:
    """代币授权分析器"""
    
    # ERC20 授权相关函数
    ERC20_APPROVAL_FUNCTIONS = {
        "approve(address,uint256)": "授权",
        "increaseAllowance(address,uint256)": "增加授权额度",
        "decreaseAllowance(address,uint256)": "减少授权额度",
        "transferFrom(address,address,uint256)": "代转账"
    }
    
    # ERC721 授权相关函数
    ERC721_APPROVAL_FUNCTIONS = {
        "approve(address,uint256)": "NFT单个授权",
        "setApprovalForAll(address,bool)": "NFT全部授权",
        "getApproved(uint256)": "获取授权地址",
        "isApprovedForAll(address,address)": "检查全部授权"
    }
    
    # ERC1155 授权相关函数
    ERC1155_APPROVAL_FUNCTIONS = {
        "setApprovalForAll(address,bool)": "全部授权",
        "isApprovedForAll(address,address)": "检查授权"
    }
    
    # 批量授权函数
    BATCH_APPROVAL_PATTERNS = [
        "batchApprove", "multiApprove", "approveMultiple",
        "batch_setApprovalForAll"
    ]
    
    # 授权撤销相关
    REVOKE_PATTERNS = [
        "revoke", "revokeApproval", "revokeAllowance",
        "cancelApproval", "removeApproval"
    ]
    
    # 无限授权值 (2^256 - 1)
    MAX_UINT256 = "115792089237316195423570985008687907853269984665640564039457584007913129639935"
    
    # 危险的授权值
    DANGEROUS_VALUES = [
        MAX_UINT256,
        "0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff",
        "2**256 - 1"
    ]
    
    def __init__(self, provider_url: Optional[str] = None):
        """
        初始化分析器
        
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
    ) -> ApprovalAnalysisResult:
        """
        分析合约的代币授权安全性
        
        Args:
            contract_address: 合约地址
            abi: 合约 ABI
            source_code: 源代码（可选）
            
        Returns:
            授权分析结果
        """
        risks: List[TokenApprovalRisk] = []
        approval_functions: List[str] = []
        revoke_functions: List[str] = []
        
        # 获取 ABI
        if abi is None:
            abi = get_contract_abi(contract_address, self.provider_url)
        
        abi = abi or []
        
        # 检测代币标准
        token_standards = self._detect_token_standards(abi, source_code or "")
        
        # 分析 ABI
        abi_risks, approvals, revokes = self._analyze_abi(abi, token_standards)
        risks.extend(abi_risks)
        approval_functions.extend(approvals)
        revoke_functions.extend(revokes)
        
        # 分析源代码
        if source_code:
            source_risks = self._analyze_source_code(source_code)
            risks.extend(source_risks)
        
        # 检查是否有无限授权
        has_unlimited = self._check_unlimited_approval(source_code or "")
        has_limit = self._check_approval_limit(source_code or "")
        
        return ApprovalAnalysisResult(
            contract_address=contract_address,
            risks=risks,
            approval_functions=list(set(approval_functions)),
            revoke_functions=list(set(revoke_functions)),
            has_unlimited_approval=has_unlimited,
            has_approval_limit=has_limit,
            token_standards=token_standards
        )
    
    def _detect_token_standards(
        self,
        abi: List[Dict],
        source_code: str
    ) -> List[str]:
        """检测支持的代币标准"""
        standards = []
        
        # 检查 ABI 中的函数
        func_signatures = set()
        for item in abi:
            if item.get("type") == "function":
                name = item.get("name", "")
                inputs = item.get("inputs", [])
                input_types = ",".join(inp.get("type", "") for inp in inputs)
                func_signatures.add(f"{name}({input_types})")
        
        # 检查 ERC20 特征函数
        erc20_required = {"totalSupply()", "balanceOf(address)", "transfer(address,uint256)", 
                         "transferFrom(address,address,uint256)", "approve(address,uint256)"}
        if erc20_required.issubset(func_signatures):
            standards.append("ERC20")
        
        # 检查 ERC721 特征函数
        erc721_required = {"balanceOf(address)", "ownerOf(uint256)", "safeTransferFrom(address,address,uint256)"}
        if erc721_required.issubset(func_signatures):
            standards.append("ERC721")
        
        # 检查 ERC1155 特征函数
        erc1155_required = {"balanceOf(address,uint256)", "safeTransferFrom(address,address,uint256,uint256,bytes)"}
        if erc1155_required.issubset(func_signatures):
            standards.append("ERC1155")
        
        # 从源代码检测
        if source_code:
            if "ERC20" in source_code or "IERC20" in source_code:
                if "ERC20" not in standards:
                    standards.append("ERC20")
            if "ERC721" in source_code or "IERC721" in source_code:
                if "ERC721" not in standards:
                    standards.append("ERC721")
            if "ERC1155" in source_code or "IERC1155" in source_code:
                if "ERC1155" not in standards:
                    standards.append("ERC1155")
        
        return standards if standards else ["Unknown"]
    
    def _analyze_abi(
        self,
        abi: List[Dict],
        token_standards: List[str]
    ) -> Tuple[List[TokenApprovalRisk], List[str], List[str]]:
        """分析 ABI 中的授权问题"""
        risks: List[TokenApprovalRisk] = []
        approval_functions: List[str] = []
        revoke_functions: List[str] = []
        
        for item in abi:
            if item.get("type") != "function":
                continue
            
            func_name = item.get("name", "")
            inputs = item.get("inputs", [])
            input_types = ",".join(inp.get("type", "") for inp in inputs)
            signature = f"{func_name}({input_types})"
            
            # 检查授权函数
            if signature in self.ERC20_APPROVAL_FUNCTIONS or \
               signature in self.ERC721_APPROVAL_FUNCTIONS or \
               signature in self.ERC1155_APPROVAL_FUNCTIONS:
                
                approval_functions.append(func_name)
                
                # 检查是否是 setApprovalForAll
                if "setApprovalForAll" in func_name:
                    risks.append(TokenApprovalRisk(
                        risk_type=ApprovalRisk.UNLIMITED_APPROVAL,
                        severity="high",
                        description=f"函数 {signature} 可能导致无限授权，授权接收方可以操作所有代币/NFT",
                        function_name=func_name,
                        recommendation="添加授权额度限制，或提供单独的撤销函数"
                    ))
            
            # 检查批量授权
            if any(pattern.lower() in func_name.lower() 
                   for pattern in self.BATCH_APPROVAL_PATTERNS):
                approval_functions.append(func_name)
                risks.append(TokenApprovalRisk(
                    risk_type=ApprovalRisk.BATCH_APPROVAL,
                    severity="medium",
                    description=f"发现批量授权函数: {func_name}",
                    function_name=func_name,
                    recommendation="确保批量操作有适当的访问控制和事件日志"
                ))
            
            # 检查撤销函数
            if any(pattern.lower() in func_name.lower() 
                   for pattern in self.REVOKE_PATTERNS):
                revoke_functions.append(func_name)
        
        # 检查是否有撤销函数
        if approval_functions and not revoke_functions:
            risks.append(TokenApprovalRisk(
                risk_type=ApprovalRisk.NO_REVOKE,
                severity="medium",
                description="合约包含授权函数但没有授权撤销函数",
                recommendation="添加 revokeApproval 或类似函数以允许用户撤销授权"
            ))
        
        return risks, approval_functions, revoke_functions
    
    def _analyze_source_code(self, source_code: str) -> List[TokenApprovalRisk]:
        """分析源代码中的授权问题"""
        risks: List[TokenApprovalRisk] = []
        lines = source_code.split('\n')
        
        for i, line in enumerate(lines, 1):
            # 检查无限授权值
            for dangerous_value in self.DANGEROUS_VALUES:
                if dangerous_value in line:
                    risks.append(TokenApprovalRisk(
                        risk_type=ApprovalRisk.UNLIMITED_APPROVAL,
                        severity="critical",
                        description=f"第 {i} 行使用了无限授权值 (uint256.max)",
                        code_snippet=line.strip(),
                        recommendation="使用有限的授权额度，或在使用后立即将授权重置为0"
                    ))
                    break
            
            # 检查 approve 调用
            if ".approve(" in line and ("type(uint256).max" in line or "2**256" in line):
                risks.append(TokenApprovalRisk(
                    risk_type=ApprovalRisk.UNLIMITED_APPROVAL,
                    severity="critical",
                    description=f"第 {i} 行使用 approve 进行无限授权",
                    code_snippet=line.strip(),
                    recommendation="考虑使用 increaseAllowance/decreaseAllowance 或设置具体授权额度"
                ))
            
            # 检查前端运行风险
            if "approve" in line.lower() and ("permit" not in line.lower()):
                if "allowance" in source_code[max(0, source_code.find(line) - 200):source_code.find(line)]:
                    risks.append(TokenApprovalRisk(
                        risk_type=ApprovalRisk.APPROVAL_FRONT_RUNNING,
                        severity="medium",
                        description=f"可能存在授权前端运行风险，考虑使用 permit (EIP-2612)",
                        recommendation="使用 ERC20Permit 进行 gasless 授权，或先将授权设为0再设置新值"
                    ))
        
        return risks
    
    def _check_unlimited_approval(self, source_code: str) -> bool:
        """检查是否使用无限授权"""
        patterns = [
            "type(uint256).max",
            "2**256 - 1",
            "MAX_UINT256",
            "0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff"
        ]
        return any(pattern in source_code for pattern in patterns)
    
    def _check_approval_limit(self, source_code: str) -> bool:
        """检查是否有授权限制"""
        patterns = [
            "maxApproval",
            "approvalLimit",
            "MAX_APPROVAL",
            "require(allowance",
            "require(amount <="
        ]
        return any(pattern in source_code for pattern in patterns)


def analyze_token_approval(
    contract_address: str,
    abi: Optional[List[Dict]] = None,
    source_code: Optional[str] = None,
    provider_url: Optional[str] = None
) -> ApprovalAnalysisResult:
    """
    分析合约的代币授权安全性
    
    Args:
        contract_address: 合约地址
        abi: 合约 ABI
        source_code: 源代码
        provider_url: Web3 提供者 URL
        
    Returns:
        授权分析结果
    """
    analyzer = TokenApprovalAnalyzer(provider_url)
    return analyzer.analyze_contract(contract_address, abi, source_code)


def check_wallet_approvals(
    wallet_address: str,
    token_address: str,
    spender_address: str,
    provider_url: Optional[str] = None
) -> Dict[str, Any]:
    """
    检查钱包的代币授权情况
    
    Args:
        wallet_address: 钱包地址
        token_address: 代币合约地址
        spender_address: 被授权地址
        provider_url: Web3 提供者 URL
        
    Returns:
        授权信息
    """
    w3 = get_web3_provider(provider_url)
    
    # ERC20 allowance 函数签名
    allowance_sig = "0xdd62ed3e"
    
    # 编码参数
    wallet_padded = format_address(wallet_address).lower().replace('0x', '').zfill(64)
    spender_padded = format_address(spender_address).lower().replace('0x', '').zfill(64)
    call_data = allowance_sig + wallet_padded + spender_padded
    
    try:
        result = w3.eth.call({
            'to': format_address(token_address),
            'data': call_data
        })
        
        allowance = int(result.hex(), 16)
        
        return {
            "wallet_address": wallet_address,
            "token_address": token_address,
            "spender_address": spender_address,
            "allowance": str(allowance),
            "is_unlimited": allowance >= int(2**255),  # 检查是否接近无限
            "allowance_eth": w3.from_wei(allowance, 'ether') if allowance > 0 else 0
        }
    except Exception as e:
        logger.error(f"检查授权失败: {e}")
        return {
            "wallet_address": wallet_address,
            "token_address": token_address,
            "spender_address": spender_address,
            "error": str(e)
        }