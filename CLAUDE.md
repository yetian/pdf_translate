# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

PDF translation tool that uses a local LLM (LM Studio) to translate PDF documents while preserving the original layout. It extracts text blocks with position information, translates via OpenAI-compatible API, and creates a new PDF with translated text overlaid on white rectangles covering the original text.

## Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Basic usage
python pdf_translate.py input.pdf

# Specify output file
python pdf_translate.py input.pdf -o output.pdf

# Specify languages
python pdf_translate.py input.pdf --from English --to Chinese

# Use custom config
python pdf_translate.py input.pdf -c my_config.yaml
```

## Architecture

- `pdf_translate.py` contains the entire application:
  - `TextBlock` dataclass: stores position, text, font info for each extracted text segment
  - `PDFTranslator` class: main orchestrator with workflow methods
    - `extract_text_blocks()`: uses PyMuPDF to extract text spans with bounding boxes
    - `translate_text()`: calls LLM API with translation prompt
    - `translate_blocks()`: batches small blocks together (up to `max_chunk_size`) for efficient API calls, uses `---SEPARATOR---` to split results
    - `create_translated_pdf()`: copies original pages, covers text areas with white rectangles, writes translated text

## Configuration

`config.yaml` contains:
- `api`: base_url, api_key, model name for LM Studio
- `translation`: source/target languages, max_chunk_size for batching
- `pdf`: font_path (optional, for CJK support), font_name

## Prerequisites

- LM Studio must be running with a model loaded before translation
- For CJK languages, specify a font_path in config.yaml that supports those characters
