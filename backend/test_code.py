from dotenv import load_dotenv
load_dotenv()

from app.services.code_execution import execute_candidate_code

result = execute_candidate_code(
    source_code='print("Hello from OnlineCompiler!")\nprint(10 + 20)',
    language="python",
    stdin=""
)

print(result)