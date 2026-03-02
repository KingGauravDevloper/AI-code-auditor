from mcp.server.fastmcp import FastMCP
import subprocess

# Initialize the MCP server
mcp = FastMCP("GitCodeAuditor")

@mcp.tool()
def get_git_diff(repo_path: str) -> str:
    """Fetches the uncommitted git diff of a local repository to see what code was just written."""
    try:
        result = subprocess.run(
            ["git", "--no-pager", "diff", "--cached"], 
            cwd=repo_path, 
            capture_output=True, 
            text=True, 
            # CRITICAL FIX: Prevent git from stealing the MCP server's input stream
            stdin=subprocess.DEVNULL,
            timeout=10
        )
        
        # Check if git actually failed (e.g., not a git repository)
        if result.returncode != 0:
            return f"Git error: {result.stderr}"
            
        if not result.stdout.strip():
            return "No uncommitted changes found. The working tree is clean."
            
        return result.stdout

    except subprocess.TimeoutExpired:
        return "Error: Git command timed out."
    except FileNotFoundError:
        return "Error: Directory not found or git is not installed."
    except Exception as e:
        return f"Unexpected error: {str(e)}"

# In mcp_git_server.py
@mcp.tool()
def ReadFile(file_path: str) -> str: # Changed from read_file
    """Reads the exact content of a specific local file for deep analysis."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        return f"Error reading file: {str(e)}"

@mcp.tool()
def OverwriteFile(file_path: str, new_content: str) -> str: # Changed from overwrite_file
    """Overwrites a local file with new content. Use this to fix bugs."""
    try:
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(new_content)
        return f"Successfully updated {file_path}"
    except Exception as e:
        return f"Error writing to file: {str(e)}"

if __name__ == "__main__":
    mcp.run()