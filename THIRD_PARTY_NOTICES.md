# Third-party components

The Folder Chat code in this repository is MIT licensed (see `LICENSE`).
The components below are **not** stored in this repository. `tools/setup.ps1` downloads them from
their official sources at install time, and each one keeps its own license.

| Component | Used for | License | Source |
|---|---|---|---|
| Qwen3-4B-Instruct-2507 (Alibaba Cloud / Qwen team) | AI model that writes the answer | Apache-2.0 | https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507 |
| Qwen3-4B-Instruct-2507 GGUF Q4_K_M (Unsloth) | quantized file of the model above | Apache-2.0 (same as base model) | https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF |
| llama.cpp (`llama-server`, Vulkan build) | runs the model on the GPU | MIT | https://github.com/ggml-org/llama.cpp |
| uv (Astral) | downloads Python and libraries | MIT or Apache-2.0 | https://github.com/astral-sh/uv |
| Python 3.12 (CPython, standalone build installed by uv) | runtime | PSF License for CPython; the build bundles other open-source libraries under their own licenses | https://www.python.org |
| PyThaiNLP | Thai word segmentation | Apache-2.0 | https://github.com/PyThaiNLP/pythainlp |
| openpyxl | reads .xlsx / .xlsm | MIT | https://foss.heptapod.net/openpyxl/openpyxl |
| python-docx | reads .docx | MIT | https://github.com/python-openxml/python-docx |
| lxml (used by python-docx) | XML parsing | BSD-3-Clause | https://github.com/lxml/lxml |
| pypdfium2 / PDFium | reads .pdf | Apache-2.0 or BSD-3-Clause / PDFium: BSD-3-Clause | https://github.com/pypdfium2-team/pypdfium2 |

Optional (not installed by `setup.ps1`): `sentence-transformers` (Apache-2.0) with the model
`paraphrase-multilingual-MiniLM-L12-v2` (Apache-2.0).
