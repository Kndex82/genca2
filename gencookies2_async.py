from playwright.async_api import async_playwright
from faker import Faker
from gentools import sms
import asyncio, math, random, os, json, re, sys, traceback
from gentools.asolver import solve_amazon_awf_grid_captcha

# ========================================================
# CONFIGURACIONES GENERALES
# ========================================================
fake =Faker('es_MX')
url_main = "https://www.amazon.com.mx/ap/register?openid.pape.max_auth_age=0&openid.return_to=https%3A%2F%2Fwww.amazon.com.mx%2F%3F_encoding%3DUTF8%26adgrpid%3D1162184210354151%26hvadid%3D72636757761235%26hvbmt%3Dbe%26hvdev%3Dc%26hvlocint%3D%26hvlocphy%3D212756%26hvnetw%3Do%26hvqmt%3De%26hvtargid%3Dkwd-72636864738113%253Aloc-119%26hydadcr%3D325_1014998412%26mcid%3D%26ref%3Dpd_sl_6cm4lvc4om_e%26tag%3Dmsndeskabkmx-20%26ref_%3Dnav_newcust&openid.identity=http%3A%2F%2Fspecs.openid.net%2Fauth%2F2.0%2Fidentifier_select&openid.assoc_handle=mxflex&openid.mode=checkid_setup&openid.claimed_id=http%3A%2F%2Fspecs.openid.net%2Fauth%2F2.0%2Fidentifier_select&openid.ns=http%3A%2F%2Fspecs.openid.net%2Fauth%2F2.0"
url_addressv= "https://www.amazon.com.mx/a/addresses?ref_=ya_d_c_addr"
USER_DATA = {
    "name": fake.name(),
    "calle": "Calle Bucareli 134, Colonia Centro",
    "cp": "20020",
    "dpto": "Dpto 1",
    "telefono": "5541627384"
    }
async def mange(page, num1, name1, numbr1, password):
    print("\n[+] Iniciando manejo post-registro...")

    try:
        await page.wait_for_load_state("networkidle", timeout=25000)
        await asyncio.sleep(3)
    except:
        print("[!] Timeout networkidle, seguimos adelante...")

    max_intentos = 3
    for intento in range(1, max_intentos + 1):
        print(f"\n--- Intento {intento}/{max_intentos} ---")

        # 1. CAPTCHA AWF
        captcha_container = await page.query_selector("#cvf-aamation-container")
        if captcha_container and await captcha_container.is_visible():
            print("[!] Captcha AWF detectado → resolviendo...")
            try:
                # SOLUCIÓN: función asincrónica, usar await
                if await solve_amazon_awf_grid_captcha(page):
                    print("✓ Captcha resuelto con éxito")
                    await page.wait_for_load_state("networkidle", timeout=30000)
                    await asyncio.sleep(4)
                else:
                    raise Exception("solve_amazon_awf_grid_captcha devolvió False")
            except Exception as e:
                print(f"✗ Fallo al resolver captcha: {e}")
                if intento == max_intentos:
                    print("✗ Se agotaron los intentos con captcha")
                    return False, "🍪 Cookies no obtenidas, intenta de nuevo."
                print("[!] Recargando para reintentar...")
                await page.reload(wait_until="networkidle")
                await asyncio.sleep(6)
                continue

        # 2. FORMULARIO OTP
        if (await page.locator("#verification-code-form").count()) > 0:
            print("[+] OTP requerido → esperando SMS...")

            codigo = await esperar_y_obtener_sms(num1[0], max_espera=2400, intervalo=6)
            if not codigo:
                print("✗ SMS no llegó a tiempo")
                return False, "🍪 Cookies no obtenidas, intenta de nuevo."

            print(f"✓ Código recibido: {codigo}")

            if await otp_l(page, codigo):
                print("✓ OTP enviado correctamente")
                await page.wait_for_load_state("networkidle", timeout=200000)
                await asyncio.sleep(2)
                await page.reload()
                print(f"✓ ¡Cuenta creada!: {name1} | +{numbr1}:{password}")
                try:
                    await goto_address(page)
                    print("✓ Avanzando a dirección")
                    await asyncio.sleep(2)
                    cookiss = await fcookies(page, f"{name1} | +{numbr1} | {password}")
                    print("✓ Cookies guardadas")
                except Exception as e:
                    print(f"[!] Error guardando cookies: {e}")
                    await page.reload()

                return True,cookiss
            else:
                print("✗ Fallo al enviar OTP")
                return False, "🍪 Cookies no obtenidas, intenta de nuevo."

        error_box = page.locator("#auth-error-message-box")
        if (await error_box.count()) > 0 and (await error_box.is_visible()):
            error_text = (await error_box.inner_text()).strip()
            print(f"✗ Amazon mostró error bloqueante:")
            print(f"    Mensaje: {error_text[:200]}")
            # sms.cancel_num es sincrónica (del módulo gentools.sms)
            # SOLUCIÓN: mantener sin await, ya que la función es sincrónica
            cscs = sms.cancel_num(num1[0])
            if cscs:
                print(f"[+] Sms cancelado de forma correcta.")
            else:
                print("[+] Error cancelando, realiza refound desde tu pagina.")
            # Posibles mensajes comunes:
            # "There was a problem"
            # "Important Message!"
            # "We can't create your account right now"
            # "Try again later"
            return False, "🍪 Cookies no obtenidas, intenta de nuevo."  # No reintentamos más → cuenta/número/proxi quemado

        # 5. ESTADO DESCONOCIDO → recargar y reintentar
        print("[?] Estado no reconocido (ni captcha, ni OTP, ni error claro) → recargando...")
        await page.reload(wait_until="networkidle")
        await asyncio.sleep(8)

    print("✗ Fallo definitivo tras agotar todos los intentos")
    return False, "🍪 Cookies no obtenidas, intenta de nuevo."


