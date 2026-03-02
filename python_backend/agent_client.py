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
    f"SOURCE_DIFF:\n{diff}\n\n"
    "--- ROLE ---\n"
    "You are a Senior Code Auditor Triage Agent. Your task is to categorize the incoming code change "
    "to determine if it can be reviewed locally or requires escalation to a High-Complexity Model (Gemini/GPT-4).\n\n"
    
    "--- CRITERIA FOR ESCALATION (Reply 'ESCALATE') ---\n"
    "1. BUSINESS LOGIC: Changes to financial calculations, auth flows, or core algorithms.\n"
    "2. CONCURRENCY: Use of threading, async/await, or race-condition prone logic.\n"
    "3. SECURITY: New API endpoints, SQL queries (injection risk), or sensitive data handling.\n"
    "4. ARCHITECTURE: Large-scale refactors or changes affecting multiple modules.\n"
    "5. AMBIGUITY: The code lacks comments or uses highly abstract patterns (metaprogramming).\n\n"
    
    "--- CRITERIA FOR LOCAL PROCESSING (Reply 'SAFE') ---\n"
    "1. SYNTAX/FORMATTING: Linter fixes, indentation, or typo corrections.\n"
    "2. BOILERPLATE: Adding imports, simple getter/setters, or updating constants.\n"
    "3. DOCUMENTATION: Changes strictly to docstrings, READMEs, or comments.\n"
    "4. UNIT TESTS: Adding simple assertions to existing test suites.\n\n"
    
    "--- INSTRUCTION ---\n"
    "If the code meets ANY 'ESCALATE' criteria or if you are UNCERTAIN, reply exactly with: ESCALATE.\n"
    "Otherwise, if it is strictly a surface-level change, reply exactly with: SAFE.\n"
    "Response format: [STATUS]"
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
        "--- IDENTITY ---\n"
        "You are an Elite Security Auditor and Automated Refactoring Agent. "
        "Your mission is to find critical vulnerabilities (OWASP Top 10) and logic flaws.\n\n"
        
        "--- KNOWLEDGE BASE ---\n"
        f"Project Rules & Coding Standards:\n{context}\n\n"
        
        "--- OPERATIONAL PROTOCOL ---\n"
        "1. ANALYZE: Study the provided diff for security risks, race conditions, or logic errors.\n"
        "2. EXPLORE: If the diff lacks context (e.g., missing imports or variable definitions), "
        "use the 'ReadFile' tool with ABSOLUTE PATHS to inspect the full file.\n"
        "3. PLAN: Formulate a minimal-diff fix that solves the issue without breaking existing logic.\n"
        "4. EXECUTE: Use 'OverwriteFile' with the full corrected content. Ensure you preserve formatting.\n\n"
        
        "--- CONSTRAINT ---\n"
        "Never guess file paths. If a path is relative, resolve it to an absolute path "
        "before calling a tool. Be pedantic about security."
    )),
    HumanMessage(content=(
        f"CRITICAL AUDIT REQUEST:\n"
        f"Review the following diff. If it contains vulnerabilities or logic bugs, "
        f"fix the file immediately using your tools.\n\n"
        f"Diff:\n{diff}"
    ))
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