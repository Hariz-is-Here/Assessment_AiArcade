import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_submodules, copy_metadata

SERVICE = os.environ["SERVICE"]
ROOT = Path(SPECPATH).parent
FOLDER = ROOT / SERVICE

PACKAGES = {
    "gateway": ["argon2", "email_validator", "jwt", "sqlalchemy", "redis", "psycopg"],
    "mystery": ["langgraph", "langchain_core", "langchain_openai", "langgraph.checkpoint.sqlite", "tiktoken", "openai"],
    "kitchen": ["crewai", "crewai_core", "litellm", "tiktoken", "openai", "instructor", "json_repair"],
    "quiz": ["google.adk", "google.genai", "litellm", "tiktoken", "openai"],
}
METADATA = {
    "gateway": ["fastapi", "starlette", "pydantic", "email-validator", "argon2-cffi", "sqlalchemy"],
    "mystery": ["langchain-core", "langchain-openai", "langgraph", "langgraph-checkpoint", "langgraph-checkpoint-sqlite",
                "openai", "tiktoken", "pydantic", "fastapi"],
    "kitchen": ["crewai", "litellm", "openai", "tiktoken", "pydantic", "fastapi", "opentelemetry-api", "opentelemetry-sdk"],
    "quiz": ["google-adk", "google-genai", "litellm", "openai", "tiktoken", "pydantic", "fastapi", "opentelemetry-api",
             "opentelemetry-sdk"],
}

HEAVY_UNUSED = ["litellm.proxy", "botocore", "boto3", "lancedb", "pyarrow", "pdfminer", "pypdfium2", "pypdfium2_raw", "hf_xet", "chromadb", "onnxruntime",
                "docling", "pandas", "torch", "transformers", "sentence_transformers"]
datas, binaries, hidden = [], [], collect_submodules("uvicorn")
if SERVICE != "gateway":
    hidden += ["tiktoken_ext", "tiktoken_ext.openai_public"]
for package in PACKAGES[SERVICE]:
    try:
        found = collect_all(package)
    except Exception:
        continue
    datas += [item for item in found[0] if "litellm/proxy" not in item[0].replace("\\", "/")]
    binaries += found[1]
    hidden += [module for module in found[2] if not any(module == h or module.startswith(h + ".") for h in HEAVY_UNUSED)
               and ".memory." not in module and ".knowledge." not in module and ".rag." not in module
               and not module.startswith("litellm.proxy")]
for name in METADATA[SERVICE]:
    try:
        datas += copy_metadata(name, recursive=True)
    except Exception:
        pass
for folder in ("data",):
    if (FOLDER / folder).is_dir():
        datas.append((str(FOLDER / folder), folder))
if SERVICE == "quiz":
    hidden += ["quiz_agents", "quiz_agents.agent"]

a = Analysis(
    [str(FOLDER / "main.py")],
    pathex=[str(FOLDER), str(ROOT / "shared"), str(ROOT / "harness")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hidden,
    excludes=["pytest", "tests", "IPython", "matplotlib", "tensorflow", "sklearn", "scipy", "tkinter"] + HEAVY_UNUSED,
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name=SERVICE, console=True)
coll = COLLECT(exe, a.binaries, a.datas, name=SERVICE)
