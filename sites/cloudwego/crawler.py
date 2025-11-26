"""
CloudWeGo 网站爬虫
用于爬取 https://www.cloudwego.io/zh/ 网站内容，按项目分类存储
"""
import os
import re
import argparse
from pathlib import Path
from typing import Dict, List, Optional, Set
from urllib.parse import urljoin, urlparse, unquote
import requests
from bs4 import BeautifulSoup
from markdownify import markdownify as md

from ..base_crawler import BaseCrawler


class CloudWeGoCrawler(BaseCrawler):
    """CloudWeGo 网站爬虫类"""
    
    BASE_URL = "https://www.cloudwego.io"
    BASE_ZH_URL = "https://www.cloudwego.io/"
    
    # 项目名称映射
    PROJECTS = {
        'kitex': 'Kitex',
        'hertz': 'Hertz',
        'volo': 'Volo',
        'netpoll': 'Netpoll',
        'eino': 'Eino',
        'sonic': 'Sonic',
        'shmipc': 'Shmipc',
    }
    
    def __init__(self, output_dir: str, max_depth: int = 2, timeout: int = 30, delay: float = 0.0, **kwargs):
        """
        初始化爬虫
        
        Args:
            output_dir: 输出目录路径
            max_depth: 最大爬取深度（默认: 2）
            timeout: 请求超时时间（秒）（默认: 30）
            delay: 请求之间的延迟时间（秒）（默认: 0.0）
            **kwargs: 其他参数
        """
        super().__init__(output_dir, max_depth=max_depth, timeout=timeout, delay=delay, **kwargs)
        self.project_urls: Dict[str, List[str]] = {project: [] for project in self.PROJECTS.keys()}
        
    def get_page(self, url: str) -> Optional[BeautifulSoup]:
        """获取并解析页面"""
        if url in self.visited_urls:
            return None
            
        try:
            print(f"正在访问: {url}")
            response = self.session.get(url, timeout=self.timeout)
            response.raise_for_status()
            response.encoding = 'utf-8'
            self.visited_urls.add(url)
            return BeautifulSoup(response.text, 'html.parser')
        except Exception as e:
            print(f"访问 {url} 失败: {e}")
            return None
    
    def identify_category(self, url: str, content: Optional[BeautifulSoup] = None) -> Optional[str]:
        """
        识别页面所属的分类（实现基类抽象方法）
        
        Args:
            url: 页面 URL
            content: 页面内容（可选）
            
        Returns:
            分类名称（小写），如果无法识别则返回 None
        """
        return self.identify_project(url, content)
    
    def identify_project(self, url: str, content: Optional[BeautifulSoup] = None) -> Optional[str]:
        """
        识别页面所属的项目
        
        Args:
            url: 页面 URL
            content: 页面内容（可选）
            
        Returns:
            项目名称（小写），如果无法识别则返回 None
        """
        # 从 URL 路径判断（支持 /docs/kitex/ 这样的路径）
        url_lower = url.lower()
        for project_key, project_name in self.PROJECTS.items():
            # 匹配多种路径模式：
            # - /kitex/
            # - /docs/kitex/
            # - /zh/docs/kitex/
            # - /kitex
            patterns = [
                f'/{project_key}/',
                f'/docs/{project_key}/',
                f'/zh/docs/{project_key}/',
                f'/en/docs/{project_key}/',
                f'/{project_key}',
            ]
            for pattern in patterns:
                if pattern in url_lower:
                    return project_key
        
        # 从页面内容判断（查找导航栏、标题等）
        if content:
            # 查找页面标题
            title = content.find('title')
            if title:
                title_text = title.get_text().lower()
                for project_key, project_name in self.PROJECTS.items():
                    if project_key in title_text or project_name.lower() in title_text:
                        return project_key
            
            # 查找导航栏中的项目链接
            nav_links = content.find_all('a', href=True)
            for link in nav_links:
                href = link.get('href', '').lower()
                for project_key in self.PROJECTS.keys():
                    patterns = [
                        f'/{project_key}/',
                        f'/docs/{project_key}/',
                        f'/zh/docs/{project_key}/',
                        f'/en/docs/{project_key}/',
                    ]
                    for pattern in patterns:
                        if pattern in href:
                            return project_key
        
        return None
    
    def download_image(self, img_url: str, output_path: Path) -> Optional[str]:
        """
        下载图片
        
        Args:
            img_url: 图片 URL
            output_path: 输出目录
            
        Returns:
            本地图片路径（相对于输出目录），如果失败返回 None
        """
        try:
            # 处理相对路径和绝对路径
            if img_url.startswith('//'):
                img_url = 'https:' + img_url
            elif img_url.startswith('/'):
                img_url = self.BASE_URL + img_url
            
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
    
    def convert_to_markdown(self, soup: BeautifulSoup, base_url: str, output_path: Path) -> str:
        """
        将 HTML 转换为 Markdown，并处理图片
        
        Args:
            soup: BeautifulSoup 对象
            base_url: 基础 URL，用于处理相对路径
            output_path: 输出目录路径
            
        Returns:
            Markdown 内容
        """
        # 移除不需要的元素
        for element in soup.find_all(['script', 'style', 'nav', 'footer', 'header']):
            element.decompose()
        
        # 处理图片
        for img in soup.find_all('img'):
            img_url = img.get('src') or img.get('data-src')
            if img_url:
                local_path = self.download_image(img_url, output_path)
                if local_path:
                    img['src'] = local_path
        
        # 处理链接，转换为绝对路径
        for link in soup.find_all('a', href=True):
            href = link.get('href')
            if href and not href.startswith('http') and not href.startswith('#'):
                link['href'] = urljoin(base_url, href)
        
        # 转换为 Markdown
        md_content = md(str(soup), heading_style="ATX")
        
        return md_content
    
    def get_safe_filename(self, url: str) -> str:
        """从 URL 生成安全的文件名"""
        parsed = urlparse(url)
        path = parsed.path.strip('/')
        if not path or path == 'zh' or path == 'zh/':
            return 'index'
        
        # 移除语言前缀
        path = re.sub(r'^zh/', '', path)
        path = re.sub(r'^en/', '', path)
        
        # 替换特殊字符
        filename = re.sub(r'[^\w\-_/]', '_', path)
        filename = re.sub(r'_+', '_', filename)
        filename = filename.strip('_')
        
        if not filename:
            return 'index'
        
        return filename
    
    def save_page(self, url: str, content: BeautifulSoup, project: str):
        """
        保存页面为 Markdown
        
        Args:
            url: 页面 URL
            content: 页面内容
            project: 项目名称
        """
        # 创建项目目录
        project_dir = self.output_dir / project
        project_dir.mkdir(exist_ok=True)
        
        # 生成文件名
        filename = self.get_safe_filename(url)
        if not filename.endswith('.md'):
            filename += '.md'
        
        filepath = project_dir / filename
        
        # 如果文件名包含路径分隔符，需要创建父目录
        # 直接创建父目录（如果不存在）
        filepath.parent.mkdir(parents=True, exist_ok=True)
        
        # 转换并保存
        md_content = self.convert_to_markdown(content, url, project_dir)
        
        # 添加元数据
        metadata = f"""---
url: {url}
project: {self.PROJECTS.get(project, project)}
---

"""
        full_content = metadata + md_content
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(full_content)
        
        print(f"  保存页面: {filepath}")
    
    def discover_project_pages(self, start_url: str, max_depth: int = 2, current_depth: int = 0) -> Dict[str, List[str]]:
        """
        发现项目相关的页面（递归）
        
        Args:
            start_url: 起始 URL
            max_depth: 最大深度
            current_depth: 当前深度
            
        Returns:
            项目 URL 字典
        """
        # 始终返回包含所有项目键的字典
        project_urls = {project: [] for project in self.PROJECTS.keys()}
        
        if current_depth >= max_depth:
            return project_urls
        
        soup = self.get_page(start_url)
        if not soup:
            return project_urls
        
        # 查找所有链接
        links = soup.find_all('a', href=True)
        general_urls = []
        
        for link in links:
            href = link.get('href', '')
            if not href or href.startswith('#') or href.startswith('mailto:') or href.startswith('javascript:'):
                continue
            
            # 转换为绝对 URL
            if href.startswith('/'):
                full_url = self.BASE_URL + href
            elif not href.startswith('http'):
                full_url = urljoin(start_url, href)
            else:
                full_url = href
            
            # 规范化 URL（移除末尾的 / 和 fragment）
            full_url = full_url.rstrip('/')
            if '#' in full_url:
                full_url = full_url.split('#')[0]
            
            # 只处理 cloudwego.io 域名的链接
            if 'cloudwego.io' not in full_url:
                continue
            
            # 跳过已访问的 URL
            if full_url in self.visited_urls:
                continue
            
            # 识别项目
            project = self.identify_project(full_url, None)
            if project:
                if full_url not in project_urls[project]:
                    project_urls[project].append(full_url)
                    # 递归发现该项目的子页面
                    if current_depth < max_depth - 1:
                        sub_urls = self.discover_project_pages(full_url, max_depth, current_depth + 1)
                        for p, urls in sub_urls.items():
                            project_urls[p].extend([u for u in urls if u not in project_urls[p]])
            else:
                # 可能是通用页面，也收集起来
                if full_url not in general_urls and current_depth < max_depth - 1:
                    general_urls.append(full_url)
        
        return project_urls
    
    def _get_url_depth(self, url: str, base_url: str) -> int:
        """
        计算 URL 相对于基础 URL 的深度
        
        Args:
            url: 目标 URL
            base_url: 基础 URL
            
        Returns:
            URL 深度（从基础 URL 开始的层级数）
        """
        base_path = urlparse(base_url).path.strip('/')
        url_path = urlparse(url).path.strip('/')
        
        if not base_path:
            # 如果基础路径为空，计算目标路径的深度
            return len([p for p in url_path.split('/') if p])
        
        # 计算路径部分的深度
        base_parts = [p for p in base_path.split('/') if p]
        url_parts = [p for p in url_path.split('/') if p]
        
        # 如果目标路径不以基础路径开头，返回一个较大的值
        if len(url_parts) < len(base_parts):
            print(f"url_parts: {url_parts}, base_parts: {base_parts}")
            return 999  # 返回大值表示不在同一路径下
        
        # 检查是否在同一路径下
        for i in range(len(base_parts)):
            if i >= len(url_parts) or base_parts[i] != url_parts[i]:
                print(f"base_parts[i]: {base_parts[i]}, url_parts[i]: {url_parts[i]}")
                return 999  # 不在同一路径下
        
        # 深度 = 目标路径长度 - 基础路径长度
        return len(url_parts) - len(base_parts)
    
    def add_known_doc_urls(self) -> Dict[str, List[str]]:
        """
        添加已知的文档 URL（确保重要页面被爬取）
        
        Returns:
            项目 URL 字典
        """
        project_urls = {project: [] for project in self.PROJECTS.keys()}
        
        # 为每个项目添加文档首页
        for project_key in self.PROJECTS.keys():
            doc_urls = [
                f"{self.BASE_URL}/zh/docs/{project_key}/",
                f"{self.BASE_URL}/zh/docs/{project_key}",
                f"{self.BASE_URL}/docs/{project_key}/",
            ]
            for url in doc_urls:
                if url not in self.visited_urls:
                    project_urls[project_key].append(url)
        
        return project_urls
    
    def discover_doc_links(self, soup: BeautifulSoup, url: str, project: str) -> List[str]:
        """
        从页面中发现属于指定项目的文档链接
        
        Args:
            soup: BeautifulSoup 对象（已解析的页面）
            url: 当前页面 URL
            project: 项目名称（小写）
            
        Returns:
            发现的文档链接列表
        """
        if not soup:
            return []
        
        found_urls = []
        
        # 查找所有链接
        links = soup.find_all('a', href=True)
        
        for link in links:
            href = link.get('href', '')
            if not href or href.startswith('#') or href.startswith('mailto:') or href.startswith('javascript:'):
                continue
            
            # 转换为绝对 URL
            if href.startswith('/'):
                full_url = self.BASE_URL + href
            elif not href.startswith('http'):
                full_url = urljoin(url, href)
            else:
                full_url = href
            
            # 规范化 URL（移除末尾的 / 和 fragment）
            full_url = full_url.rstrip('/')
            if '#' in full_url:
                full_url = full_url.split('#')[0]
            
            # 只处理 cloudwego.io 域名的链接
            if 'cloudwego.io' not in full_url:
                continue
            
            # 检查是否属于当前项目的文档
            # 必须包含 /docs/{project}/ 或 /zh/docs/{project}/ 或 /en/docs/{project}/
            url_lower = full_url.lower()
            doc_patterns = [
                f'/docs/{project}/',
                f'/zh/docs/{project}/',
                f'/en/docs/{project}/',
            ]
            
            is_project_doc = False
            for pattern in doc_patterns:
                if pattern in url_lower:
                    is_project_doc = True
                    break
            
            if is_project_doc and full_url not in self.visited_urls:
                found_urls.append(full_url)
        
        return found_urls
    
    def crawl_project_docs(self, project: str, start_url: str, max_depth: int) -> int:
        """
        爬取单个项目的文档
        
        Args:
            project: 项目名称（小写）
            start_url: 文档首页 URL
            max_depth: 最大爬取深度
            
        Returns:
            处理的页面数量
        """
        print(f"\n{'='*60}")
        print(f"开始爬取项目: {self.PROJECTS.get(project, project)}")
        print(f"文档首页: {start_url}")
        print(f"最大深度: {max_depth}")
        print(f"{'='*60}")
        
        # 使用队列进行广度优先爬取
        url_queue = [start_url]
        processed_count = 0
        
        while url_queue:
            url = url_queue.pop(0)
            
            # 跳过已访问的 URL
            if url in self.visited_urls:
                continue
            
            # 计算当前深度（相对于文档首页）
            url_path = urlparse(url).path.strip('/')
            start_path = urlparse(start_url).path.strip('/')
            
            # 计算深度：从文档首页开始的路径层级数
            if url_path.startswith(start_path):
                # 移除起始路径，计算剩余部分
                remaining = url_path[len(start_path):].strip('/')
                current_depth = len([p for p in remaining.split('/') if p]) if remaining else 0
            else:
                current_depth = 0
            
            # 检查深度限制
            if current_depth >= max_depth:
                print(f"跳过（超过深度限制）: {url}")
                continue
            
            processed_count += 1
            print(f"\n[{processed_count}] 处理: {url} (深度: {current_depth})")
            
            soup = self.get_page(url)
            if soup:
                # 保存页面
                self.save_page(url, soup, project)
                
                # 如果还有深度，发现并添加子页面
                if current_depth < max_depth - 1:
                    sub_urls = self.discover_doc_links(soup, url, project)
                    for sub_url in sub_urls:
                        if sub_url not in self.visited_urls and sub_url not in url_queue:
                            url_queue.append(sub_url)
                            print(f"  发现子页面: {sub_url}")
        
        print(f"\n项目 {self.PROJECTS.get(project, project)} 完成，共处理 {processed_count} 个页面")
        return processed_count
    
    def crawl(self, max_depth: Optional[int] = None, **kwargs):
        """
        开始爬取
        
        Args:
            max_depth: 最大爬取深度（如果为 None 则使用初始化时的值）
            **kwargs: 其他参数
        """
        if max_depth is None:
            max_depth = self.max_depth
        
        print(f"开始爬取 CloudWeGo 网站文档...")
        print(f"输出目录: {self.output_dir}")
        print(f"最大深度: {max_depth}\n")
        
        total_pages = 0
        
        # 使用 for 循环分别爬取每个项目的文档
        for project_key, project_name in self.PROJECTS.items():
            # 构建文档首页 URL
            doc_url = f"{self.BASE_URL}/zh/docs/{project_key}/"
            
            # 爬取该项目的文档
            pages = self.crawl_project_docs(project_key, doc_url, max_depth)
            total_pages += pages
        
        print(f"\n{'='*60}")
        print(f"爬取完成！")
        print(f"共访问 {len(self.visited_urls)} 个页面")
        print(f"共处理 {total_pages} 个文档页面")
        print(f"内容已保存到: {self.output_dir}")
        print(f"{'='*60}")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='CloudWeGo 网站爬虫')
    parser.add_argument(
        '--output',
        '-o',
        type=str,
        required=True,
        help='输出目录路径'
    )
    parser.add_argument(
        '--depth',
        '-d',
        type=int,
        default=2,
        help='最大爬取深度（默认: 2）'
    )
    
    args = parser.parse_args()
    
    crawler = CloudWeGoCrawler(args.output)
    crawler.crawl(max_depth=args.depth)


if __name__ == '__main__':
    main()