# SMS rápido y confiable
async def esperar_y_obtener_sms(numero, max_espera=240, intervalo=6):
    print(f"[+] Esperando SMS para {numero} (máx {max_espera}s)...")
    inicio = asyncio.get_event_loop().time()
    while asyncio.get_event_loop().time() - inicio < max_espera:
        # sms.chequear_sms es sincrónica (del módulo gentools.sms)
        # SOLUCIÓN: mantener sin await, ya que la función es sincrónica
        codigo = sms.chequear_sms(numero)
        if codigo and codigo != "NO_SMS":
            return codigo.strip()
        await asyncio.sleep(intervalo)
    print("[!] Timeout: SMS no recibido")
    return None

async def fcookies(page, accs):
    cookis = await page.context.cookies()
    cookie_header = "; ".join(f"{c['name']}={c['value']}" for c in cookis) # Formatear cookies a data=value
    return f"🍪 {accs}\n{cookie_header}"

async def otp_l(page, codes):
    await human_fill(page, '#cvf-input-code', codes)
    await human_click(page, '#cvf-submit-otp-button') ## Test1, no el especifico
    await page.wait_for_load_state("networkidle")
    return True

async def goto_address(page):
    await page.goto(url_addressv)
    await page.click('#ya-myab-address-add-link')
    # await human_fill(page, '#address-ui-widgets-enterAddressFullName', USER_DATA["name"]) -> El nombre ya se encuentra guardado en la cuenta.
    await human_fill(page, '#address-ui-widgets-enterAddressLine1', USER_DATA["calle"])
    await human_fill(page, '#address-ui-widgets-enterAddressPostalCode', USER_DATA["cp"])
    await asyncio.sleep(1)
    await human_click(page, "input[name='address-ui-widgets-enterAddressPostalCode-submit']")
    await page.click('input[name="address-ui-widgets-use-as-my-default"]')
    await human_click(page, "input[aria-labelledby='address-ui-widgets-form-submit-button-announce']")
    await page.wait_for_load_state('networkidle')
    if "yaab-enterAddressSucceed" in page.url:
        print("¡Dirección agregada con éxito!")
        await page.goto("https://www.amazon.com.mx/cpe/yourpayments/wallet?ref_=ya_d_c_pmt_mpo")
    else:
        print("No se pudo agregar la dirección, guardando cookies.")
        await page.goto("https://www.amazon.com.mx/cpe/yourpayments/wallet?ref_=ya_d_c_pmt_mpo")

## Función helper para evitar llamadas con locators repetidos
async def human_fill(page, selector, text):
    locator = page.locator(selector) # Usa el selector que se proporciona en la llamassa
    await locator.click() # Hace click para llenar el campo
    await asyncio.sleep(random.uniform(0.2, 0.6)) # Pausas cortas por interacción
    await human_type(locator, text) # Usa human_type para escribir los campos con los delays

async def human_select(page, selector, value):
    dropdown = page.locator(selector)
    await dropdown.click()  # abrir el menú
    await asyncio.sleep(random.uniform(0.2, 0.6))
    await page.select_option(selector, "text=Crear tu cuenta de Amazon")

# Función de llenado humano con delays
async def human_delay(min_delay=0.5, max_delay=2.0):
    await asyncio.sleep(random.uniform(min_delay, max_delay))

async def human_type(locator, text):
    for char in text:
        await locator.type(char)

        delay = random.uniform(0.08, 0.25)
        if random.random() < 0.08:
            delay += random.uniform(0.3, 0.7)

        await asyncio.sleep(delay)

