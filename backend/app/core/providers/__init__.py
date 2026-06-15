"""Video understanding providers — v0.4.0.

MiMo = visual facts extraction (compact JSON)
DeepSeek = text report generation (Markdown)
Doubao = deprecated, kept for rollback
"""

from app.core.providers.base import ProviderResult, VisionUnderstandingProvider
from app.core.providers.xiaomi_mimo_provider import XiaomiMiMoUnderstandingProvider
from app.core.providers.deepseek_report_provider import DeepSeekReportComposer

__all__ = [
    "ProviderResult",
    "VisionUnderstandingProvider",
    "XiaomiMiMoUnderstandingProvider",
    "DeepSeekReportComposer",
]
