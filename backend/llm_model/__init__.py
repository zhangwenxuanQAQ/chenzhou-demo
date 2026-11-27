"""
LLM 模型统一封装层：基于 OpenAI 兼容协议的客户端抽象。

提供:
- BaseLLM               抽象基类，统一接口语义
- TextModel             文本模型（chat.completions.create）
- VisionModel           视觉模型（chat.completions + image_url）
- EmbeddingModel        向量化模型（embeddings.create）
- RerankModel           重排序模型（/rerank）
- AudioModel            语音/音频模型（speech + 音频转文本）
- LLMFactory            工厂，按 model_type 创建对应客户端
- ModelTestUtils        各类型测试连接工具
- resource_utils        测试图片/音频资源路径辅助
"""
from .factory import LLMFactory
from .base import BaseLLM
from .text_model import TextModel
from .vision_model import VisionModel
from .embedding_model import EmbeddingModel
from .rerank_model import RerankModel
from .audio_model import AudioModel
from .utils import ModelTestUtils, get_test_image_path, get_test_audio_path

__all__ = [
    "LLMFactory",
    "BaseLLM",
    "TextModel",
    "VisionModel",
    "EmbeddingModel",
    "RerankModel",
    "AudioModel",
    "ModelTestUtils",
    "get_test_image_path",
    "get_test_audio_path",
]