async def human_click(page, selector):
    locator = page.locator(selector)
    await locator.hover()
    await asyncio.sleep(random.uniform(0.2, 0.6))
    await locator.click()

### Funciones de creación de datos user
def gen_password():
    special_chars = "!@#$%^:,.<>?"
    password = fake.password(length=12, special_chars=True, digits=True, upper_case=True, lower_case=True)
    if not any(char in special_chars for char in password):
        password += special_chars[0]
    return password

async def main():
    async with async_playwright() as p:
        # User-Agents reales de FIREFOX (no Chrome)
        user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:122.0) Gecko/20100101 Firefox/122.0",
            "Mozilla/5.0 (X11; Linux x86_64; rv:123.0) Gecko/20100101 Firefox/123.0",
        ]
        
        # Viewports variados como humanos reales
        viewports = [
            {"width": 1920, "height": 1080},
            {"width": 1366, "height": 768},
            {"width": 1440, "height": 900},
        ]

        browser = await p.firefox.launch(
            headless=False, 
            args=[
                "--no-sandbox", 
                "--disable-blink-features=AutomationControlled",
                "--disable-infobars",
                "--start-maximized",
                "--disable-extensions",
                "--disable-plugins",
            ]
        )
        
        user_agent = random.choice(user_agents)
        viewport = random.choice(viewports)
        
        # HEALTH manual para evitar detecciones
        context = await browser.new_context(
            user_agent=user_agent,
            viewport=viewport,
            locale="es-MX",
            timezone_id="America/Mexico_City",
            extra_http_headers={
                "Accept-Language": "es-MX,es;q=0.9",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                "Accept-Encoding": "gzip, deflate",
                "DNT": "1",
                "Connection": "keep-alive",
                "Upgrade-Insecure-Requests": "1",
                "Sec-Fetch-Dest": "document",
                "Sec-Fetch-Mode": "navigate",
                "Sec-Fetch-Site": "none",
                "Sec-Fetch-User": "?1",
                "Cache-Control": "max-age=0",
            },
            ignore_https_errors=True
        )
        page = await context.new_page()
        await context.add_init_script("""
            // Ocultar webdriver
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });
            
            // Ocultar automation
            delete navigator.proto.webdriver;
            
            Object.defineProperty(navigator, 'plugins', {
                get: () => [
                    {
                        0: {type: "application/x-google-chrome-pdf", suffixes: "pdf", description: "Portable Document Format"},
                        description: "Portable Document Format",
                        filename: "internal-pdf-viewer",
                        length: 1,
                        name: "Chrome PDF Plugin"
                    }
                ]
            });
            
            Object.defineProperty(navigator, 'languages', {
                get: () => ['en-US', 'en']
            });
            
            // Simular comportamiento de usuario real
            window.chrome = {
                runtime: {},
                loadTimes: function() {},
                csi: function() {},
                app: {}
            };
            
            // Modificar permisos
            const originalQuery = window.navigator.permissions.query;
            window.navigator.permissions.query = (parameters) => (
                parameters.name === 'notifications' ?
                    Promise.resolve({ state: Notification.permission }) :
                    originalQuery(parameters)
            );
            
            // Agregar eventos de mouse para tracking
            window.mouseX = 0;
            window.mouseY = 0;
            document.addEventListener('mousemove', (e) => {
                window.mouseX = e.clientX;
                window.mouseY = e.clientY;
            });
        """)
        await page.goto(url_main)
        await human_delay()
        password = gen_password()
        # SOLUCIÓN: mantener sin await, ya que la función es sincrónica
        num1= sms.ordenar_numero();numbr1=num1[1]
        name1=f"{fake.first_name()} {fake.last_name()}".replace(".","")
        await human_fill(page, '#ap_customer_name', name1)
        await human_fill(page, '#ap_email', f"+{numbr1}")
        await human_fill(page, '#ap_password', password)
        await human_fill(page, '#ap_password_check', password)
        await human_click(page, '#continue')
        await page.wait_for_load_state("networkidle")
        exito_acc, cookiss = await mange(page, num1, name1,numbr1, password)
        try:
            if exito_acc:
                print(f"[+] Cuenta creada de forma correcta!!")
                return cookiss
            else:
                print("Error, intenta de nuevo....")
                await browser.close()
                await asyncio.sleep(5)
                return None
        except Exception as e:
            tb=sys.exc_info()[2];linea=tb.tb_lineno
            print(f"Error {e} en la linea {linea}, cerrando....")
            await asyncio.sleep(3)
            sys.exit()

# Ejecutar con asyncio
def chk():
    result  = asyncio.run(main())
    print(result)


chk()