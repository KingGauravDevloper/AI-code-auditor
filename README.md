
# AI Code Auditor 🛡️

A privacy-first, hybrid AI auditing system for VS Code. This extension implements a multi-tier pipeline to redact secrets locally using Ollama and repair complex logic bugs using Gemini 2.5 Flash, guided by custom RAG (Retrieval-Augmented Generation) rules.

---

## 📂 Project Structure

```text
ai-code-auditor/
├── .env                    # Secret API Keys (Excluded from Git)
├── .gitignore              # Project ignore rules
├── company_guidelines.txt  # RAG source: Your custom coding rules
├── package.json            # VS Code extension manifest
├── src/
│   └── extension.ts        # UI Logic & Python process management
├── python_backend/
│   ├── agent_client.py     # Multi-tier Audit Pipeline (Main Logic)
│   └── mcp_git_server.py   # MCP Server (Git & File Tools)
└── venv/                   # Python Virtual Environment

```

---

## 🚀 Installation & Setup

### 1. Requirements

* **Ollama:** [Download here](https://ollama.com/).
* Pull the model: `ollama pull deepseek-coder`


* **Python:** 3.10 or higher.
* **VS Code:** 1.75.0 or higher.

### 2. Python Environment

From the project root, run the following commands to set up the backend:

```bash
# Create and activate virtual environment
python -m venv venv
venv\Scripts\activate

# Install dependencies
pip install langchain-google-genai langchain-ollama mcp langchain-community chromadb python-dotenv

```

### 3. API Configuration

Create a `.env` file in the root directory and add your Gemini API key:

```env
GEMINI_API_KEY=your_actual_key_here

```

### 4. Build Extension

```bash
npm install
npm run compile

```

---

## ⚙️ The Audit Pipeline

The auditor operates in a "Privacy-First" waterfall logic:

1. **MCP Git Fetch:** Uses the Model Context Protocol to fetch uncommitted changes from your local workspace.
2. **Local Triage (Ollama):** Uses `deepseek-coder` to analyze the diff. If it detects algorithms or high complexity, it signals `ESCALATE`.
3. **RAG Retrieval:** If escalated, the system pulls relevant rules from `company_guidelines.txt` using vector embeddings to provide specific context for the audit.
4. **Cloud Repair (Gemini 2.5):** Gemini uses the retrieved context to perform a deep audit, reading the full file context and automatically overwriting bugs via MCP tools.

![AI Auditor Architecture](C:\Users\kingg\ai-code-auditor\audit-pipeline-architecture.png.png)
---

## 📜 Customizing Rules

You can customize the auditor's "brain" by editing `company_guidelines.txt`.

* **Complexity:** "Avoid nested O(n^2) loops; use HashSets for lookups."
* **Security:** "Redact strings matching 'sk-live' or 'AIza'."
* **Logic:** "Ensure palindrome or reversal checks use a temporary variable to preserve the original number."

---

## 🛠️ Usage

* Click the **🛡️ Run Audit** button in the VS Code Status Bar.
* View real-time progress in the **Output Channel** (select "AI Code Auditor" from the dropdown).

---

## 📦 Bundling for Distribution

To share this extension as a `.vsix` file:

1. Install VSCE: `npm install -g @vscode/vsce`
2. Run: `vsce package`

---

## 🛡️ Git Safety (.gitignore)

Ensure you have a `.gitignore` file in your root with the following to keep your repository clean:

```text
node_modules/
out/
venv/
.env
chroma_db/
__pycache__/
*.vsix

```
