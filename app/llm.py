"""คุยกับ llama-server (OpenAI-compatible API) ด้วย urllib ล้วน ไม่ต้องลงไลบรารีเพิ่ม"""
import json, re, time, urllib.request


class LLM:
    def __init__(self, url="http://127.0.0.1:8081", timeout=300):
        self.url, self.timeout = url.rstrip("/"), timeout

    def chat(self, messages, max_tokens=400, temperature=0.1):
        body = json.dumps({"messages": messages, "max_tokens": max_tokens,
                           "temperature": temperature, "stream": False}).encode("utf-8")
        req = urllib.request.Request(self.url + "/v1/chat/completions", data=body,
                                     headers={"Content-Type": "application/json"})
        t = time.time()
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # localhost ไม่ต้องผ่าน proxy
        with opener.open(req, timeout=self.timeout) as r:
            d = json.loads(r.read().decode("utf-8"))
        text = d["choices"][0]["message"].get("content") or ""
        text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()  # กันโมเดลที่ชอบ "คิดออกเสียง"
        tm = d.get("timings", {})
        stats = {"seconds": round(time.time() - t, 2),
                 "prompt_tokens": d.get("usage", {}).get("prompt_tokens"),
                 "completion_tokens": d.get("usage", {}).get("completion_tokens"),
                 "gen_tok_per_s": round(tm["predicted_per_second"], 1) if "predicted_per_second" in tm else None,
                 "prompt_tok_per_s": round(tm["prompt_per_second"], 1) if "prompt_per_second" in tm else None}
        return text, stats
