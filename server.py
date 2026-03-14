import json
import urllib.request
import time
import os
import socket
import base64
from http.server import BaseHTTPRequestHandler, HTTPServer
from datetime import datetime
from urllib.parse import parse_qs

# --- ESTÉTICA PROFESIONAL BLACKWELL (ANSI) ---
C_BOLD = "\033[1m"
C_GREEN = "\033[92m"
C_CYAN = "\033[96m"
C_YELLOW = "\033[93m"
C_MAGENTA = "\033[95m"
C_WHITE = "\033[97m"
C_RESET = "\033[0m"

# --- CONFIGURACIÓN ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")

def load_config():
    with open(CONFIG_PATH, 'r') as f:
        data = json.load(f)
        if "comfyui_path" in data:
            data["comfyui_path"] = os.path.expandvars(data["comfyui_path"])
        return data

CONFIG = load_config()
COMFYUI_HOST = f"127.0.0.1:{CONFIG['comfyui_port']}"
SERVER_PORT = CONFIG['server_port']
WORKFLOW_PATH = os.path.join(BASE_DIR, CONFIG['workflow_file'])

# Estado Global del Motor
server_state = {
    "status": "Online",
    "comfy_backend": "Desconectado",
    "last_prompt": "Ninguno",
    "last_image_url": None,
    "last_json_response": None,
    "ip": "0.0.0.0",
    "progress": 0,
    "is_working": False,
    "bench": {"time": 0, "tps": 0, "res": "1024x1024", "size": 0}
}

def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except: return '127.0.0.1'

server_state["ip"] = get_local_ip()

def safe_urlopen(url, data=None, timeout=10, method=None):
    try:
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header('Connection', 'close') 
        with urllib.request.urlopen(req, timeout=timeout) as res:
            return res.read()
    except: return None

def get_models_info():
    is_run = safe_urlopen(f"http://{COMFYUI_HOST}/system_stats") is not None
    try:
        if os.path.exists(WORKFLOW_PATH):
            with open(WORKFLOW_PATH, 'r', encoding='utf-8') as f:
                wf = json.load(f)
            unet, clip = "N/A", "N/A"
            for node in wf.get('nodes', []):
                if node.get('type') == "UNETLoader": unet = node['widgets_values'][0]
                if node.get('type') == "CLIPLoader": clip = node['widgets_values'][0]
            return unet, clip, is_run
        return "N/A", "N/A", is_run
    except: return "Error", "Error", is_run

def get_workflow_ready(prompt_text):
    with open(WORKFLOW_PATH, 'r', encoding='utf-8') as f:
        wf = json.load(f)
    prompt_api = {}
    for node in wf['nodes']:
        nid = str(node['id'])
        ctype = node['type']
        prompt_api[nid] = {"class_type": ctype, "inputs": {}}
        if ctype == "UNETLoader":
            prompt_api[nid]["inputs"] = {"unet_name": node['widgets_values'][0], "weight_dtype": node['widgets_values'][1]}
        elif ctype == "CLIPLoader":
            prompt_api[nid]["inputs"] = {"clip_name": node['widgets_values'][0], "type": node['widgets_values'][1], "device": node['widgets_values'][2]}
        elif ctype == "VAELoader":
            prompt_api[nid]["inputs"] = {"vae_name": node['widgets_values'][0]}
        elif ctype == "EmptyLatentImage":
            prompt_api[nid]["inputs"] = {"width": node['widgets_values'][0], "height": node['widgets_values'][1], "batch_size": node['widgets_values'][2]}
        elif ctype == "CLIPTextEncode" and (nid == "5" or "5" in nid):
            prompt_api[nid]["inputs"] = {"text": prompt_text, "clip": ["2", 0]}
        elif ctype == "CLIPTextEncode" and (nid == "6" or "6" in nid):
            prompt_api[nid]["inputs"] = {"text": node['widgets_values'][0], "clip": ["2", 0]}
        elif ctype == "ModelSamplingAuraFlow":
            prompt_api[nid]["inputs"] = {"shift": node['widgets_values'][0], "model": ["1", 0]}
        elif ctype == "KSampler":
            prompt_api[nid]["inputs"] = {
                "seed": int(time.time()) % 1000000, "steps": node['widgets_values'][2],
                "cfg": node['widgets_values'][3], "sampler_name": node['widgets_values'][4],
                "scheduler": node['widgets_values'][5], "denoise": node['widgets_values'][6],
                "model": ["7", 0], "positive": ["5", 0], "negative": ["6", 0], "latent_image": ["4", 0]
            }
        elif ctype == "VAEDecode":
            prompt_api[nid]["inputs"] = {"samples": ["8", 0], "vae": ["3", 0]}
        elif ctype == "SaveImage":
            prompt_api[nid]["inputs"] = {"filename_prefix": CONFIG.get('output_prefix', 'qwen_out'), "images": ["9", 0]}
    return prompt_api

