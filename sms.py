import requests, time, sys

API_KEY = "9E1eXvvHIYz6ou7MlhehcNIDcN3gWjcl" # Introduce tu key de smspool

# Parámetros
SERVICE_ID = "39"          # Servicio 39 (Amazon / AWS)
COUNTRY_ID = "2"           # 53  = Mexico +52 / En este caso +2 UK
MAX_PRICE = "0.15"         # Precio máximo 0.15
BASE_URL = "https://api.smspool.net/purchase/sms"

def ordenar_numero():
    params = {
        "key": API_KEY,
        "country": COUNTRY_ID,
        "service": SERVICE_ID,
        "pool": "default",
        "max_price": MAX_PRICE
    }
    
    response = requests.get(BASE_URL, params=params)
    data = response.json()
    if data.get("success") == 1:
        order_id = data.get("order_id")  # o data.get("orderid")
        if not order_id:
            print("Error: No se recibió order_id.")
            sys.exit(1)
        phone_number = data.get("number")
        print(f"¡Número ordenado exitosamente!")
        print(f"Número: {phone_number}")
        return order_id, phone_number
    else:
        error_msg = data.get("message", "Error desconocido")
        print(f"Error al ordenar el número: {error_msg}")
        sys.exit(1)

def chequear_sms(order_id):
    active_url = "https://api.smspool.net/request/active"
    
    params = {
        "key": API_KEY
    }
    
    response = requests.get(active_url, params=params)
    resp_data = response.json()
    ### La respuesta es directamente una lista de órdenes activas
    orders = resp_data if isinstance(resp_data, list) else []
    
    if not orders:
        print("No hay órdenes activas (posible timeout o todas completadas).")
        return "NO_SMS"
    
    for order in orders:
        # El ID de la orden se llama "order_code" en esta respuesta
        if order.get("order_code") == order_id:
            full_code = order.get("full_code", "").strip()
            code = order.get("code", "0")
            
            if full_code and full_code != "":
                print(f"¡Código recibido!: {full_code}")
                return full_code
            elif code != "0":
                print(f"¡Código recibido!: {code}")
                return code
            else:
                time_left = order.get("time_left", "desconocido")
                print(f"Aún no ha llegado el SMS... (tiempo restante: {time_left} segundos)")
                return None
    
    # Si llegamos aquí, la orden ya no está en activas
    print("Orden no encontrada en activas (probablemente expiró sin recibir SMS).")
    return "NO_SMS"

def cancel_num(order_id):
    r=requests.post("https://api.smspool.net/sms/cancel", data={"key":API_KEY,"orderid": order_id})
    if "success" in r.text or "refunded" in r.text:
        return True
    else:
        return False

def main():
    print("Ordenando número MX del servicio 39 (máx. 0.15)...")
    order_id, phone = ordenar_numero()
    
    print("\nEsperando el código SMS... (chequeando cada 5 segundos)")
    while True:
        resultado = chequear_sms(order_id)
        if resultado and resultado != "NO_SMS":
            print(f"\nCódigo final: {resultado}")
            break
        elif resultado == "NO_SMS":
            break
        
        time.sleep(5)

if __name__ == "__main__":
    main()