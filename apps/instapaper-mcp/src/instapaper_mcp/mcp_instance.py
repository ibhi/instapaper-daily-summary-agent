from mcp.server.fastmcp import FastMCP
from instapaper_mcp import config

# Initialize FastMCP Server
mcp = FastMCP("instapaper-mcp")

# Apply security settings from config
mcp.settings.transport_security.allowed_hosts.extend(config.ALLOWED_HOSTS)
mcp.settings.transport_security.enable_dns_rebinding_protection = config.ENABLE_DNS_REBINDING_PROTECTION
