# PDF翻译工具

使用本地LLM（LM Studio）翻译PDF文档，保持原有排版。

## 安装

```bash
pip install -r requirements.txt
```

## 配置

编辑 `config.yaml` 文件：

```yaml
api:
  base_url: "http://localhost:1234/v1"  # LM Studio API地址
  model: "local-model"                   # 模型名称

translation:
  source_language: "English"             # 默认源语言
  target_language: "Chinese"             # 默认目标语言
```

## 使用

```bash
# 基本用法
python pdf_translate.py input.pdf

# 指定输出文件
python pdf_translate.py input.pdf -o output.pdf

# 指定语言
python pdf_translate.py input.pdf --from English --to Chinese

# 指定配置文件
python pdf_translate.py input.pdf -c my_config.yaml
```

## 注意事项

1. **LM Studio** 需要先启动并加载模型
2. **字体支持**：翻译中文等语言时，建议在 `config.yaml` 中指定支持该语言的字体路径
3. **基于字符的PDF**：此工具适用于文本型PDF，不适用于扫描图片型PDF

## 参数说明

| 参数 | 说明 |
|------|------|
| `input` | 输入PDF文件路径 |
| `-o, --output` | 输出PDF文件路径（默认：原文件名_translated.pdf）|
| `--from` | 源语言 |
| `--to` | 目标语言 |
| `-c, --config` | 配置文件路径 |
