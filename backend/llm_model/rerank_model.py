"""
RerankModel - 重排序模型，Cohere/DashScope/Zhipu 兼容 /rerank 接口
"""
from typing import Dict, Any, Generator, List
from .base import BaseLLM


class RerankModel(BaseLLM):
    """重排序模型，使用通用 rerank 接口"""

    def __init__(self, model_config: Dict[str, Any]):
        super().__init__(model_config)
        self.support_stream = False

    def generate(self, prompt: str, documents: List[str], **kwargs) -> Dict[str, Any]:
        """重排序
        Args:
            prompt:      查询
            documents:   候选文档列表
            top_n:       返回 top_n
        """
        if not documents:
            return {'error': 'documents 不能为空'}
        top_n = int(kwargs.get('top_n', min(5, len(documents))))
        try:
            payload = {
                'model': self.model_name,
                'query': prompt,
                'documents': documents,
                'top_n': top_n,
            }
            url = f'{self.endpoint.rstrip("/")}/rerank'
            response = self._http_post(url, payload)
            if response.status_code in (404, 405):
                # 部分服务商将 rerank 放在 /v1/rerank 或 /api/v1/rerank，做 fallback
                url = f'{self.endpoint.rstrip("/")}/v1/rerank'
                response = self._http_post(url, payload)
            if response.status_code != 200:
                return self._extract_error(response)
            data = response.json()
            results = data.get('results') or data.get('data', [])
            if not results:
                return {'error': '响应中没有 results'}
            ranked_documents = []
            for r in results[:top_n]:
                idx = r.get('index', 0)
                score = r.get('relevance_score', 0)
                ranked_documents.append({'index': idx, 'text': documents[idx], 'score': score})
            return {
                'ranked_documents': ranked_documents,
                'usage': data.get('usage', {}),
            }
        except Exception as e:
            return {'error': str(e)}

    def stream_generate(self, prompt: str, **kwargs) -> Generator[Dict[str, Any], None, None]:
        documents = kwargs.pop('documents', [])
        result = self.generate(prompt, documents=documents, **kwargs)
        if 'error' in result and 'ranked_documents' not in result:
            yield result
            return
        yield result
