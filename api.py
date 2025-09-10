import os
import subprocess
import tempfile
import zipfile
from fastapi import FastAPI, File, UploadFile
from fastapi.responses import JSONResponse
from huggingface_hub import InferenceClient
from glob import glob

app = FastAPI()

# Set your keys (Note: use environment variables in production!)
os.environ["OPENAI_API_KEY"] = "sk-proj-..."  # Optional
HF_TOKEN = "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"

# Hugging Face client
client = InferenceClient(
    model="meta-llama/Meta-Llama-3-8B-Instruct",
    token=HF_TOKEN,
)


def extract_code(zip_path):
    tmp_dir = tempfile.mkdtemp()
    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
        zip_ref.extractall(tmp_dir)
    return tmp_dir


def extract_code_snippets(folder_path):
    snippets = []
    for ext in ['.py', '.js', '.ts', '.java', '.kt']:
        for file in glob(os.path.join(folder_path, '**', f'*{ext}'), recursive=True):
            try:
                with open(file, 'r', encoding='utf-8', errors='ignore') as f:
                    code = f.read()
                    if len(code) < 3000:
                        snippets.append((file, code))
            except Exception as e:
                print(f"Error reading {file}: {e}")
    return snippets


def explain_issues_with_ai(code_snippets):
    prompt = """You're an AI code auditor. Below is a static scan summary and code snippets. Identify security, privacy, and code quality issues. Suggest possible fixes in bullet points.\n"""
    for path, code in code_snippets[:2]:  # Limit to 2 files
        prompt += f"\n--- {path} ---\n{code[:1500]}\n"

    messages = [
        {"role": "system", "content": "You are a helpful code reviewer."},
        {"role": "user", "content": prompt}
    ]

    print("🧠 Sending request to Hugging Face...")
    response = client.chat_completion(messages, temperature=0.3, max_tokens=700)
    return response


@app.post("/analyze-code")
async def analyze_code(file: UploadFile = File(...)):
    try:
        temp_zip = tempfile.NamedTemporaryFile(delete=False)
        temp_zip.write(await file.read())
        temp_zip.close()

        folder_path = extract_code(temp_zip.name)
        snippets = extract_code_snippets(folder_path)
        ai_report = explain_issues_with_ai(snippets)

        return JSONResponse(content={"report": ai_report}, status_code=200)

    except Exception as e:
        return JSONResponse(content={"error": str(e)}, status_code=500)

if __name__=="__main__":
    import uvicorn
    uvicorn.run(app,host="0.0.0.0",port=8000)
