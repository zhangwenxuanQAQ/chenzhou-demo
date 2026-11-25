"""
EmbeddingModel - 向量化模型，OpenAI 兼容 embeddings.create
"""
from typing import Dict, Any, Generator, Union
from .base import BaseLLM


class EmbeddingModel(BaseLLM):
    """向量化模型，使用 OpenAI 兼容 embeddings.create"""

    def __init__(self, model_config: Dict[str, Any]):
        super().__init__(model_config)
        self.support_stream = False

    def generate(self, prompt: Union[str, list], **kwargs) -> Dict[str, Any]:
        """将文本（或字符串列表）转为向量"""
        try:
            payload = {
                'model': self.model_name,
                'input': prompt,
            }
            response = self._http_post(f'{self.endpoint}/embeddings', payload)
            if response.status_code != 200:
                return self._extract_error(response)
            data = response.json()
            items = data.get('data', [])
            if not items:
                return {'error': '响应中没有 data'}
            # 兼容 list 输入：返回数组；单条输入：返回首条
            results = [item.get('embedding') for item in items]
            if isinstance(prompt, str) and len(items) == 1:
                return {
                    'embedding': results[0],
                    'usage': data.get('usage', {}),
                }
            return {
                'embeddings': results,
                'usage': data.get('usage', {}),
            }
        except Exception as e:
            return {'error': str(e)}

    def stream_generate(self, prompt: Union[str, list], **kwargs) -> Generator[Dict[str, Any], None, None]:
        result = self.generate(prompt, **kwargs)
        if 'error' in result and 'embedding' not in result and 'embeddings' not in result:
            yield result
            return
        yield result
