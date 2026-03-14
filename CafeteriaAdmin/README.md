# Sistema de Administracion de Cafeteria

## Funcionalidades
- Gestion de mesas y comensales.
- Captura de pedidos por mesa.
- Cobro de pedidos con metodo de pago.
- Control de inventario con alerta visual de stock bajo.
- Analisis grafico de consumo, ingresos y tiempo de estancia.

## Requisitos
- Python 3.10+

## Instalacion
```powershell
cd C:\Users\edgar\OneDrive\Documentos\Python\CafeteriaAdmin
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Ejecucion
```powershell
python cafeteria_app.py
```

## Notas
- La base de datos `cafeteria.db` se crea automaticamente en la misma carpeta.
- Se cargan 10 mesas y productos de ejemplo en el primer inicio.
