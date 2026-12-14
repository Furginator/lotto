"""
MCP server: lets an AI model (Claude Code, or a local model through llama.cpp)
look at the lotto data, experiment log and statistics, read-only.
Start it with:  .venv\\Scripts\\python.exe src\\mcp_server.py   (talks over stdin/stdout)
Needs:          pip install mcp
Robert Furuglyas 2026-12-13
In loving memory of Patricia Furuglyas
"""

# imports
from mcp.server.mcpserver import MCPServer  # mcp 2.x (was FastMCP in 1.x)

import lotto_tools

# constants
server = MCPServer(
    "lotto",
    instructions=(
        "Read-only access to a lottery research project: Powerball and Mega Millions "
        "drawings (with machine drop order where known), rule periods, an experiment log "
        "of every model run, and randomness tests. Use it to judge how models should be "
        "trained and what data is missing. Validation is 2024; 2025 onward is the untouched "
        "test set, so do not tune anything on it."
    ),
)


# tools: each one is a plain function from lotto_tools, described for the model
@server.tool()
def describe_data() -> str:
    """List every table and view with columns and row counts, and each game's date range."""
    return lotto_tools.describe_data()


@server.tool()
def run_query(sql: str) -> str:
    """Run one read-only SQLite SELECT on lotto.db (up to 200 rows). Main views: pb_draws, mm_draws."""
    return lotto_tools.run_query(sql)


@server.tool()
def list_experiments() -> str:
    """Every logged training and baseline run with settings and scores, failures included."""
    return lotto_tools.list_experiments()


@server.tool()
def uniformity_test(game: str) -> str:
    """Chi-square style test: does every ball come up equally often? game = powerball or mega_millions."""
    return lotto_tools.uniformity_test(game)


@server.tool()
def drop_order_test(game: str) -> str:
    """Shuffle test: do some balls come out earlier or later than chance? game = powerball or mega_millions."""
    return lotto_tools.drop_order_test(game)


# entry point
if __name__ == "__main__":
    server.run()   # stdio transport
