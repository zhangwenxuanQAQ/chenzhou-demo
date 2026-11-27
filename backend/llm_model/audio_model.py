"""
AudioModel - 语音模型（音频/语音转文本，使用 OpenAI 兼容 audio.transcriptions）
"""
from typing import Dict, Any, Generator, Optional
import requests
from .base import BaseLLM


class AudioModel(BaseLLM):
    """语音模型，使用 OpenAI 兼容 audio.transcriptions 做音频转文本"""

    def __init__(self, model_config: Dict[str, Any]):
        super().__init__(model_config)
        self.support_stream = False

    def generate(self, prompt: str, **kwargs) -> Dict[str, Any]:
        """音频转文本（语音识别）
        kwargs:
            audio        (str)  音频文件路径 / base64 / URL
            audio_base64 (str)  音频 base64 字符串
            audio_url    (str)  音频 URL
        """
        audio_url = self._resolve_audio(kwargs)
        if not audio_url:
            return {'error': '未提供音频（audio/audio_base64/audio_url 之一）'}
        try:
            url = f'{self.endpoint.rstrip("/")}/audio/transcriptions'
            # 这里直读文件，故 header 单独构造
            headers = {'Authorization': f'Bearer {self.api_key}'}
            if audio_url.startswith('data:'):
                import base64
                b64 = audio_url.split(',', 1)[1]
                audio_bytes = base64.b64decode(b64)
                filename = kwargs.get('filename') or 'audio.mp3'
            elif audio_url.startswith('http'):
                resp = requests.get(audio_url, timeout=self.timeout)
                if resp.status_code != 200:
                    return {'error': f'音频下载失败: HTTP {resp.status_code}'}
                audio_bytes = resp.content
                filename = kwargs.get('filename') or 'audio.mp3'
            else:
                with open(audio_url, 'rb') as f:
                    audio_bytes = f.read()
                filename = kwargs.get('filename') or audio_url.split('/')[-1] or 'audio.mp3'

            files = {'file': (filename, audio_bytes)}
            data = {'model': self.model_name}
            if prompt:
                data['prompt'] = prompt
            response = requests.post(url, headers=headers, files=files, data=data, timeout=self.timeout)
            if response.status_code != 200:
                return self._extract_error(response)
            data = response.json()
            return {
                'text': data.get('text', ''),
                'language': data.get('language', ''),
            }
        except Exception as e:
            return {'error': str(e)}

    def stream_generate(self, prompt: str, **kwargs) -> Generator[Dict[str, Any], None, None]:
        result = self.generate(prompt, **kwargs)
        if 'error' in result and 'text' not in result:
            yield result
            return
        yield result

    @staticmethod
    def _resolve_audio(kwargs: Dict[str, Any]) -> Optional[str]:
        if kwargs.get('audio'):
            return kwargs['audio']
        b64 = kwargs.get('audio_base64')
        if b64:
            if b64.startswith('data:'):
                return b64
            return f'data:audio/mpeg;base64,{b64}'
        if kwargs.get('audio_url'):
            return kwargs['audio_url']
        return None
