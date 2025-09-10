from fastapi import FastAPI, UploadFile, File
from fastapi.responses import JSONResponse
from huggingface_hub import InferenceClient
from pathlib import Path
import zipfile
import tempfile
import shutil
import os

app = FastAPI()

# === LLM Client Setup ===
client = InferenceClient(
    model="meta-llama/Meta-Llama-3-8B-Instruct",
    token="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"
)

# === Supported Dependency Files ===
analyzers = {
    "package.json",
    "requirements.txt",
    "pyproject.toml",
    "pubspec.yaml",
    "environment.yml",
    "build.gradle",
    "pom.xml",
    "Cargo.toml",
    "go.mod",
    ".csproj"
}


# === File Reader ===
def read_file_content(file_path):
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        return f"[Error reading {file_path}]: {str(e)}"


# === AI Analyzer ===
def ask_llm(file_name, file_content):
    prompt = f"""
You are a smart AI code dependency auditor. 

A developer has uploaded this `{file_name}` file from their project. Your job is to:
- Identify outdated, insecure, or deprecated packages.
- Suggest the latest stable versions.
- Recommend setup/install commands.
- Return a clear markdown report.

Here is the `{file_name}` content: {file_content}"""

    messages = [
        {"role": "system", "content": "You are a helpful code reviewer."},
        {"role": "user", "content": prompt}
    ]
    response = client.chat_completion(messages, temperature=0.3, max_tokens=1000)
    return response.choices[0].message.content


# === Endpoint ===
@app.post("/analyze/")
async def analyze_dependencies(file: UploadFile = File(...)):
    tmp_dir = tempfile.mkdtemp()
    zip_path = os.path.join(tmp_dir, "uploaded.zip")

    # Save uploaded file to temp location
    with open(zip_path, "wb") as f:
        f.write(await file.read())

    # Extract ZIP
    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
        zip_ref.extractall(tmp_dir)

    report = []
    found = False

    for f in Path(tmp_dir).rglob("*"):
        if f.name in analyzers or f.suffix in analyzers:
            found = True
            content = read_file_content(f)
            ai_response = ask_llm(f.name, content)
            report.append({
                "file": f.name,
                "analysis": ai_response
            })

    shutil.rmtree(tmp_dir)

    if not found:
        return JSONResponse(content={"message": "No supported dependency config files found."}, status_code=404)
    return {"results": report}
if __name__=="__main__":
    import uvicorn
    uvicorn.run(app,host="0.0.0.0",port=8001)