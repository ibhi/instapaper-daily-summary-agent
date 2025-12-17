import sys

# Use absolute imports so fastmcp run can execute this as a standalone script
from instapaper_mcp.mcp_instance import mcp
# Import modules to register tools, resources, and prompts
from instapaper_mcp import tools
from instapaper_mcp import resources
from instapaper_mcp import prompts

def main():
    print(f"Starting Instapaper MCP Server with args: {sys.argv}", file=sys.stderr)
    mcp.run()

if __name__ == "__main__":
    main()
