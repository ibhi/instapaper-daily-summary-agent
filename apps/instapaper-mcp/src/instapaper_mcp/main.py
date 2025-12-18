import sys

from instapaper_mcp.mcp_instance import mcp

def main():
    print(f"Starting Instapaper MCP Server with args: {sys.argv}", file=sys.stderr)
    mcp.run()

if __name__ == "__main__":
    main()
