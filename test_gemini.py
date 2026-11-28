from google import genai
from decouple import config

# Initialize Gemini Client using key from .env
client = genai.Client(api_key=config("GEMINI_API_KEY"))

print("Sending test request to Gemini API (model: gemini-3.5-flash-lite)...")

response = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents="Hello! I am Maya from CoolBreeze AC. Confirm that you can hear me in one sentence.",
)

print("\n--- Gemini API Response ---")
print(response.text.strip())
print("---------------------------\n")
