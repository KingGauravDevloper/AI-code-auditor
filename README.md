# AI-Code-Auditor 🏗️🛡️

**AI-Code-Auditor** is a hybrid "Privacy-First" infrastructure designed to audit and auto-fix source code without compromising sensitive data. It bridges the gap between powerful cloud LLMs and local security requirements using the **Model Context Protocol (MCP)**.

---

## 🌟 The Innovation: Hybrid Layering

Standard AI coding tools often require sending raw source code to the cloud, risking the exposure of API keys, passwords, and proprietary logic. This system solves that with a four-tier architecture:



1. **Local Layer (The Shield):** Uses **DeepSeek-Coder** (via Ollama) to scan staged code for secrets and redact them locally before they reach the cloud.
2. **RAG Layer (The Context):** Uses **ChromaDB** to index `company_guidelines.txt`. This ensures the AI follows your specific project standards (e.g., "Always use Pydantic for validation").
3. **Cloud Layer (The Brain):** Uses **Gemini 1.5 Flash**. Because the code is now "clean," Gemini can safely analyze complex logic and identify architectural bugs.
4. **MCP Layer (The Hands):** Standardized protocol that allows Gemini to "reach back" into your machine to read diffs and physically overwrite files with fixes.

---

## 🛠️ Component Breakdown

### 1. `mcp_git_server.py`
The interface between the AI and your local file system.
* **get_git_diff:** Limits the AI’s scope to only staged changes (`git add`).
* **overwrite_file:** The execution arm. If Gemini suggests a fix, this tool updates your local file instantly.

### 2. `audit_agent.py`
The orchestrator managing the workflow:
* **Vector DB:** Stores project embeddings using `nomic-embed-text`.
* **Streaming Redactor:** Interfaces with Ollama to sanitize code in real-time.
* **Tool Binder:** Presents the MCP tools to Gemini as callable functions.

### 3. `company_guidelines.txt`
The "Law" of your repository. Define constraints such as:
* *"Always use async/await for database calls."*
* *"Maximum complexity allowed for loops is $O(n)$."*

---

## 🔄 Execution Flow

1.  **Init:** The script initializes the Vector DB with your local guidelines.
2.  **Fetch:** The MCP server retrieves the current `git diff --cached`.
3.  **Sanitize:** DeepSeek replaces `API_KEY = "sk-123"` with `API_KEY = "[REDACTED]"`.
4.  **Retrieve:** The system fetches rules from the Vector DB relevant to the redacted code.
5.  **Analyze:** Gemini receives the **Clean Code + Relevant Rules**.
6.  **Fix:** If a violation is found, Gemini triggers a Tool Call, and the MCP server saves the corrected code to your drive.

---

## 🚀 Getting Started

### Prerequisites
* **Python 3.10+**
* **Ollama** (Models: `deepseek-coder`, `nomic-embed-text`)
* **Google Gemini API Key**

### Installation

```bash
# Clone the repository
git clone [https://github.com/KingGauravDevloper/AI-Code-Auditor.git](https://github.com/KingGauravDevloper/AI-Code-Auditor.git)
cd AI-Code-Auditor

# Install the Python Pillars
pip install mcp langchain-google-genai langchain-ollama chromadb