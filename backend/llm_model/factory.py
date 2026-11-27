"""
LLMFactory - 工厂：按 model_type 创建对应模型客户端
支持的 model_type:
    text, chat    -> TextModel
    vision        -> VisionModel
    multimodal    -> VisionModel（fallback）
    embedding     -> EmbeddingModel
    rerank        -> RerankModel
    voice, audio, asr -> AudioModel
"""
from typing import Dict, Any
from .base import BaseLLM
from .text_model import TextModel
from .vision_model import VisionModel
from .embedding_model import EmbeddingModel
from .rerank_model import RerankModel
from .audio_model import AudioModel


class LLMFactory:
    """LLM客户端工厂类 - 根据模型类型创建对应的客户端实例"""

    @staticmethod
    def create_model(model_type: str, model_config: Dict[str, Any]) -> BaseLLM:
        if model_type in ('text', 'chat'):
            return TextModel(model_config)
        elif model_type == 'embedding' or 'embed' in model_type:
            return EmbeddingModel(model_config)
        elif model_type == 'rerank':
            return RerankModel(model_config)
        elif model_type == 'vision' or model_type == 'multimodal':
            return VisionModel(model_config)
        elif model_type in ('voice', 'audio', 'asr'):
            return AudioModel(model_config)
        else:
            # 兜底：未知类型按文本处理，由上层 service 校验
            return TextModel(model_config)

    @staticmethod
    def support_model_types() -> list:
        return ['text', 'chat', 'vision', 'multimodal', 'embedding', 'rerank', 'voice', 'audio', 'asr']
