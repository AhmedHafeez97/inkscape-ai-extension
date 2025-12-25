import json, re, sys
from pathlib import Path
from openai import OpenAI

SVG_RE = re.compile(r"<svg[\s\S]*?</svg>", re.IGNORECASE)

BASE_DIR = Path(__file__).parent
CONFIG_PATH = BASE_DIR / "config.json"

def load_config():
    if not CONFIG_PATH.exists():
        raise RuntimeError(
            "Missing config.json"
        )
    
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    if "openai_api_key" not in cfg:
        raise RuntimeError("missing api_key")
    
    return cfg

def main():
    prompt = " ".join(sys.argv[1:]).strip()
    if not prompt:
        raise RuntimeError("Empty prompt")
    
    cfg = load_config()
    client = OpenAI(api_key=cfg["openai_api_key"])

    system = (
        "Output ONLY valid SVG markup. "
        "Return exactly one <svg>...</svg> with width, height, and viewBox. "
        "No markdown. No explanation."
    )

    resp = client.responses.create(
        model=cfg.get("model", "gpt-4.1-mini"),
        input=[
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
    )

    text = ""
    for item in resp.output:
        if item.type == "message":
            for c in item.content:
                if c.type == "output_text":
                    text += c.text

    m = SVG_RE.search(text)
    if not m:
        raise RuntimeError("Model did not return valid SVG")

    print(m.group(0))

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
