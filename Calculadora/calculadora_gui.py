import tkinter as tk


def agregar_texto(texto):
    pantalla_var.set(pantalla_var.get() + texto)


def limpiar():
    pantalla_var.set("")


def borrar_ultimo():
    pantalla_var.set(pantalla_var.get()[:-1])


def calcular_resultado():
    expresion = pantalla_var.get().strip()
    if not expresion:
        return

    try:
        # eval se usa solo con entrada generada por botones controlados.
        resultado = eval(expresion)
        pantalla_var.set(f"{resultado:g}")
    except ZeroDivisionError:
        pantalla_var.set("Error: /0")
    except Exception:
        pantalla_var.set("Error")


def manejar_teclado(event):
    tecla = event.keysym
    char = event.char

    if char in "0123456789+-*/.":
        agregar_texto(char)
        return "break"

    if char == ",":
        agregar_texto(".")
        return "break"

    if char == "=" or tecla in ("Return", "KP_Enter"):
        calcular_resultado()
        return "break"

    if tecla == "BackSpace":
        borrar_ultimo()
        return "break"

    if tecla in ("Escape", "Delete"):
        limpiar()
        return "break"

    # Teclado numerico (numpad)
    if tecla.startswith("KP_"):
        ultimo = tecla[-1]
        if ultimo.isdigit():
            agregar_texto(ultimo)
            return "break"
        if tecla == "KP_Decimal":
            agregar_texto(".")
            return "break"
        if tecla == "KP_Add":
            agregar_texto("+")
            return "break"
        if tecla == "KP_Subtract":
            agregar_texto("-")
            return "break"
        if tecla == "KP_Multiply":
            agregar_texto("*")
            return "break"
        if tecla == "KP_Divide":
            agregar_texto("/")
            return "break"


ventana = tk.Tk()
ventana.title("Calculadora de Edgar")
ventana.resizable(False, False)
ventana.configure(bg="#f3f4f6")

pantalla_var = tk.StringVar()
pantalla = tk.Entry(
    ventana,
    textvariable=pantalla_var,
    justify="right",
    font=("Segoe UI", 18),
    state="readonly",
    readonlybackground="white",
    width=16,
)
pantalla.grid(row=0, column=0, columnspan=4, padx=10, pady=10)

botones = [
    ("7", 2, 0), ("8", 2, 1), ("9", 2, 2), ("/", 2, 3),
    ("4", 3, 0), ("5", 3, 1), ("6", 3, 2), ("*", 3, 3),
    ("1", 4, 0), ("2", 4, 1), ("3", 4, 2), ("-", 4, 3),
    ("0", 5, 0), (".", 5, 1), ("=", 5, 2), ("+", 5, 3),
]

for texto, fila, columna in botones:
    bg = "#e5e7eb"
    fg = "#111827"
    active_bg = "#d1d5db"

    if texto == "=":
        comando = calcular_resultado
        bg = "#2563eb"
        fg = "white"
        active_bg = "#1d4ed8"
    else:
        comando = lambda t=texto: agregar_texto(t)
        if texto in "+-*/":
            bg = "#f59e0b"
            fg = "white"
            active_bg = "#d97706"

    tk.Button(
        ventana,
        text=texto,
        width=6,
        height=2,
        font=("Segoe UI", 12),
        command=comando,
        bg=bg,
        fg=fg,
        activebackground=active_bg,
        activeforeground=fg,
        bd=0,
    ).grid(row=fila, column=columna, padx=4, pady=4)

tk.Button(
    ventana,
    text="C",
    width=6,
    height=2,
    font=("Segoe UI", 12),
    command=limpiar,
    bg="#dc2626",
    fg="white",
    activebackground="#b91c1c",
    activeforeground="white",
    bd=0,
).grid(row=1, column=0, columnspan=2, padx=4, pady=(0, 8), sticky="we")

tk.Button(
    ventana,
    text="<-",
    width=6,
    height=2,
    font=("Segoe UI", 12),
    command=borrar_ultimo,
    bg="#0f766e",
    fg="white",
    activebackground="#115e59",
    activeforeground="white",
    bd=0,
).grid(row=1, column=2, columnspan=2, padx=4, pady=(0, 8), sticky="we")

ventana.bind("<Key>", manejar_teclado)
ventana.focus_set()

ventana.mainloop()
