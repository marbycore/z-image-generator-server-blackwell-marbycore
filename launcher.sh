#!/bin/bash

# --- AUTO-INSTALL DEPENDENCIES ---
echo "[SYSTEM] Checking dependencies..."
if [[ -f "requirements.txt" ]]; then
    python3 -m pip install -r requirements.txt
else
    echo "[SYSTEM] No additional dependencies required."
fi

# --- CONFIGURATION ---
CONFIG_FILE="config.json"

if [[ ! -f "$CONFIG_FILE" ]]; then
    echo "{\"comfyui_path\": \"$HOME/ComfyUI\", \"server_port\": 5050, \"comfyui_port\": 8188, \"workflow_file\": \"workflow-image_z-blackwell.json\", \"output_prefix\": \"qwen_out\"}" > "$CONFIG_FILE"
fi

# Read Path from JSON
COMFY_PATH=$(python3 -c "import json; print(json.load(open('$CONFIG_FILE'))['comfyui_path'])")

# Validate Path
while [[ ! -f "$COMFY_PATH/main.py" ]]; do
    echo "[WARNING] ComfyUI not found at $COMFY_PATH"
    read -p "Please enter the FULL PATH to ComfyUI folder: " NEW_PATH
    NEW_PATH="${NEW_PATH/#\~/$HOME}" # Expand ~ to home
    python3 -c "import json; d=json.load(open('$CONFIG_FILE')); d['comfyui_path']='$NEW_PATH'; json.dump(d, open('$CONFIG_FILE','w'), indent=4)"
    COMFY_PATH="$NEW_PATH"
done

echo "[SUCCESS] Found ComfyUI at $COMFY_PATH"

# Cleanup
echo "[SYSTEM] Cleaning port 5050..."
fuser -k 5050/tcp 2>/dev/null

# Get Local IP
LOCAL_IP=$(hostname -I | awk '{print $1}')
[[ -z "$LOCAL_IP" ]] && LOCAL_IP="127.0.0.1"

# Launch
echo "[STAGE 1] Launching ComfyUI Backend..."
cd "$COMFY_PATH" && python3 main.py --port 8188 &

echo "[STAGE 2] Launching Qwen API Server..."
cd - > /dev/null
python3 server.py &

# Open Browser
sleep 2
if [[ "$OSTYPE" == "darwin"* ]]; then
    open "http://localhost:5050"
else
    xdg-open "http://localhost:5050" 2>/dev/null || echo "Open http://$LOCAL_IP:5050 in your browser"
fi

wait
