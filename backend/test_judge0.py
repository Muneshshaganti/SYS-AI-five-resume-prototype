
import os
import json
import urllib.request
import urllib.error
from dotenv import load_dotenv

load_dotenv()

API_URL = os.getenv("CODE_EXECUTION_API_URL")
API_KEY = os.getenv("CODE_EXECUTION_API_KEY")

payload = {
    "compiler": "python-3.14",
    "code": "print('Hello from SYS-AI Assessment!')",
    "input": "",
    "time_limit": 5
}

request = urllib.request.Request(
    API_URL,
    data=json.dumps(payload).encode("utf-8"),
    headers={
        "Authorization": API_KEY,
        "Content-Type": "application/json",
        "Accept": "application/json"
    },
    method="POST"
)

try:
    with urllib.request.urlopen(request, timeout=35) as response:
        result = json.loads(response.read().decode("utf-8"))
        print(json.dumps(result, indent=2))

except urllib.error.HTTPError as e:
    print("HTTP Error:", e.code)
    print(e.read().decode())

except Exception as e:
    print("Error:", e)
