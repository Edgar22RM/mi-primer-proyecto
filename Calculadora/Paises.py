import tkinter as tk
from tkinter import ttk
import json
import threading
import urllib.error
import urllib.request

API_URL = "https://restcountries.com/v3.1/all?fields=name"
PAISES = []
PAISES_CARGADOS = False


def escribir_salida(texto):
    salida.configure(state="normal")
    salida.delete("1.0", tk.END)
    salida.insert(tk.END, texto)
    salida.configure(state="disabled")


def cargar_paises_desde_api():
    req = urllib.request.Request(API_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=12) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    nombres = []
    for item in data:
        nombre_obj = item.get("name", {})
        comun = nombre_obj.get("common")
        if isinstance(comun, str) and comun.strip():
            nombres.append(comun.strip())

    return sorted(set(nombres), key=lambda x: x.lower())


def cargar_paises_async():
    global PAISES, PAISES_CARGADOS
    try:
        paises = cargar_paises_desde_api()
        PAISES = paises
        PAISES_CARGADOS = True
        root.after(0, lambda: estado_var.set(f"Paises cargados: {len(PAISES)}"))
    except urllib.error.URLError:
        root.after(0, lambda: estado_var.set("Sin conexion a la API"))
    except Exception:
        root.after(0, lambda: estado_var.set("Error al cargar paises"))


def asegurar_carga():
    if PAISES_CARGADOS:
        return True
    estado_var.set("Cargando paises desde API...")
    hilo = threading.Thread(target=cargar_paises_async, daemon=True)
    hilo.start()
    return False


def buscar_paises():
    if not PAISES_CARGADOS and not asegurar_carga():
        escribir_salida("Espera un momento y vuelve a presionar Buscar.\n")
        return

    palabra = entrada_palabra.get().strip().upper()
    if not palabra:
        escribir_salida("Escribe una palabra.\n")
        return

    letras = [c for c in palabra if c.isalpha()]
    if not letras:
        escribir_salida("La entrada no contiene letras.\n")
        return

    salida.configure(state="normal")
    salida.delete("1.0", tk.END)

    for letra in letras:
        encontrados = sorted([p for p in PAISES if p.upper().startswith(letra)])
        salida.insert(tk.END, f"Letra '{letra}':\n")
        if encontrados:
            for pais in encontrados:
                salida.insert(tk.END, f"  - {pais}\n")
        else:
            salida.insert(tk.END, "  - No hay paises en la lista con esa letra.\n")
        salida.insert(tk.END, "\n")

    salida.configure(state="disabled")


root = tk.Tk()
root.title("Buscador de paises por letras")
root.geometry("560x420")

frame = ttk.Frame(root, padding=12)
frame.pack(fill="both", expand=True)

ttk.Label(frame, text="Escribe una palabra:").pack(anchor="w")
entrada_palabra = ttk.Entry(frame, width=40)
entrada_palabra.pack(fill="x", pady=(4, 8))
entrada_palabra.focus()

ttk.Button(frame, text="Buscar paises", command=buscar_paises).pack(anchor="w", pady=(0, 10))

estado_var = tk.StringVar(value="Presiona Buscar para cargar paises desde API")
ttk.Label(frame, textvariable=estado_var).pack(anchor="w", pady=(0, 10))

salida = tk.Text(frame, height=18, wrap="word")
salida.pack(fill="both", expand=True)
salida.configure(state="disabled")

root.mainloop()
