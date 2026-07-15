# Research Paper MCP Server

An MCP server exposing 5 research tools to Claude Desktop for conversational literature review with live arXiv paper retrieval.

Built with Anthropic's FastMCP SDK, `httpx` for HTTP requests, and `pypdf` for PDF text extraction.

---

## Tools

| Tool | Description |
|---|---|
| `search_arxiv` | Search arXiv by keyword, returns top N papers with abstracts |
| `fetch_paper` | Fetch full metadata for a specific paper by arXiv ID |
| `extract_pdf_text` | Download and extract text from a paper's PDF (up to 8 pages) |
| `lookup_author` | Find recent papers by a specific author |
| `compare_papers` | Side-by-side metadata comparison of multiple papers |

---

## Setup

**1. Clone / copy the project**
```bash
cd research-paper-mcp
```

**2. Create a virtual environment**
```bash
python -m venv .venv
source .venv/bin/activate        # Mac/Linux
.venv\Scripts\activate           # Windows
```

**3. Install dependencies**
```bash
pip install -r requirements.txt
```

**4. Run the server (stdio mode for Claude Desktop)**
```bash
python server.py
```

---

## Connect to Claude Desktop

Add the following to your Claude Desktop config file:

**Mac:** `~/Library/Application Support/Claude/claude_desktop_config.json`  
**Windows:** `%APPDATA%\Claude\claude_desktop_config.json`

```json
{
  "mcpServers": {
    "research-paper-server": {
      "command": "python",
      "args": ["/absolute/path/to/research-paper-mcp/server.py"]
    }
  }
}
```

Restart Claude Desktop. You should see the 5 tools available in the tools panel.

---

## Example prompts in Claude Desktop

- *"Search for recent papers on retrieval augmented generation"*
- *"Fetch the paper 2307.09288 and summarize it"*
- *"Extract the methodology section from arXiv paper 2303.08774"*
- *"What has Andrej Karpathy published recently?"*
- *"Compare these two papers: 2307.09288 and 2303.08774"*

---

## Project Structure

```
research-paper-mcp/
├── server.py          # MCP server — all 5 tools
├── requirements.txt   # Dependencies
└── README.md
```
