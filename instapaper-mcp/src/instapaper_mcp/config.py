import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configuration
CONSUMER_KEY = os.getenv("INSTAPAPER_CONSUMER_KEY", "")
CONSUMER_SECRET = os.getenv("INSTAPAPER_CONSUMER_SECRET", "")
USERNAME = os.getenv("INSTAPAPER_USERNAME", "")
PASSWORD = os.getenv("INSTAPAPER_PASSWORD", "")
BASE_URL = "https://www.instapaper.com/api/1"
ALLOWED_HOSTS = os.getenv("ALLOWED_HOSTS", "*").split(",")
ENABLE_DNS_REBINDING_PROTECTION = os.getenv("ENABLE_DNS_REBINDING_PROTECTION", "False").lower() == "true"
