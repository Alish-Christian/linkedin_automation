"""LLM fallback chain: Gemini -> Groq -> OpenRouter. Returns text or parsed JSON."""
import os, json, re, requests

def _gemini(p, js):
    m = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
    body = {"contents": [{"parts": [{"text": p}]}]}
    if js: body["generationConfig"] = {"responseMimeType": "application/json"}
    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
                      params={"key": os.environ["GEMINI_API_KEY"]}, json=body, timeout=90)
    r.raise_for_status()
    return r.json()["candidates"][0]["content"]["parts"][0]["text"]

def _openai_style(url, key, model, p, js):
    body = {"model": model, "messages": [{"role": "user", "content": p}]}
    if js and "groq" in url: body["response_format"] = {"type": "json_object"}
    r = requests.post(url, headers={"Authorization": f"Bearer {key}"}, json=body, timeout=90)
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]

def _chain():
    E = os.getenv
    if E("GEMINI_API_KEY"): yield "gemini", lambda p, j: _gemini(p, j)
    if E("GROQ_API_KEY"):
        yield "groq", lambda p, j: _openai_style("https://api.groq.com/openai/v1/chat/completions", E("GROQ_API_KEY"),
                                                  E("GROQ_MODEL", "llama-3.3-70b-versatile"), p, j)
    if E("OPENROUTER_API_KEY"):
        yield "openrouter", lambda p, j: _openai_style("https://openrouter.ai/api/v1/chat/completions", E("OPENROUTER_API_KEY"),
                                                        E("OPENROUTER_MODEL", "meta-llama/llama-3.3-70b-instruct:free"), p, j)

def ask(prompt, as_json=False):
    err = None
    for name, fn in _chain():
        try:
            out = fn(prompt, as_json).strip()
            if as_json:
                out = re.sub(r"^```(?:json)?|```$", "", out.strip(), flags=re.M).strip()
                return json.loads(out)
            return out
        except Exception as e:
            err = f"{name}: {e}"
    raise RuntimeError(f"All LLM providers failed ({err or 'no API keys set'})")
