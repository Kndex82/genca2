import json, time, asyncio
from playwright.async_api import Page, Response
import capsolver

# ==================== CONFIGURACIÓN GLOBAL ====================
capsolver.api_key = "CAP-9232146BA6FB0350B9DF681BC115D1CFBA94FB026888C6FD36D8CEB084237B95"  # <--- Cambia por tu key


async def solve_amazon_awf_grid_captcha(page:Page) -> bool:
    """
    Resuelve el captcha Amazon AWF Grid (AwswafClassification / GRID_V2_LEVEL_1)
    Requerimiento único: una instancia de Page de Playwright ya en la página del challenge.
    """
    print("[+] Iniciando resolución del captcha Amazon AWF Grid...")

    # ------------------- 1. Capturar respuesta /problem -------------------
    problem_response: Response | None = None
    def handle_response(response: Response):
        nonlocal problem_response
        if "/problem" in response.url or "problem?" in response.url:
            problem_response = response
            print(f"✅ Capturada petición")

    page.on("response", handle_response)

    # Forzar detección (en caso de que ya esté cargado o necesite recarga)
    await page.wait_for_load_state("networkidle", timeout=15000)
    await asyncio.sleep(3)

    if not problem_response:
        print("❌ No detectado automáticamente → recargando página")
        await page.reload(wait_until="networkidle")
        await asyncio.sleep(8)

    if not problem_response:
        raise Exception("No se pudo capturar la respuesta /problem en la red")

    # ------------------- 2. Extraer target e images (ya en base64) -------------------
    data = (await problem_response.json())["assets"]
    print(f"Respuesta capturada: {json.dumps(data)[:100]}...")
    target_raw = data["target"]        # ej: '["curtain"]'
    images_raw = data["images"]        # ej: '["/9j/4AAQSkZJRgABA...", ...]'

    target_list = json.loads(target_raw)
    target = target_list[0].lower()    # "curtain", "bicycle", etc.
    question = f"aws:grid:{target}"    # Configuracion creada por capsolver

    image_b64_list = json.loads(images_raw)  # lista de strings base64 puro

    # ------------------- 3. Resolver con CapSolver -------------------
    print("⚙️ Enviando tarea a CapSolver (AwsWafClassification)...")
    task = {
        "type": "AwsWafClassification",
        "websiteURL": page.url,
        "question": question,
        "images": image_b64_list
    }

    # Ejecutar capsolver.solve() en executor para no bloquear el event loop
    loop = asyncio.get_event_loop()
    solution = await loop.run_in_executor(None, capsolver.solve, task)

    if "objects" not in solution:
        raise Exception(f"Error al resolver con CapSolver: {solution}")

    selected_indices = solution["objects"]

    # ------------------- 4. Hacer clicks en las imágenes -------------------
    print("⚙️ Seleccionando imágenes en el grid...")
    canvas = page.locator("canvas").first # Son clickleables en el canva
    box = await canvas.bounding_box()
    if box["width"] != 324 or box["height"] != 324:
        print(f"❌ Advertencia: dimensiones del canvas inusuales: {box}, ajustando.....")
    canvas_width = box["width"]
    canvas_height = box["height"]
    title_size = 105.3333  # tamaño del título encima del canvas
    offset_x = (canvas_width -3 *title_size)/2
    offset_y = (canvas_height-3*title_size)/2

    def get_title_center(index):
        row = index//3
        col = index % 3
        center_x = offset_x+col*title_size+title_size/2
        center_y = offset_y+row*title_size+title_size/2
        return center_x, center_y

    for idx in selected_indices:
        cx,cy = get_title_center(idx)
        await canvas.click(position={"x":cx, "y":cy}, force=True, delay=300)
        await asyncio.sleep(0.8)  # clicks naturales
    print("✅ Todos los clicks realizados.")
    # ------------------- 5. Esperar token y enviar form -------------------
    print("[+] Esperando que Amazon genere el sessionToken...")
    await page.click("#amzn-btn-verify-internal")
    # Esperar redirección final
    await page.wait_for_load_state("networkidle", timeout=30000)

    return True


# ==================== EJEMPLO DE USO ====================
async def main():
    from playwright.async_api import async_playwright

    START_URL = "https://www.amazon.com/ap/register"  # o signin, o la que te dé el challenge

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)  # Cambia a True en producción
        context = await browser.new_context(
            viewport={"width": 1280, "height": 900},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36"
        )
        page = await context.new_page()

        print("[+] Navegando para activar el challenge...")
        await page.goto(START_URL, wait_until="networkidle")
        await asyncio.sleep(6)

        # Aquí llamamos a la función mágica
        await solve_amazon_awf_grid_captcha(page)

        await asyncio.sleep(15)  # Ver el resultado final
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())