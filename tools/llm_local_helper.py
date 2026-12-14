#!/usr/bin/env python3
import sys
import os
import json
import httpx

# Local LLM Proxy Configuration
LLM_API = "https://llmproxy.internal.example.org:11435/v1/chat/completions"
DEFAULT_MODEL = "gemma4:12b-it-qat"
LLM_TOKEN = os.environ.get("LLMPROXY_TOKEN", "")

def query_local_llm(prompt, system_prompt="You are a helpful coding assistant.", model=DEFAULT_MODEL):
    """Query the local Ollama proxy for offloading tasks."""
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.2
    }
    
    headers = {"Authorization": f"Bearer {LLM_TOKEN}"} if LLM_TOKEN else {}
    try:
        with httpx.Client(timeout=120) as client:
            response = client.post(LLM_API, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]["content"]
    except Exception as e:
        return f"Error querying local LLM: {e}"

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: ./llm_local_helper.py <prompt>")
        sys.exit(1)
    
    prompt = " ".join(sys.argv[1:])
    print(query_local_llm(prompt))
