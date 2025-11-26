"""
基础爬虫类
定义所有网站爬虫的通用接口和基础功能
"""
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional, Set
import requests
from bs4 import BeautifulSoup


class BaseCrawler(ABC):
    """基础爬虫类，所有网站爬虫都应继承此类"""
    
    def __init__(
        self,
        output_dir: str,
        max_depth: int = 2,
        timeout: int = 30,
        delay: float = 0.0,
        user_agent: Optional[str] = None,
        **kwargs
    ):
        """
        初始化爬虫
        
        Args:
            output_dir: 输出目录路径，爬取的内容将保存到此目录
            max_depth: 最大爬取深度，控制递归爬取的层级（默认: 2）
            timeout: 请求超时时间（秒）（默认: 30）
            delay: 请求之间的延迟时间（秒），用于避免过于频繁的请求（默认: 0.0）
            user_agent: 自定义 User-Agent，如果为 None 则使用默认值
            **kwargs: 其他爬虫特定的参数
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.max_depth = max_depth
        self.timeout = timeout
        self.delay = delay
        
        # 初始化 HTTP 会话
        self.session = requests.Session()
        default_user_agent = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        self.session.headers.update({
            'User-Agent': user_agent or default_user_agent
        })
        
        # 记录已访问的 URL，避免重复爬取
        self.visited_urls: Set[str] = set()
        
        # 存储其他参数
        self.crawler_params = kwargs
    
    def get_page(self, url: str) -> Optional[BeautifulSoup]:
        """
        获取并解析页面
        
        Args:
            url: 要访问的 URL
            
        Returns:
            BeautifulSoup 对象，如果访问失败则返回 None
        """
        if url in self.visited_urls:
            return None
        
        try:
            print(f"正在访问: {url}")
            response = self.session.get(url, timeout=self.timeout)
            response.raise_for_status()
            response.encoding = 'utf-8'
            self.visited_urls.add(url)
            
            # 如果设置了延迟，在请求之间等待
            if self.delay > 0:
                import time
                time.sleep(self.delay)
            
            return BeautifulSoup(response.text, 'html.parser')
        except Exception as e:
            print(f"访问 {url} 失败: {e}")
            return None
    
    def save_markdown(
        self,
        content: str,
        filename: str,
        category: Optional[str] = None,
        metadata: Optional[dict] = None
    ) -> Path:
        """
        保存 Markdown 内容到文件
        
        Args:
            content: Markdown 内容
            filename: 文件名（可以包含路径，如 'docs/getting-started.md'）
            category: 分类目录，如果提供则会在输出目录下创建子目录
            metadata: 元数据字典，将作为 YAML front matter 添加到文件开头
            
        Returns:
            保存的文件路径
        """
        # 确定输出目录
        if category:
            output_path = self.output_dir / category
        else:
            output_path = self.output_dir
        
        # 创建父目录
        file_path = output_path / filename
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        # 构建文件内容
        if metadata:
            metadata_str = "---\n"
            for key, value in metadata.items():
                metadata_str += f"{key}: {value}\n"
            metadata_str += "---\n\n"
            full_content = metadata_str + content
        else:
            full_content = content
        
        # 保存文件
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(full_content)
        
        print(f"  保存文件: {file_path}")
        return file_path
    
    @abstractmethod
    def crawl(self, **kwargs):
        """
        开始爬取（抽象方法，子类必须实现）
        
        Args:
            **kwargs: 爬虫特定的参数
        """
        pass
    
    @abstractmethod
    def identify_category(self, url: str, content: Optional[BeautifulSoup] = None) -> Optional[str]:
        """
        识别页面所属的分类（抽象方法，子类必须实现）
        
        Args:
            url: 页面 URL
            content: 页面内容（可选）
            
        Returns:
            分类名称，如果无法识别则返回 None
        """
        pass
    
    def get_safe_filename(self, url: str) -> str:
        """
        从 URL 生成安全的文件名（子类可以重写此方法）
        
        Args:
            url: 页面 URL
            
        Returns:
            安全的文件名（不包含扩展名）
        """
        from urllib.parse import urlparse
        import re
        
        parsed = urlparse(url)
        path = parsed.path.strip('/')
        
        if not path:
            return 'index'
        
        # 替换特殊字符
        filename = re.sub(r'[^\w\-_/]', '_', path)
        filename = re.sub(r'_+', '_', filename)
        filename = filename.strip('_')
        
        if not filename:
            return 'index'
        
        return filename
    
    def download_image(
        self,
        img_url: str,
        output_path: Path,
        base_url: Optional[str] = None
    ) -> Optional[str]:
        """
        下载图片到本地（子类可以重写此方法）
        
        Args:
            img_url: 图片 URL（可以是相对路径或绝对路径）
            output_path: 输出目录路径
            base_url: 基础 URL，用于处理相对路径
            
        Returns:
            本地图片路径（相对于输出目录），如果失败返回 None
        """
        from urllib.parse import urljoin, urlparse, unquote
        import os
        
        try:
            # 处理相对路径和绝对路径
            if img_url.startswith('//'):
                img_url = 'https:' + img_url
            elif img_url.startswith('/') and base_url:
                img_url = urljoin(base_url, img_url)
            
            # 解析文件名
            parsed = urlparse(img_url)
            filename = os.path.basename(unquote(parsed.path))
            if not filename or '.' not in filename:
                filename = f"image_{hash(img_url) % 10000}.jpg"
            
            # 创建图片目录
            images_dir = output_path / 'images'
            images_dir.mkdir(exist_ok=True)
            
            local_path = images_dir / filename
            
            # 如果已存在则跳过
            if local_path.exists():
                return f"images/{filename}"
            
            # 下载图片
            response = self.session.get(img_url, timeout=self.timeout, stream=True)
            response.raise_for_status()
            
            with open(local_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            print(f"  下载图片: {filename}")
            return f"images/{filename}"
        except Exception as e:
            print(f"  下载图片失败 {img_url}: {e}")
            return None

