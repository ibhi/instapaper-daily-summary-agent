import sys

from instapaper_mcp.mcp_instance import mcp
import instapaper_mcp.tools
import instapaper_mcp.resources
import instapaper_mcp.prompts

def main():
    # Import tools, resources, and prompts to register them with the mcp instance
    print(f"Starting Instapaper MCP Server with args: {sys.argv}", file=sys.stderr)
    mcp.run()

if __name__ == "__main__":
    main()
