# 爬虫项目

这是一个基础的爬虫项目，针对不同网站实现高精度的爬虫，将网页内容转换为 Markdown 格式并保存到本地。

## 项目特点

- 🎯 **高精度爬取**：针对每个网站实现专门的爬虫逻辑，确保内容准确完整
- 📁 **分类存储**：按网站结构或内容分类，自动组织文件目录
- 📝 **Markdown 格式**：将 HTML 内容转换为 Markdown，便于阅读和编辑
- 🖼️ **图片下载**：自动下载页面中的图片并保存到本地
- 🔧 **可扩展架构**：基于基础类设计，易于添加新的网站爬虫

## 项目结构

```
crawlers/
├── README.md                 # 项目说明文档
├── requirements.txt          # Python 依赖包
├── crawl_cloudwego.py        # CloudWeGo 爬虫入口脚本
└── sites/                    # 爬虫实现目录
    ├── __init__.py
    ├── base_crawler.py       # 基础爬虫类
    └── cloudwego/            # CloudWeGo 网站爬虫
        ├── __init__.py
        └── crawler.py        # CloudWeGo 爬虫实现
```

## 安装

### 1. 克隆项目

```bash
git clone <repository-url>
cd crawlers
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 依赖包说明

- `requests`: HTTP 请求库
- `beautifulsoup4`: HTML 解析库
- `markdownify`: HTML 转 Markdown 工具
- `lxml`: XML/HTML 解析器

## 使用方法

### CloudWeGo 爬虫

```bash
python crawl_cloudwego.py --output ./output --depth 2
```

参数说明：
- `--output` / `-o`: 输出目录路径（必需）
- `--depth` / `-d`: 最大爬取深度（默认: 2）

示例：

```bash
# 爬取 CloudWeGo 网站，保存到 ./output 目录，最大深度为 3
python crawl_cloudwego.py -o ./output -d 3
```

## 输出结构

爬取的内容会按以下结构保存：

```
output/
├── kitex/                    # Kitex 项目文档
│   ├── docs/
│   │   ├── getting-started.md
│   │   └── ...
│   └── images/               # 图片资源
│       └── ...
├── hertz/                    # Hertz 项目文档
│   └── ...
└── ...
```

每个 Markdown 文件都包含 YAML front matter，记录页面的元数据：

```markdown
---
url: https://www.cloudwego.io/zh/docs/kitex/getting-started/
project: Kitex
---

# 内容标题
...
```

## 开发指南

### 基础爬虫类

所有爬虫都应继承 `BaseCrawler` 类，该类提供了以下功能：

#### 初始化参数

- `output_dir` (str): 输出目录路径
- `max_depth` (int): 最大爬取深度（默认: 2）
- `timeout` (int): 请求超时时间，单位秒（默认: 30）
- `delay` (float): 请求之间的延迟时间，单位秒（默认: 0.0）
- `user_agent` (str, 可选): 自定义 User-Agent
- `**kwargs`: 其他爬虫特定的参数

#### 主要方法

- `get_page(url)`: 获取并解析页面，返回 BeautifulSoup 对象
- `save_markdown(content, filename, category, metadata)`: 保存 Markdown 内容到文件
- `download_image(img_url, output_path, base_url)`: 下载图片到本地
- `get_safe_filename(url)`: 从 URL 生成安全的文件名

#### 抽象方法（必须实现）

- `crawl(**kwargs)`: 开始爬取的主方法
- `identify_category(url, content)`: 识别页面所属的分类

### 创建新的爬虫

以 CloudWeGo 爬虫为例，创建新爬虫的步骤：

1. **在 `sites/` 目录下创建新的文件夹**，例如 `sites/example/`

2. **创建爬虫类**，继承 `BaseCrawler`：

```python
from ..base_crawler import BaseCrawler
from bs4 import BeautifulSoup
from typing import Optional

class ExampleCrawler(BaseCrawler):
    """示例网站爬虫"""
    
    BASE_URL = "https://example.com"
    
    def __init__(self, output_dir: str, **kwargs):
        super().__init__(output_dir, **kwargs)
        # 初始化特定参数
    
    def identify_category(self, url: str, content: Optional[BeautifulSoup] = None) -> Optional[str]:
        """识别页面分类"""
        # 实现分类识别逻辑
        pass
    
    def crawl(self, **kwargs):
        """开始爬取"""
        # 实现爬取逻辑
        pass
```

3. **创建入口脚本**（可选），例如 `crawl_example.py`：

```python
#!/usr/bin/env python3
import argparse
from sites.example.crawler import ExampleCrawler

def main():
    parser = argparse.ArgumentParser(description='Example 网站爬虫')
    parser.add_argument('--output', '-o', type=str, required=True, help='输出目录路径')
    parser.add_argument('--depth', '-d', type=int, default=2, help='最大爬取深度')
    
    args = parser.parse_args()
    
    crawler = ExampleCrawler(args.output, max_depth=args.depth)
    crawler.crawl()

if __name__ == '__main__':
    main()
```

### 最佳实践

1. **合理设置爬取深度**：避免过深的递归导致爬取过多页面
2. **添加请求延迟**：使用 `delay` 参数避免过于频繁的请求
3. **错误处理**：妥善处理网络错误和解析错误
4. **分类识别**：实现准确的分类识别逻辑，确保内容正确组织
5. **图片处理**：重写 `download_image` 方法以适配特定网站的图片 URL 格式

## 注意事项

- ⚠️ **遵守网站 robots.txt**：爬取前请检查目标网站的 robots.txt 文件
- ⚠️ **控制爬取频率**：使用 `delay` 参数避免对目标网站造成过大压力
- ⚠️ **版权问题**：爬取的内容仅供学习研究使用，请遵守相关法律法规
- ⚠️ **网站变更**：网站结构可能发生变化，需要定期更新爬虫逻辑

## 许可证

[请根据实际情况填写]

## 贡献

欢迎提交 Issue 和 Pull Request！

