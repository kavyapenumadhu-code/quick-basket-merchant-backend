
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Application name
APP_NAME = os.getenv(
    "APP_NAME",
    "QuickBasket Merchant Backend"
)

# JWT configuration
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")

JWT_ALGORITHM = os.getenv(
    "JWT_ALGORITHM",
    "HS256"
)

# Access token expiration
ACCESS_TOKEN_EXPIRE_MINUTES = int(
    os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 60)
)

# Validate required configuration
if not JWT_SECRET_KEY:
    raise RuntimeError("JWT_SECRET_KEY is missing in .env")
