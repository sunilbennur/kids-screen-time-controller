"""One-time local configuration; no packages or Internet access required."""
from pathlib import Path
import json
import secrets
import sys

root = Path(__file__).resolve().parent
config_path = root / "bridge_config.json"
if config_path.exists():
    token = json.loads(config_path.read_text(encoding="utf-8"))["token"]
else:
    token = secrets.token_urlsafe(32)
python = str(Path(sys.executable).resolve())
config_path.write_text(json.dumps({"token": token, "python": python}), encoding="utf-8")
(root / "extension" / "config.js").write_text(
    "const BRIDGE_TOKEN = " + json.dumps(token) + ";\n", encoding="utf-8"
)
print("Setup complete.")
print("Open chrome://extensions, turn on Developer mode, click Load unpacked.")
print("Select:", root / "extension")
print("Reload the YouTube tab after loading the extension.")
print("Keep Unhook installed. Start the chosen video, then run kids 20 no.")
