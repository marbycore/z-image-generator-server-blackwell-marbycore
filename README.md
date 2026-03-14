# Qwen Engine Blackwell - Modular Edition 🚀
**Lead Developer: Marbycore**

[English](#english) | [Español](#español)

---

## English

Modular API and Dashboard optimized for **NVIDIA RTX 5080 (Blackwell)** using the **Qwen Hybrid (Z-Image)** engine.

### 📦 Contents
- `server.py`: High-performance API server and visual Dashboard.
- `workflow.json`: ComfyUI workflow template optimized for FP8/Blackwell.
- `config.json`: Path and port configuration.
- `launcher.bat`: Automatic launcher for Windows.
- `launcher.sh`: Automatic launcher for Linux/macOS.

### 🛠️ Installation & Usage
#### Windows:
1. Run `launcher.bat`.
2. If the ComfyUI path is not detected, it will ask you for it.
   - **Pro Tip**: Shift + Right Click your ComfyUI folder -> "Copy as path", then paste it into the console.
3. The script will automatically update `config.json` for you.

#### Linux / macOS:
1. Grant execution permissions: `chmod +x launcher.sh`
2. Run it: `./launcher.sh`
3. If it doesn't detect ComfyUI, enter the path (you can drag and drop the folder into the terminal).

### 🔧 Blackwell Optimizations Included
- **UNET**: Native FP8 (e4m3fn).
- **CLIP**: Native FP8 (e4m3fn) via `lumina2`.
- **VAE**: BF16 to prevent artifacts.
- **Performance**: ~56s per image (1024x1024, 25 steps) on RTX 5080.

### 📡 API Usage
Send a **POST** request to `http://YOUR_IP:5050/prompt` with the following JSON:
```json
{
  "prompt": "an astronaut riding a unicorn on mars"
}
```

---

## Español

API y Dashboard modular optimizados para **NVIDIA RTX 5080 (Blackwell)** usando el motor **Qwen Hybrid (Z-Image)**.

### 📦 Contenido
- `server.py`: Servidor API de alto rendimiento y Dashboard visual.
- `workflow.json`: Plantilla de flujo ComfyUI optimizada para FP8/Blackwell.
- `config.json`: Configuración de rutas y puertos.
- `launcher.bat`: Lanzador automático para Windows.
- `launcher.sh`: Lanzador automático para Linux/macOS.

### 🛠️ Instalación y Uso
#### En Windows:
1. Ejecuta `launcher.bat`.
2. Si no detecta la ruta de ComfyUI, te la pedirá automáticamente.
   - **Truco Pro**: Shift + Clic Derecho en tu carpeta ComfyUI -> "Copiar como ruta", y pégalo en la consola.
3. El script actualizará el `config.json` por ti de forma permanente.

#### En Linux / macOS:
1. Dale permisos de ejecución: `chmod +x launcher.sh`
2. Ejecútalo: `./launcher.sh`
3. Si no detecta ComfyUI, introduce la ruta (puedes arrastrar la carpeta a la terminal).

### 🔧 Optimizaciones Blackwell Incluidas
- **UNET**: FP8 (e4m3fn) nativo.
- **CLIP**: FP8 (e4m3fn) nativo vía `lumina2`.
- **VAE**: BF16 para evitar artefactos.
- **Rendimiento**: ~56s por imagen (1024x1024, 25 pasos) en RTX 5080.

### 📡 Uso de la API
Envía un **POST** a `http://TU_IP:5050/prompt` con el siguiente JSON:
```json
{
  "prompt": "un astronauta montando un unicornio en marte"
}
```
Recibirás un JSON con la `image_url` directa.

---

## Technical Overview: High-Performance ComfyUI-to-OpenClaw Bridge

### System Architecture
This server acts as a high-throughput middleware designed to bridge ComfyUI with OpenClaw, enabling local image generation as a seamless "Skill." It is specifically optimized for the NVIDIA RTX 50-Series (Blackwell) architecture, leveraging the latest advancements in precision and memory management to achieve maximum inference speed on Windows 11.

### Core Specifications & Optimizations
*   **Model Architecture**: Utilizes the Z-Image ecosystem, a specialized fine-tune of Lumina2, running on a Flow-based diffusion backbone.
*   **Precision & Quantization**:
    *   **UNET/Diffusion**: Operates in CUDA FP8 (e4m3fn) to exploit Blackwell's native hardware acceleration for 8-bit floating point operations.
    *   **Text Encoder**: Powered by Qwen 3.4B, loaded in FP8 for rapid prompt processing without sacrificing semantic depth.
    *   **VAE/Output**: Fixed at BF16 (BFloat16) to ensure high-fidelity color reconstruction and prevent banding or artifacts.
*   **Hardware Acceleration**: Full utilization of Tensor Cores for mixed-precision matrix multiplication and Dynamic VRAM staging to manage the 14GB+ model footprint efficiently within the 16GB VRAM limit of the RTX 5080.
*   **API Efficiency**:
    *   Generates and encodes images directly into Base64 strings for immediate transport.
    *   Implements a Pro-Stability Communication Layer that uses a 3-second polling interval and `Connection: close` headers to prevent socket saturation (WinError 10054) during 100% GPU utilization.

### Use Case: OpenClaw Skill
The server is designed as a plug-and-play endpoint for OpenClaw. It listens for generation requests and returns a structured JSON payload containing the Base64 image and performance benchmarks. This allows any LLM integrated with OpenClaw to trigger high-end, local image generation through a simple API call to the ComfyUI backend.

### Key Performance Highlights
*   **Target Hardware**: NVIDIA GeForce RTX 5080 (Laptop/Desktop).
*   **Inference Speed**: ~2.05s/it at 1024x1024 resolution.
*   **Stack**: Python 3.13 + PyTorch 2.12 (Dev) + CUDA 13.0.
