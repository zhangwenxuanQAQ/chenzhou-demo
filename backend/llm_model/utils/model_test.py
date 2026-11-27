"""
ModelTestUtils - 各模型类型的"测试连接"实现
统一方法:
    ModelTestUtils.test_model(model_type: str, model_config: dict) -> dict
返回:
    {
        'success': bool,
        'message': str,
        'support_image': bool (可选, 仅 text / vision),
        'result': dict (可选),
    }
"""
import base64
from typing import Dict, Any
from ..factory import LLMFactory
from .resource_utils import get_test_image_path


class ModelTestUtils:
    """模型测试工具类 - 提供每种模型类型的连接测试"""

    # ────────────────────────────────────────────────
    # 入口
    # ────────────────────────────────────────────────
    @staticmethod
    def test_model(model_type: str, model_config: Dict[str, Any]) -> Dict[str, Any]:
        test_functions = {
            'text':       ModelTestUtils.test_text_model,
            'chat':       ModelTestUtils.test_text_model,
            'vision':     ModelTestUtils.test_vision_model,
            'multimodal': ModelTestUtils.test_vision_model,
            'audio':      ModelTestUtils.test_audio_model,
            'voice':      ModelTestUtils.test_audio_model,
            'asr':        ModelTestUtils.test_audio_model,
            'embedding':  ModelTestUtils.test_embedding_model,
            'rerank':     ModelTestUtils.test_rerank_model,
        }
        if model_type in test_functions:
            try:
                return test_functions[model_type](model_config)
            except FileNotFoundError as e:
                return {'success': False, 'message': f"测试资源缺失: {e}", 'support_image': False}
            except Exception as e:
                return {'success': False, 'message': f'测试异常: {e}', 'support_image': False}
        return {
            'success': False,
            'message': f'不支持的模型类型: {model_type}',
            'support_image': False,
        }

    # ────────────────────────────────────────────────
    # 文本模型
    # ────────────────────────────────────────────────
    @staticmethod
    def test_text_model(model_config: Dict[str, Any]) -> Dict[str, Any]:
        model = LLMFactory.create_model('text', model_config)
        response = model.generate('请简要介绍一下你自己', max_tokens=10, deep_thinking=False)
        if 'error' in response:
            return {
                'success': False,
                'message': f'测试失败: {response["error"]}',
                'support_image': False,
            }

        # 可选：用很小的样例图片探测是否支持多模态
        support_image = False
        try:
            image_path = get_test_image_path('support_image_test.jpg')
            with open(image_path, 'rb') as f:
                image_base64 = base64.b64encode(f.read()).decode('utf-8')
            image_response = model.generate(
                '请描述这张图片的内容',
                image=image_base64,
                max_tokens=10,
                deep_thinking=False,
            )
            if 'text' in image_response and image_response.get('text', '').strip():
                support_image = True
        except FileNotFoundError:
            # 没有样例图片不阻断测试
            pass
        except Exception:
            # 图片请求出错时不阻断主测试
            support_image = False

        return {
            'success': True,
            'message': '测试成功！模型连接正常，模型具有生成文本的能力。',
            'support_image': support_image,
        }

    # ────────────────────────────────────────────────
    # 视觉模型
    # ────────────────────────────────────────────────
    @staticmethod
    def test_vision_model(model_config: Dict[str, Any]) -> Dict[str, Any]:
        image_path = get_test_image_path('vision_test.jpg')
        with open(image_path, 'rb') as f:
            image_base64 = base64.b64encode(f.read()).decode('utf-8')
        image_url = f'data:image/jpeg;base64,{image_base64}'

        model = LLMFactory.create_model('vision', model_config)
        response = model.generate(
            '请描述这张图片的内容',
            image_url=image_url,
            max_tokens=100,
            deep_thinking=False,
        )
        if 'error' in response:
            return {
                'success': False,
                'message': f'测试失败: {response["error"]}',
                'support_image': True,
            }
        return {
            'success': True,
            'message': '测试成功！模型连接正常，模型具有图片描述的能力。',
            'support_image': True,
            'result': response.get('text', ''),
        }

    # ────────────────────────────────────────────────
    # 音频模型
    # ────────────────────────────────────────────────
    @staticmethod
    def test_audio_model(model_config: Dict[str, Any]) -> Dict[str, Any]:
        audio_path = get_test_audio_path('audio_test.mp3')
        model = LLMFactory.create_model('audio', model_config)
        response = model.generate(
            '请转录音频内容',
            audio=str(audio_path),
        )
        if 'error' in response:
            return {
                'success': False,
                'message': f'测试失败: {response["error"]}',
                'support_image': False,
            }
        return {
            'success': True,
            'message': f'测试成功！模型连接正常，模型具有音频理解的能力，转录结果: {response.get("text", "")[:80]}',
            'support_image': False,
        }

    # ────────────────────────────────────────────────
    # Embedding 模型
    # ────────────────────────────────────────────────
    @staticmethod
    def test_embedding_model(model_config: Dict[str, Any]) -> Dict[str, Any]:
        model = LLMFactory.create_model('embedding', model_config)
        response = model.generate('这是一段测试文本，用于测试Embedding模型的向量化功能')
        if 'error' in response or response.get('embedding') in (None, []):
            return {
                'success': False,
                'message': f'测试失败: {response.get("error") or "未返回向量"}',
                'support_image': False,
            }
        return {
            'success': True,
            'message': '测试成功！模型连接正常，模型将文本向量化的能力。',
            'support_image': False,
        }

    # ────────────────────────────────────────────────
    # Rerank 模型
    # ────────────────────────────────────────────────
    @staticmethod
    def test_rerank_model(model_config: Dict[str, Any]) -> Dict[str, Any]:
        model = LLMFactory.create_model('rerank', model_config)
        documents = [
            '湖南大学是一所位于长沙的综合性大学',
            '学生日常学习需要满足教育部门要求',
            '日常学习小明喜欢看动画片娱乐自己',
        ]
        response = model.generate('学生日常学习', documents=documents, top_n=2)
        if 'error' in response or not response.get('ranked_documents'):
            return {
                'success': False,
                'message': f'测试失败: {response.get("error") or "未返回重排结果"}',
                'support_image': False,
            }
        return {
            'success': True,
            'message': '测试成功！模型连接正常，模型成功对文档进行重排。',
            'support_image': False,
        }
