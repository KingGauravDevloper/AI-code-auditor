🏗️ 1. The Architecture: Hybrid "Privacy-First" AI
The core innovation here is how the system handles Data Privacy. Usually, sending code to a cloud LLM is a security risk because it might contain secrets.

Local Layer (The Shield): Uses DeepSeek-Coder (running on your machine via Ollama). This model scans your code for API keys, passwords, and private data and redacts them before they leave your network.

RAG Layer (The Context): Uses ChromaDB to index your specific company rules. This ensures the AI isn't just giving general advice, but is following your specific project standards.

Cloud Layer (The Brain): Uses Gemini 1.5 Flash. Because the code is now "clean" (redacted), we can safely send it to Gemini. Gemini is powerful enough to understand complex logic, find bugs, and decide which tools to use.

MCP Layer (The Hands): The Model Context Protocol allows Gemini to "reach back" into your computer to read and write files via a standardized server.

🛠️ 2. Detailed Component Breakdown
A. mcp_git_server.py (The Interface)
This is an MCP Server. Think of it as a secure API for your local machine that the AI can talk to.

get_git_diff: It runs git diff --cached. This limits the AI's "vision" to only the code you have staged (using git add), which is a safety best practice.

overwrite_file: This is the most powerful tool. If Gemini finds a bug, it sends a block of corrected code back to this tool, which then physically saves the file on your hard drive.

B. audit_agent.py (The Orchestrator)
This script manages the workflow:

Tool Binding: It tells Gemini, "Hey, you have a tool called OverwriteFile." This changes Gemini's behavior—instead of just talking, it looks for opportunities to use that tool.

Vector Database (RAG): It reads company_guidelines.txt, turns the text into numbers (embeddings) using nomic-embed-text, and stores them. When it finds code, it searches for the rules that match that specific code.

Streaming Redaction: It uses the local LLM to "clean" the code. We use .stream() so that for large files, the process is faster and doesn't time out.

C. company_guidelines.txt (The Law)
This is a simple text file, but it’s the most important part for a developer. You can define things like:

"We use pydantic for data validation."

"Always use async/await for database calls."

"Maximum complexity allowed for loops is O(n)."

🔄 3. The Execution Flow (Step-by-Step)
Initialization: The script starts and initializes the local Vector DB with your rules.

Git Interaction: It asks the MCP server, "What has the developer changed?"

Local Redaction: The staged code is passed to DeepSeek. DeepSeek outputs the same code but replaces API_KEY = "123" with API_KEY = "[REDACTED]".

Retrieval: The system looks at the redacted code and asks the Vector DB, "Are there any guidelines for this type of code?" (e.g., if it sees a loop, it pulls the "O(n) complexity" rule).

Gemini Analysis: Gemini receives the Clean Code + Relevant Rules.

The Decision:

Scenario A: The code is fine. Gemini responds with "No issues found."

Scenario B: Gemini finds a violation. It generates a Tool Call containing the path of the file and the corrected code.

Auto-Fix: The script sees the Tool Call, runs the overwrite_file MCP tool, and your local file is updated instantly.

🛡️ 4. Safety and Best Practices
Because this system can overwrite your hard drive, several safety layers are built in:

Git Requirement: By using git diff, you ensure you are in a version-controlled environment. If the AI breaks something, you can simply type git checkout . to undo everything.

Local Secret Redaction: Your keys never hit Google's servers.

Subprocess Isolation: The MCP server uses subprocess.DEVNULL to ensure that running git commands doesn't accidentally hang the entire Python process.

📦 5. Requirements Summary
To make this work, you need these four Python "pillars":

mcp: The protocol for AI-to-Local communication.

langchain-google-genai: The bridge to Gemini.

langchain-ollama: The bridge to your local private models.

chromadb: The storage for your project rules.