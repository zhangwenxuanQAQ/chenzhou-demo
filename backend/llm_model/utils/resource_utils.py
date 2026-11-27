"""
资源文件路径辅助：测试图片、测试音频
"""
import os
from pathlib import Path


def get_test_image_path(relative_path: str) -> Path:
    """返回测试图片的绝对路径（不存在时抛 FileNotFoundError）
    测试图片目录：backend/test_images/
    """
    test_images_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'test_images')
    image_path = os.path.join(test_images_dir, relative_path)
    if not os.path.exists(image_path):
        raise FileNotFoundError(f'测试图片不存在: {image_path}')
    return Path(image_path)


def get_test_audio_path(relative_path: str) -> Path:
    """返回测试音频的绝对路径（不存在时抛 FileNotFoundError）"""
    test_images_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'test_images')
    audio_path = os.path.join(test_images_dir, relative_path)
    if not os.path.exists(audio_path):
        raise FileNotFoundError(f'测试音频不存在: {audio_path}')
    return Path(audio_path)