class QwenServer(BaseHTTPRequestHandler):
    def log_message(self, format, *args): return

    def do_GET(self):
        if self.path == "/api/status":
            unet, clip, is_run = get_models_info()
            server_state["unet"] = unet; server_state["clip"] = clip; server_state["comfy_backend"] = "CONECTADO" if is_run else "DESCONECTADO"
            self.send_response(200); self.send_header('Content-Type', 'application/json'); self.send_header('Connection', 'close'); self.end_headers()
            self.wfile.write(json.dumps(server_state).encode('utf-8')); return

        if self.path == "/api/stop":
            server_state["is_working"] = False; server_state["status"] = "Interrumpido"
            safe_urlopen(f"http://{COMFYUI_HOST}/interrupt", data=b"", method="POST")
            self.send_response(200); self.end_headers(); return

        # --- PROXY DE IMAGEN (SOLUCIÓN DEFINITIVA A LA VISUALIZACIÓN) ---
        if "/api/view" in self.path:
            filename = parse_qs(self.path.split('?')[1]).get('filename', [''])[0]
            if filename:
                full_path = os.path.join(CONFIG["comfyui_path"], "output", filename)
                if os.path.exists(full_path):
                    self.send_response(200); self.send_header('Content-Type', 'image/png'); self.end_headers()
                    with open(full_path, "rb") as f: self.wfile.write(f.read())
                    return
            self.send_response(404); self.end_headers(); return

        self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8'); self.end_headers()
        self.wfile.write(self.render_ui().encode('utf-8'))

    def do_POST(self):
        try:
            content_length = int(self.headers['Content-Length']); post_data = self.rfile.read(content_length).decode('utf-8')
            params = parse_qs(post_data); prompt_text = params.get("prompt", [""])[0] if self.path == "/test" else json.loads(post_data).get('prompt','')
            if not prompt_text: return
            
            server_state["is_working"] = True; server_state["progress"] = 0; server_state["last_prompt"] = prompt_text; server_state["status"] = "Generando..."
            start_t = time.time(); wf = get_workflow_ready(prompt_text)
            res = safe_urlopen(f"http://{COMFYUI_HOST}/prompt", data=json.dumps({"prompt": wf}).encode(), method="POST")
            if not res: raise Exception("Backend Down")
            pid = json.loads(res.decode())['prompt_id']; output = None
            
            for i in range(1, 200):
                if not server_state["is_working"]: break
                server_state["progress"] = min(98, i)
                hist_raw = safe_urlopen(f"http://{COMFYUI_HOST}/history/{pid}")
                if hist_raw:
                    hist = json.loads(hist_raw.decode())
                    if pid in hist:
                        server_state["progress"] = 100
                        for nid in hist[pid]['outputs']:
                            if 'images' in hist[pid]['outputs'][nid]:
                                output = hist[pid]['outputs'][nid]['images'][0]['filename']; break
                        if output: break
                time.sleep(1.0) # Polling mas rapido para captura instantanea
            
            if output:
                dur = round(time.time() - start_t, 2)
                # La URL ahora apunta a nuestro propio servidor Proxy para evitar problemas de IP/Puerto
                img_url = f"/api/view?filename={output}"
                full_path = os.path.join(CONFIG["comfyui_path"], "output", output)
                b64 = ""
                if os.path.exists(full_path):
                    with open(full_path, "rb") as f: b64 = "data:image/png;base64," + base64.b64encode(f.read()).decode()
                    kb = round(os.path.getsize(full_path)/1024, 1)
                    server_state["bench"] = {"time": dur, "tps": round((len(prompt_text.split())*1.2)/max(1, dur), 2), "res": "1024x1024", "size": kb}
                server_state["last_image_url"] = img_url
                server_state["last_json_response"] = {"status": "success", "image_url": f"http://{server_state['ip']}:{SERVER_PORT}{img_url}", "image_base64": b64, "benchmark": server_state["bench"]}
            
            server_state["is_working"] = False; self.send_response(200); self.send_header('Content-Type', 'application/json'); self.end_headers(); self.wfile.write(b'{"status":"ok"}')
        except: server_state["is_working"] = False; self.send_response(500); self.end_headers()

    def render_ui(self):
        return f"""
        <html>
        <head>
            <title>Qwen Engine Blackwell - Premium Edition</title>
            <style>
                @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;700;900&display=swap');
                :root {{ --accent: #4CAF50; --bg: #060606; --card: #111; }}
                body {{ font-family: 'Outfit', sans-serif; background: var(--bg); color: #fff; margin: 0; padding: 25px; overflow-x: hidden; }}
                .container {{ max-width: 1450px; margin: auto; display: grid; grid-template-columns: 1fr 500px; gap: 40px; }}
                .card {{ background: var(--card); border: 1px solid #222; border-radius: 35px; padding: 45px; box-shadow: 0 40px 100px rgba(0,0,0,0.8); position: relative; }}
                h1 {{ color: var(--accent); font-weight: 900; text-transform: uppercase; letter-spacing: 6px; margin: 0 0 35px 0; font-size: 2.2em; }}
                .badge {{ background: #1a1a1a; padding: 6px 18px; border-radius: 50px; font-size: 0.4em; border: 1px solid var(--accent); vertical-align: middle; }}
                .lang-switch {{ position: absolute; top: 45px; right: 45px; display: flex; gap: 10px; }}
                .l-btn {{ background: #1a1a1a; border: 1px solid #333; color: #555; padding: 10px 16px; border-radius: 14px; cursor: pointer; font-weight: 900; transition: 0.3s; }}
                .l-btn.active {{ border-color: var(--accent); color: var(--accent); box-shadow: 0 0 20px rgba(76,175,80,0.2); }}
                .grid-info {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 20px; margin-bottom: 40px; }}
                .stat-box {{ background: #0a0a0a; border: 1px solid #1a1a1a; padding: 25px; border-radius: 20px; border-top: 4px solid #222; transition: 0.3s; }}
                .stat-box:hover {{ border-top-color: var(--accent); transform: translateY(-3px); }}
                .stat-label {{ font-size: 0.7em; color: #666; text-transform: uppercase; font-weight: 800; margin-bottom: 8px; }}
                .stat-value {{ font-family: 'JetBrains Mono', monospace; font-size: 0.95em; color: #fff; }}
                .presets {{ display: flex; gap: 12px; margin-bottom: 30px; overflow-x: auto; padding-bottom: 15px; scrollbar-width: none; }}
                .p-btn {{ background: #1a1a1a; border: 1px solid #222; color: #888; padding: 12px 25px; border-radius: 40px; font-size: 0.85em; font-weight: 700; cursor: pointer; white-space: nowrap; transition: 0.3s; }}
                .p-btn:hover {{ border-color: var(--accent); color: #fff; transform: translateY(-2px); }}
                input[type="text"] {{ width: 100%; padding: 25px; background: #000; border: 1px solid #222; color: #fff; border-radius: 25px; font-size: 1.4em; margin-bottom: 20px; transition: 0.3s; }}
                input[type="text"]:focus {{ border-color: var(--accent); outline: none; }}
                .run-btn {{ width: 100%; background: linear-gradient(135deg, #4CAF50, #2E7D32); border: none; padding: 25px; color: #fff; border-radius: 25px; font-weight: 900; cursor: pointer; text-transform: uppercase; font-size: 1.2em; letter-spacing: 2px; transition: 0.4s; }}
                .run-btn:hover {{ transform: scale(1.01); box-shadow: 0 10px 30px rgba(76,175,80,0.3); }}
                .run-btn:disabled {{ background: #222; color: #444; opacity:0.5; cursor: not-allowed; }}
                .stop-btn {{ background: #d32f2f; color: #fff; border: none; padding: 25px; border-radius: 25px; font-weight: 900; width: 100%; margin-top: 15px; display: none; cursor: pointer; }}
                .prog-w {{ height: 16px; width: 100%; background: #1a1a1a; border-radius: 20px; margin-top: 40px; display: none; overflow: hidden; border: 1px solid #222; }}
                .prog-f {{ height: 100%; width: 0%; background: linear-gradient(90deg, #4CAF50, #81C784); transition: width 0.7s cubic-bezier(0.1, 0.7, 0.1, 1); }}
                .example-section {{ margin-top: 50px; background: #0a0a0a; padding: 30px; border-radius: 25px; border: 1px solid #1a1a1a; }}
                .ex-title {{ color: var(--accent); font-size: 0.8em; font-weight: 900; text-transform: uppercase; margin: 25px 0 10px 0; letter-spacing: 2px; }}
                pre {{ background: #050505; border-radius: 20px; border: 1px solid #1a1a1a; color: var(--accent); padding: 25px; font-size: 0.8em; overflow: auto; border-left: 5px solid var(--accent); }}
                .gallery-wrap {{ min-height: 400px; display: flex; flex-direction: column; align-items: center; justify-content: flex-start; }}
                #main-i {{ width: 100%; border-radius: 30px; border: 1px solid #222; box-shadow: 0 20px 60px rgba(0,0,0,0.7); display: none; margin-top: 20px; }}
                #lbl-wait {{ color: #444; text-align: center; padding-top: 150px; font-weight: 900; text-transform: uppercase; letter-spacing: 5px; font-size: 1.2em; }}
                .bench-card {{ background: #0c0c0c; padding: 35px; border-radius: 30px; border: 1px solid #1a1a1a; margin-top: 40px; display: none; border-left: 6px solid var(--accent); animation: fadeIn 0.8s; }}
                .bench-h {{ color: var(--accent); font-weight: 900; font-size: 0.9em; text-transform: uppercase; letter-spacing: 4px; margin-bottom: 25px; }}
                .b-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }}
                .b-item {{ background: rgba(255,255,255,0.03); padding: 18px; border-radius: 15px; border-top: 2px solid #333; }}
                .b-label {{ font-size: 0.65em; color: #555; text-transform: uppercase; font-weight: 900; margin-bottom: 6px; display:block; }}
                .b-value {{ font-size: 1.4em; color: #fff; font-weight: 900; font-family: 'JetBrains Mono', monospace; }}
                @keyframes fadeIn {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
            </style>
        </head>
        <body onload="init()">
            <div class="container">
                <div class="card">
                    <div class="lang-switch">
                        <button id="l-es" class="l-btn" onclick="setL('es')">ES</button>
                        <button id="l-en" class="l-btn" onclick="setL('en')">EN</button>
                    </div>
                    <h1>⚡ Qwen Engine <span class="badge" id="b-stat">...</span></h1>
                    
                    <div class="grid-info">
                        <div class="stat-box"><div class="stat-label" id="lbl-unet">MOTOR UNET (BLACKWELL)</div><div class="stat-value" id="val-unet">...</div></div>
                        <div class="stat-box"><div class="stat-label" id="lbl-clip">POTENCIA CLIP</div><div class="stat-value" id="val-clip">...</div></div>
                        <div class="stat-box"><div class="stat-label">LOCAL IP ENGINE</div><div class="stat-value">{server_state['ip']}</div></div>
                        <div class="stat-box"><div class="stat-label" id="lbl-status">CONEXIÓN</div><div class="stat-value" style="color:var(--accent)">ACTIVA</div></div>
                    </div>

                    <div class="presets">
                        <button class="p-btn" onclick="pre('Cyberpunk ritual, high contrast, neon green, digital art, 8k')">Cyber Ritual</button>
                        <button class="p-btn" onclick="pre('Cloud city, golden hour, nebula, cinematic, epic scale')">Cloud City</button>
                        <button class="p-btn" onclick="pre('Mecha samurai in rain, hyper-detailed, raytracing, 4k')">Mecha Samurai</button>
                    </div>

                    <form onsubmit="run_gen(event)">
                        <input type="text" id="p-in" placeholder="Tu visión maestra...">
                        <input type="submit" id="run-btn" class="run-btn" value="LANZAR MOTOR HÍBRIDO">
                        <button type="button" id="stop-btn" class="stop-btn" onclick="stop_gen()">STOP GENERATION</button>
                    </form>

                    <div class="prog-w" id="prog-w"><div class="prog-f" id="prog-f"></div></div>

                    <div class="example-section">
                        <div class="ex-title" id="lbl-req-t">Estructura Petición</div>
                        <pre>{{ "prompt": "..." }}</pre>
                        <div class="ex-title" id="lbl-res-t">Respuesta Completa</div>
                        <pre>{{ "status": "success", "image_url": "...", "image_base64": "data:image/png;base64,...", "benchmark": {{ "time": 56.5 }} }}</pre>
                        <div class="ex-title" id="lbl-last-t">📦 ÚLTIMA RESPUESTA</div>
                        <pre id="json-box">Waiting for image...</pre>
                    </div>
                </div>

                <div class="card">
                    <h2 style="margin-top:0;" id="lbl-gal">🖼️ Galería Blackwell</h2>
                    <div class="gallery-wrap">
                        <p id="lbl-wait">ESPERANDO SEÑAL DEL MOTOR...</p>
                        <img id="main-i" src="">
                    </div>
                    
                    <div id="bench" class="bench-card">
                        <div class="bench-h"><span id="lbl-bench">BENCHMARK STATISTICS</span> <span class="badge" style="font-size:0.7em">RTX 5080</span></div>
                        <div class="b-grid">
                            <div class="b-item"><span class="b-label" id="lbl-time">TIEMPO GENERACIÓN</span><span class="b-value" id="b-time">-</span></div>
                            <div class="b-item"><span class="b-label" id="lbl-tps">TPS (Tokens/sec)</span><span class="b-value" id="b-tps">-</span></div>
                            <div class="b-item"><span class="b-label" id="lbl-res">RESOLUCIÓN</span><span class="b-value" id="b-res">-</span></div>
                            <div class="b-item"><span class="b-label" id="lbl-size">PESO ARCHIVO</span><span class="b-value" id="b-size">-</span></div>
                        </div>
                    </div>
                </div>
            </div>
            <script>
                const dic = {{
                    es: {{ run: 'LANZAR MOTOR HÍBRIDO', working: 'PROCESANDO...', unet: 'MOTOR UNET (BLACKWELL)', clip: 'POTENCIA CLIP', gal: '🖼️ Galería Blackwell', bench: 'ESTADÍSTICAS BENCHMARK', stop: 'DETENER MOTOR', wait: 'ESPERANDO SEÑAL DEL MOTOR...', req: 'Estructura Petición', res: 'Respuesta Completa', last: '📦 ÚLTIMA RESPUESTA', status: 'CONEXIÓN', t: 'TIEMPO GENERACIÓN', tps: 'TPS (Tokens/sec)', resl: 'RESOLUCIÓN', s: 'PESO ARCHIVO' }},
                    en: {{ run: 'LAUNCH HYBRID ENGINE', working: 'CALCULATING...', unet: 'UNET ENGINE (BLACKWELL)', clip: 'CLIP POWER', gal: '🖼️ Blackwell Gallery', bench: 'BENCHMARK STATISTICS', stop: 'STOP ENGINE', wait: 'WAITING FOR SIGNAL...', req: 'Request Structure', res: 'Full Response', last: '📦 LAST RESPONSE', status: 'CONNECTION', t: 'GEN TIME', tps: 'TPS (Tokens/sec)', resl: 'RESOLUTION', s: 'FILE SIZE' }}
                }};
                function setL(l) {{ localStorage.setItem('q_lang', l); update(); }}
                function pre(v) {{ document.getElementById('p-in').value = v; }}
                function update() {{
                    const l = localStorage.getItem('q_lang') || 'es'; const t = dic[l];
                    document.getElementById('lbl-unet').innerText = t.unet; document.getElementById('lbl-clip').innerText = t.clip;
                    document.getElementById('lbl-gal').innerText = t.gal; document.getElementById('lbl-bench').innerText = t.bench;
                    document.getElementById('lbl-wait').innerText = t.wait; document.getElementById('stop-btn').innerText = t.stop;
                    document.getElementById('lbl-req-t').innerText = t.req; document.getElementById('lbl-res-t').innerText = t.res;
                    document.getElementById('lbl-last-t').innerText = t.last; document.getElementById('lbl-status').innerText = t.status;
                    document.getElementById('lbl-time').innerText = t.t; document.getElementById('lbl-tps').innerText = t.tps;
                    document.getElementById('lbl-res').innerText = t.resl; document.getElementById('lbl-size').innerText = t.s;
                    const rb = document.getElementById('run-btn'); rb.value = rb.disabled ? t.working : t.run;
                    document.getElementById('l-es').className = l === 'es' ? 'l-btn active' : 'l-btn';
                    document.getElementById('l-en').className = l === 'en' ? 'l-btn active' : 'l-btn';
                }}
                async function poll() {{
                    try {{
                        const r = await fetch('/api/status'); 
                        const d = await r.json();
                        
                        document.getElementById('b-stat').innerText = d.comfy_backend;
                        document.getElementById('val-unet').innerText = d.unet;
                        document.getElementById('val-clip').innerText = d.clip;
                        
                        if(d.last_image_url) {{
                            const img = document.getElementById('main-i');
                            if (img.getAttribute('data-last') !== d.last_image_url) {{
                                img.setAttribute('data-last', d.last_image_url);
                                img.src = d.last_image_url + '&t=' + Date.now();
                                img.style.display = 'block';
                                document.getElementById('lbl-wait').style.display = 'none';
                                document.getElementById('bench').style.display = 'block';
                                document.getElementById('b-time').innerText = d.bench.time + 's';
                                document.getElementById('b-tps').innerText = d.bench.tps;
                                document.getElementById('b-res').innerText = d.bench.res;
                                document.getElementById('b-size').innerText = d.bench.size + ' KB';
                                if(d.last_json_response) {{
                                    let dj = JSON.parse(JSON.stringify(d.last_json_response));
                                    if(dj.image_base64) dj.image_base64 = dj.image_base64.substring(0,80) + "... [INJECTED BASE64]";
                                    document.getElementById('json-box').innerText = JSON.stringify(dj, null, 2);
                                }}
                            }}
                        }}

                        const rb = document.getElementById('run-btn');
                        const sb = document.getElementById('stop-btn');
                        if(d.is_working) {{
                            rb.disabled = true; sb.style.display = 'block';
                            document.getElementById('prog-w').style.display = 'block';
                            document.getElementById('prog-f').style.width = d.progress + '%';
                        }} else {{
                            rb.disabled = false; sb.style.display = 'none';
                            document.getElementById('prog-w').style.display = 'none';
                        }}
                    }} catch(e) {{}}
                }}
                function init() {{ update(); setInterval(poll, 3000); }}
                async function run_gen(e) {{ e.preventDefault(); document.getElementById('run-btn').disabled = true; fetch('/test', {{ method:'POST', body:'prompt=' + encodeURIComponent(document.getElementById('p-in').value), headers:{{'Content-Type':'application/x-www-form-urlencoded'}} }}); }}
                async function stop_gen() {{ fetch('/api/stop'); }}
            </script>
        </body>
        </html>
        """

def run_server():
    print(f"\n{C_BOLD}{C_GREEN}================================================={C_RESET}")
    print(f"{C_BOLD}{C_CYAN}    QWEN ENGINE BLACKWELL - SUPREME EDITION    {C_RESET}")
    print(f"{C_BOLD}{C_GREEN}================================================={C_RESET}")
    print(f"{C_YELLOW}🚀 DASHBOARD:{C_RESET} {C_BOLD}http://localhost:{SERVER_PORT}{C_RESET}")
    print(f"{C_YELLOW}📡 NETWORK:  {C_RESET} {C_BOLD}{C_MAGENTA}http://{server_state['ip']}:{SERVER_PORT}{C_RESET}")
    print(f"{C_GREEN}================================================={C_RESET}\n")
    HTTPServer(('', SERVER_PORT), QwenServer).serve_forever()

if __name__ == "__main__":
    run_server()
