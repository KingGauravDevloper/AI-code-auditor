import asyncio
import os
import sys
import re
from pydantic import BaseModel, Field
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from langchain_ollama import ChatOllama
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from langchain_community.document_loaders import TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import Chroma
from langchain_core.messages import HumanMessage, ToolMessage, SystemMessage
from dotenv import load_dotenv

# Initialize Environment
load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))

# --- SCHEMAS ---

class OverwriteFile(BaseModel):
    """USE THIS TO FIX BUGS. Overwrites the file with corrected code."""
    file_path: str = Field(description="The absolute path to the file.")
    new_content: str = Field(description="The complete new content for the file.")

class ReadFile(BaseModel):
    """USE THIS FIRST. Reads the file content to identify where the bug is."""
    file_path: str = Field(description="The absolute path to the file.")

# --- HELPERS ---
async def call_mcp_tool(tool_name: str, arguments: dict) -> str:
    backend_dir = os.path.dirname(os.path.abspath(__file__))
    server_params = StdioServerParameters(
        command=sys.executable,
        args=[os.path.join(backend_dir, "mcp_git_server.py")],
        env={**os.environ, "PYTHONUNBUFFERED": "1"}
    )
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(tool_name, arguments=arguments)
            return result.content[0].text

def setup_rag():
    root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(root_dir, "company_guidelines.txt")
    loader = TextLoader(path, encoding='utf-8')
    splits = RecursiveCharacterTextSplitter(chunk_size=500).split_documents(loader.load())
    embeddings = GoogleGenerativeAIEmbeddings(model="gemini-embedding-001")
    return Chroma.from_documents(documents=splits, embedding=embeddings).as_retriever()

# --- THE CORE PIPELINE ---
async def run_audit(repo_path: str):
    # --- STEP 1: FETCH CHANGES ---
    print("🚀 [1/4] Fetching Git Changes...", flush=True)
    repo_path = os.path.abspath(repo_path)
    diff = await call_mcp_tool("get_git_diff", {"repo_path": repo_path})
    
    if "No uncommitted changes" in diff or "Clean" in diff:
        return print("✅ Workspace is clean. Audit skipped.", flush=True)

    # --- STEP 2: LOCAL TRIAGE (Ollama) ---
    print("🕵️‍♂️ [2/4] Local Triage (Ollama)...", flush=True)
    try:
        local_llm = ChatOllama(
            model="deepseek-coder", 
            base_url="http://127.0.0.1:11434", 
            timeout=20,
            num_predict=50 # HARD LIMIT on output length
        )
        
        triage_prompt = (
            f"Diff:\n{diff}\n\n"
            "Is this code complex or buggy? "
            "Reply with 'ESCALATE' if it contains logic/algorithms. "
            "Reply with 'SAFE' if it is a simple change."
        )
        
        local_res_raw = local_llm.invoke(triage_prompt).content.strip().upper()
        
        # FAIL-SAFE: If it's too long, it's a hallucination/explanation -> ESCALATE
        if len(local_res_raw.split()) > 5:
            print("⚠️ Local LLM was too chatty. Escalating for safety.", flush=True)
            local_res = "ESCALATE"
        else:
            local_res = local_res_raw

    except Exception as e:
        print(f"⚠️ Local LLM Error: {e}. Defaulting to Cloud.", flush=True)
        local_res = "ESCALATE"

    # --- STEP 3: CLOUD AUDIT (Gemini 2.5) ---
    if "ESCALATE" in local_res:
        print("☁️ [3/4] High-Complexity Audit (Gemini 2.5)...", flush=True)
        
        cloud_llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash", temperature=0)
        retriever = setup_rag()
        relevant_rules = retriever.invoke(diff)
        context = "\n".join([d.page_content for d in relevant_rules])

        messages = [
            SystemMessage(content=(
                f"Rules:\n{context}\n"
                "You are a Security Auditor. If code violates rules, use ReadFile "
                "to see the file and OverwriteFile to fix it. Use Absolute Paths."
            )),
            HumanMessage(content=f"Audit this diff and fix it if necessary:\n{diff}")
        ]

        for i in range(3):
            # Bind tools to a version of the model that handles them
            llm_with_tools = cloud_llm.bind_tools([OverwriteFile, ReadFile])
            response = llm_with_tools.invoke(messages)
            messages.append(response)

            if not response.tool_calls:
                print("🏁 Gemini finished: No further changes needed.", flush=True)
                break
            
            for tool_call in response.tool_calls:
                t_name = tool_call['name']
                t_args = tool_call['args']
                
                print(f"🛠️ Tool Execution: {t_name}", flush=True)
                tool_output = await call_mcp_tool(t_name, t_args)
                messages.append(ToolMessage(content=tool_output, tool_call_id=tool_call['id']))
                
                if t_name == "OverwriteFile":
                    print("✅ [4/4] Audit Success: Code repaired.", flush=True)
                    return
    else:
        print(f"✅ Local LLM marked this as safe. Result: {local_res}", flush=True)

if __name__ == "__main__":
    asyncio.run(run_audit("."))