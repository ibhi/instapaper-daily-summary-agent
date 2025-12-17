import sys
from .mcp_instance import mcp
# Import modules to register tools, resources, and prompts
from . import tools
from . import resources
from . import prompts

def main():
    print(f"Starting Instapaper MCP Server with args: {sys.argv}", file=sys.stderr)
    mcp.run()

if __name__ == "__main__":
    main()
