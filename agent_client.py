import asyncio
import sys
import os
from pydantic import BaseModel, Field
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from langchain_ollama import ChatOllama, OllamaEmbeddings
from langchain_community.document_loaders import TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import Chroma
from langchain_google_genai import ChatGoogleGenerativeAI

# --- 1. DEFINE THE TOOL SCHEMA FOR GEMINI ---
class OverwriteFile(BaseModel):
    """Use this tool to overwrite a file with the corrected, refactored code."""
    file_path: str = Field(description="The path of the file to fix (e.g., 'bad_code.py')")
    new_content: str = Field(description="The complete, fully refactored Python code to write to the file.")

# --- 2. HELPER TO DYNAMICALLY CALL MCP TOOLS ---
async def call_mcp_tool(tool_name: str, arguments: dict) -> str:
    """Opens a quick connection to the MCP server, runs a tool, and closes it."""
    server_params = StdioServerParameters(
        command=sys.executable,
        args=["mcp_git_server.py"],
        env={**os.environ, "PYTHONUNBUFFERED": "1"}
    )
    try:
        async with stdio_client(server_params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool(tool_name, arguments=arguments)
                return result.content[0].text
    except Exception as e:
        return f"Error connecting to MCP: {e}"

def setup_local_rag():
    print("📚 Initializing Local Vector Database...")
    loader = TextLoader("company_guidelines.txt")
    docs = loader.load()
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
    splits = text_splitter.split_documents(docs)
    
    embeddings = OllamaEmbeddings(model="nomic-embed-text")
    vectorstore = Chroma.from_documents(documents=splits, embedding=embeddings)
    return vectorstore.as_retriever(search_kwargs={"k": 2})

async def run_privacy_audit(repo_path: str):
    if not (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")):
      print("\n❌ ERROR: No API Key found! Please set GEMINI_API_KEY or GOOGLE_API_KEY.")
      return

    retriever = setup_local_rag()
    local_llm = ChatOllama(model="deepseek-coder", temperature=0)
    
    # We bind the tool schema to Gemini so it knows it has "hands"
    cloud_llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash", temperature=0.2)
    llm_with_tools = cloud_llm.bind_tools([OverwriteFile])

    # --- FETCH DATA ---
    print("🔌 Asking MCP Server for uncommitted code...")
    abs_repo_path = os.path.abspath(repo_path)
    diff_text = await call_mcp_tool("get_git_diff", {"repo_path": abs_repo_path})
    
    if "No uncommitted changes found" in diff_text or "Error" in diff_text:
        print(f"\nResult: {diff_text}")
        return

    # --- STAGE 1: LOCAL PRIVACY FILTER ---
    print("\n🕵️‍♂️ Passing code to Local LLM for Strict Redaction...\n")
    redact_prompt = f"""
    Rewrite the following Git Diff exactly as it is, but replace any API keys, passwords, or secrets with [REDACTED_SECRET].
    Do not add any comments or markdown. Just output the rewritten text.

    Git Diff:
    {diff_text}
    """
    
    # We use streaming so the 7B model doesn't get stuck in a hallucination loop
    redacted_diff = ""
    for chunk in local_llm.stream(redact_prompt):
        print(chunk.content, end="", flush=True)
        redacted_diff += chunk.content
        
    print("\n\n🔒 Code successfully sanitized by Local AI.")

    # --- STAGE 2: RAG RETRIEVAL ---
    print("🔍 Searching Vector Database for relevant guidelines...")
    relevant_docs = retriever.invoke(redacted_diff)
    rag_context = "\n".join([doc.page_content for doc in relevant_docs])

    # --- STAGE 3: CLOUD ANALYSIS & AUTONOMOUS REPAIR ---
    print("☁️  Gemini is analyzing the code and deciding if it needs to apply a patch...\n")
    
    analysis_prompt = f"""
    You are an Autonomous AI Code Fixer.
    Review the following REDACTED git diff. You must strictly enforce these Company Guidelines:
    {rag_context}
    
    If you find algorithmic bugs (like O(n^2) loops) or security violations, you MUST fix them.
    Extract the filename from the diff (e.g., 'bad_code.py').
    Then, CALL THE `OverwriteFile` TOOL to completely rewrite that file with the optimized, clean Python code.
    
    Redacted Git Diff:
    {redacted_diff}
    """
    
    # Gemini thinks and decides what to do
    response = llm_with_tools.invoke(analysis_prompt)
    
    # Check if Gemini decided to use its "hands"
    if response.tool_calls:
        for tool_call in response.tool_calls:
            if tool_call["name"] == "OverwriteFile":
                file_to_fix = tool_call["args"]["file_path"]
                new_code = tool_call["args"]["new_content"]
                
                print(f"⚠️  Gemini identified a bug in '{file_to_fix}'!")
                print(f"🤖 Agent is autonomously rewriting the file on your hard drive...")
                
                # We intercept the LLM's request and actually run the MCP tool!
                mcp_result = await call_mcp_tool("overwrite_file", {
                    "file_path": file_to_fix, 
                    "new_content": new_code
                })
                print(f"✅ {mcp_result}")
    else:
        print("✅ Gemini analyzed the code and found no critical bugs requiring a rewrite.")

if __name__ == "__main__":
    target_repo = "." 
    asyncio.run(run_privacy_audit(target_repo))