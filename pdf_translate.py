#!/usr/bin/env python3
"""
PDF翻译工具 - 提取PDF文本并翻译，生成TXT文档
"""

import argparse
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import fitz  # PyMuPDF
import yaml
from openai import OpenAI


@dataclass
class TextBlock:
    """文本块"""
    page_num: int
    bbox: tuple
    text: str
    font_size: float
    font_name: str
    translated_text: Optional[str] = None


class PDFTranslator:
    def __init__(self, config_path: str = "config.yaml"):
        self.config_path = Path(config_path).resolve()
        self.config = self._load_config(config_path)
        self.client = OpenAI(
            base_url=self.config["api"]["base_url"],
            api_key=self.config["api"]["api_key"],
        )

    def _load_config(self, config_path: str) -> dict:
        path = Path(config_path)
        if not path.exists():
            print(f"警告: 配置文件 {config_path} 不存在，使用默认配置")
            return {
                "api": {
                    "base_url": "http://localhost:1234/v1",
                    "api_key": "lm-studio",
                    "model": "local-model",
                },
                "llm": {
                    "temperature": 0.3,
                    "top_p": 0.9,
                    "max_tokens": 4096,
                },
                "translation": {
                    "source_language": "English",
                    "target_language": "Chinese",
                    "max_workers": 8,
                    "batch_size": 10,
                },
            }
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)

    def extract_text_blocks(self, pdf_path: str) -> list[TextBlock]:
        """从PDF提取文本块"""
        blocks = []
        doc = fitz.open(pdf_path)

        for page_num, page in enumerate(doc):
            text_dict = page.get_text("dict")

            for block in text_dict.get("blocks", []):
                if block.get("type") != 0:
                    continue

                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        text = span.get("text", "").strip()
                        if not text:
                            continue

                        blocks.append(TextBlock(
                            page_num=page_num,
                            bbox=span.get("bbox"),
                            text=text,
                            font_size=span.get("size", 12),
                            font_name=span.get("font", "helvetica"),
                        ))

        doc.close()
        return blocks

    def translate_batch(self, texts: list[str], source_lang: str, target_lang: str) -> list[str]:
        """批量翻译"""
        numbered_texts = "\n".join(f"[{i+1}] {text}" for i, text in enumerate(texts))

        prompt = f"""你是一位专业的{source_lang}到{target_lang}翻译专家。请翻译以下编号文本。

要求:
1. 保持编号格式 [1], [2], [3] 等
2. 只输出翻译结果
3. 保持专业术语一致性
4. 确保译文自然流畅

原文:
{numbered_texts}

翻译:"""

        llm_config = self.config.get("llm", {})
        try:
            response = self.client.chat.completions.create(
                model=self.config["api"]["model"],
                messages=[{"role": "user", "content": prompt}],
                temperature=llm_config.get("temperature", 0.3),
                top_p=llm_config.get("top_p", 0.9),
                max_tokens=llm_config.get("max_tokens", 4096),
            )
            result = response.choices[0].message.content.strip()

            translations = []
            for line in result.split("\n"):
                match = re.match(r"\[\d+\]\s*(.*)", line.strip())
                if match:
                    translations.append(match.group(1))
                elif line.strip() and translations:
                    translations[-1] += " " + line.strip()

            if len(translations) != len(texts):
                print(f"批量解析失败，回退逐个翻译")
                return [self.translate_single(t, source_lang, target_lang) for t in texts]

            return translations
        except Exception as e:
            print(f"翻译错误: {e}")
            return texts

    def translate_single(self, text: str, source_lang: str, target_lang: str) -> str:
        """翻译单个文本"""
        prompt = f"""请将以下{source_lang}翻译成{target_lang}。只输出翻译结果。

{text}"""

        llm_config = self.config.get("llm", {})
        try:
            response = self.client.chat.completions.create(
                model=self.config["api"]["model"],
                messages=[{"role": "user", "content": prompt}],
                temperature=llm_config.get("temperature", 0.3),
                top_p=llm_config.get("top_p", 0.9),
                max_tokens=llm_config.get("max_tokens", 4096),
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            print(f"翻译错误: {e}")
            return text

    def translate_blocks(self, blocks: list[TextBlock], source_lang: str, target_lang: str) -> None:
        """翻译所有文本块"""
        max_workers = self.config["translation"].get("max_workers", 4)
        batch_size = self.config["translation"].get("batch_size", 10)
        total = len(blocks)

        batches = [blocks[i:i + batch_size] for i in range(0, total, batch_size)]
        print(f"共 {total} 个文本块，分 {len(batches)} 批处理")

        def process_batch(batch_idx, batch):
            texts = [b.text for b in batch]
            translations = self.translate_batch(texts, source_lang, target_lang)
            for b, t in zip(batch, translations):
                b.translated_text = t
            print(f"翻译进度: {min((batch_idx + 1) * batch_size, total)}/{total}")

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            list(executor.map(lambda args: process_batch(*args), enumerate(batches)))

    def polish_page_text(self, text: str, target_lang: str) -> str:
        """润色页面文本"""
        prompt = f"""请将以下{target_lang}文本润色为通顺流畅的段落。

要求:
1. 保持原文意思
2. 修正语法和不自然表达
3. 合理分段，每段用空行分隔
4. 只输出润色后的文本

原文:
{text}

润色后:"""

        llm_config = self.config.get("llm", {})
        try:
            response = self.client.chat.completions.create(
                model=self.config["api"]["model"],
                messages=[{"role": "user", "content": prompt}],
                temperature=llm_config.get("temperature", 0.3),
                top_p=llm_config.get("top_p", 0.9),
                max_tokens=llm_config.get("max_tokens", 4096),
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            print(f"润色错误: {e}")
            return text

    def polish_all_pages(self, blocks: list[TextBlock], target_lang: str) -> dict[int, str]:
        """按页面润色文本（多线程）"""
        blocks_by_page: dict[int, list[TextBlock]] = {}
        for block in blocks:
            if block.page_num not in blocks_by_page:
                blocks_by_page[block.page_num] = []
            blocks_by_page[block.page_num].append(block)

        polished = {}
        total = len(blocks_by_page)
        max_workers = self.config["translation"].get("max_workers", 4)

        print("正在润色文本...")

        def polish_page(page_num, page_blocks):
            text = " ".join(b.translated_text or "" for b in page_blocks)
            if text.strip():
                return page_num, self.polish_page_text(text, target_lang)
            return page_num, ""

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = []
            for page_num, page_blocks in sorted(blocks_by_page.items()):
                futures.append(executor.submit(polish_page, page_num, page_blocks))

            completed = 0
            for future in futures:
                page_num, text = future.result()
                if text:
                    polished[page_num] = text
                completed += 1
                print(f"润色进度: {completed}/{total}")

        return polished

    def create_txt(self, polished_pages: dict[int, str], output_path: str) -> None:
        """生成TXT文件"""
        with open(output_path, "w", encoding="utf-8") as f:
            f.write("=" * 60 + "\n")
            f.write("翻译文档\n")
            f.write("=" * 60 + "\n\n")

            for page_num in sorted(polished_pages.keys()):
                f.write("-" * 60 + "\n")
                f.write(f"第 {page_num + 1} 页\n")
                f.write("-" * 60 + "\n\n")

                f.write(polished_pages[page_num])
                f.write("\n\n")

        print(f"已生成: {output_path}")

    def translate_pdf(
        self,
        input_path: str,
        output_path: str,
        source_lang: Optional[str] = None,
        target_lang: Optional[str] = None,
    ) -> None:
        """PDF翻译流程"""
        source_lang = source_lang or self.config["translation"]["source_language"]
        target_lang = target_lang or self.config["translation"]["target_language"]

        print(f"提取PDF文本: {input_path}")
        blocks = self.extract_text_blocks(input_path)
        print(f"共提取 {len(blocks)} 个文本块")

        print(f"翻译: {source_lang} -> {target_lang}")
        self.translate_blocks(blocks, source_lang, target_lang)

        polished = self.polish_all_pages(blocks, target_lang)

        print(f"生成TXT文件: {output_path}")
        self.create_txt(polished, output_path)

        print("完成!")


def main():
    parser = argparse.ArgumentParser(description="PDF翻译工具")
    parser.add_argument("input", help="输入PDF文件")
    parser.add_argument("-o", "--output", help="输出TXT文件", default=None)
    parser.add_argument("--from", dest="source", default=None, help="源语言")
    parser.add_argument("--to", dest="target", default=None, help="目标语言")
    parser.add_argument("-c", "--config", default="config.yaml", help="配置文件")

    args = parser.parse_args()

    input_path = Path(args.input)
    output_path = args.output or str(input_path.with_suffix(".txt"))

    translator = PDFTranslator(config_path=args.config)
    translator.translate_pdf(
        input_path=str(input_path),
        output_path=output_path,
        source_lang=args.source,
        target_lang=args.target,
    )


if __name__ == "__main__":
    main()
