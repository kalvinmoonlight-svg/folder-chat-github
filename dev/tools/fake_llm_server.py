# DEV: fake llama-server (OpenAI API) for testing the chat page without a GPU.
# Answers only questions about "สมชาย"; everything else -> "ไม่พบข้อมูลในไฟล์". Run: python dev/tools/fake_llm_server.py
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
class H(BaseHTTPRequestHandler):
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        user=body["messages"][1]["content"]
        ans="<think>คิดก่อน</think>คุณสมชายเบอร์ 081-234-5678 [1]" if "สมชาย" in user.split("คำถาม:")[-1] else "ไม่พบข้อมูลในไฟล์"
        out={"choices":[{"message":{"content":ans}}],"usage":{"prompt_tokens":500,"completion_tokens":20},"timings":{"predicted_per_second":42.0,"prompt_per_second":900.0}}
        b=json.dumps(out,ensure_ascii=False).encode(); self.send_response(200); self.send_header("Content-Type","application/json"); self.end_headers(); self.wfile.write(b)
    def log_message(self,*a): pass
HTTPServer(("127.0.0.1",8081),H).serve_forever()
