#!/usr/bin/env python3
"""Inventario de productos artesanales de piel de Anaype.

Cada producto tiene un código único (clave primaria) y existencias. La pantalla
permite agregar productos y eliminar los seleccionados; no incluye préstamos,
devoluciones ni administración de personas.
"""

import math
import sqlite3
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk


APP_DIR = Path(__file__).resolve().parent
DB_PATH = APP_DIR / "inventario_anaype.db"
CATEGORIAS = ("Huaraches", "Cinturones", "Sombreros", "Bolsas", "Otros")


class InventarioDB:
    def __init__(self, ruta):
        self.conn = sqlite3.connect(ruta)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS productos (
                codigo TEXT PRIMARY KEY NOT NULL,
                nombre TEXT NOT NULL,
                categoria TEXT NOT NULL,
                talla TEXT NOT NULL DEFAULT '',
                color TEXT NOT NULL DEFAULT '',
                cantidad INTEGER NOT NULL CHECK (cantidad >= 0),
                precio REAL NOT NULL CHECK (precio >= 0),
                descripcion TEXT NOT NULL DEFAULT '',
                ubicacion TEXT NOT NULL DEFAULT '',
                fecha_alta TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_productos_nombre ON productos(nombre)"
        )
        self.conn.commit()

    def listar(self, filtro=""):
        if filtro:
            patron = f"%{filtro}%"
            return self.conn.execute(
                """SELECT codigo, nombre, categoria, talla, color, cantidad, precio
                   FROM productos
                   WHERE codigo LIKE ? OR nombre LIKE ? OR categoria LIKE ?
                         OR talla LIKE ? OR color LIKE ?
                   ORDER BY categoria COLLATE NOCASE, nombre COLLATE NOCASE, codigo""",
                (patron,) * 5,
            ).fetchall()
        return self.conn.execute(
            """SELECT codigo, nombre, categoria, talla, color, cantidad, precio
               FROM productos
               ORDER BY categoria COLLATE NOCASE, nombre COLLATE NOCASE, codigo"""
        ).fetchall()

    def agregar(self, datos):
        self.conn.execute(
            """INSERT INTO productos
               (codigo, nombre, categoria, talla, color, cantidad, precio,
                descripcion, ubicacion)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            datos,
        )
        self.conn.commit()

    def eliminar(self, codigo):
        self.conn.execute("DELETE FROM productos WHERE codigo = ?", (codigo,))
        self.conn.commit()

    def cerrar(self):
        self.conn.close()


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.db = InventarioDB(DB_PATH)
        self.title("Inventario Anaype")
        self.geometry("1120x690")
        self.minsize(900, 570)
        self.configure(padx=16, pady=12)
        self._crear_interfaz()
        self.actualizar_lista()
        self.protocol("WM_DELETE_WINDOW", self.cerrar)

    def _crear_interfaz(self):
        ttk.Label(self, text="ANAYPE", font=("Segoe UI", 20, "bold")).pack(anchor="w")
        ttk.Label(
            self, text="Inventario de artesanías de piel", font=("Segoe UI", 11)
        ).pack(anchor="w", pady=(0, 12))

        cuerpo = ttk.Frame(self)
        cuerpo.pack(fill="both", expand=True)
        cuerpo.columnconfigure(1, weight=1)
        cuerpo.rowconfigure(0, weight=1)

        formulario = ttk.LabelFrame(cuerpo, text="Agregar producto", padding=12)
        formulario.grid(row=0, column=0, sticky="ns", padx=(0, 14))
        listado = ttk.LabelFrame(cuerpo, text="Productos registrados", padding=12)
        listado.grid(row=0, column=1, sticky="nsew")
        listado.columnconfigure(0, weight=1)
        listado.rowconfigure(1, weight=1)

        self.campos = {}
        definiciones = (
            ("Código *", "codigo"),
            ("Nombre *", "nombre"),
            ("Categoría *", "categoria"),
            ("Talla / tamaño", "talla"),
            ("Color", "color"),
            ("Existencias *", "cantidad"),
            ("Precio (MXN) *", "precio"),
            ("Ubicación", "ubicacion"),
            ("Descripción", "descripcion"),
        )
        for fila, (etiqueta, clave) in enumerate(definiciones):
            ttk.Label(formulario, text=etiqueta).grid(
                row=fila, column=0, sticky="w", pady=4, padx=(0, 10)
            )
            if clave == "categoria":
                entrada = ttk.Combobox(
                    formulario, values=CATEGORIAS, state="readonly", width=24
                )
                entrada.set(CATEGORIAS[0])
            else:
                entrada = ttk.Entry(formulario, width=27)
                if clave == "cantidad":
                    entrada.insert(0, "1")
                elif clave == "precio":
                    entrada.insert(0, "0")
            entrada.grid(row=fila, column=1, sticky="ew", pady=4)
            self.campos[clave] = entrada

        ttk.Label(
            formulario,
            text="Ejemplo de código: AN-HUA-0001\nCada código identifica un producto único.",
            foreground="#555555",
        ).grid(row=len(definiciones), column=0, columnspan=2, sticky="w", pady=(8, 4))
        botones = ttk.Frame(formulario)
        botones.grid(row=len(definiciones) + 1, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        ttk.Button(botones, text="Agregar producto", command=self.agregar).pack(
            side="left", fill="x", expand=True
        )
        ttk.Button(botones, text="Limpiar", command=self.limpiar).pack(side="left", padx=(8, 0))

        barra = ttk.Frame(listado)
        barra.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        barra.columnconfigure(1, weight=1)
        ttk.Label(barra, text="Buscar:").grid(row=0, column=0, padx=(0, 8))
        self.busqueda = tk.StringVar()
        self.busqueda.trace_add("write", lambda *_: self.actualizar_lista())
        ttk.Entry(barra, textvariable=self.busqueda).grid(row=0, column=1, sticky="ew")

        columnas = ("codigo", "nombre", "categoria", "talla", "color", "cantidad", "precio")
        self.tabla = ttk.Treeview(listado, columns=columnas, show="headings", selectmode="browse")
        encabezados = {
            "codigo": ("Código", 125), "nombre": ("Producto", 190),
            "categoria": ("Categoría", 105), "talla": ("Talla", 80),
            "color": ("Color", 85), "cantidad": ("Existencias", 85),
            "precio": ("Precio", 90),
        }
        for clave, (titulo, ancho) in encabezados.items():
            self.tabla.heading(clave, text=titulo)
            self.tabla.column(clave, width=ancho, minwidth=60, anchor="w")
        self.tabla.column("cantidad", anchor="center", width=85)
        self.tabla.column("precio", anchor="e", width=90)
        scroll = ttk.Scrollbar(listado, orient="vertical", command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=scroll.set)
        self.tabla.grid(row=1, column=0, sticky="nsew")
        scroll.grid(row=1, column=1, sticky="ns")

        pie = ttk.Frame(listado)
        pie.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        self.estado = ttk.Label(pie, text="")
        self.estado.pack(side="left", fill="x", expand=True)
        ttk.Button(pie, text="Eliminar producto seleccionado", command=self.eliminar).pack(side="right")

    def actualizar_lista(self):
        for elemento in self.tabla.get_children():
            self.tabla.delete(elemento)
        filas = self.db.listar(self.busqueda.get().strip())
        for fila in filas:
            self.tabla.insert(
                "", "end", iid=fila["codigo"],
                values=(fila["codigo"], fila["nombre"], fila["categoria"],
                        fila["talla"], fila["color"], fila["cantidad"],
                        f"$ {fila['precio']:,.2f}"),
            )
        self.estado.config(text=f"{len(filas)} producto(s) mostrado(s)")

    def agregar(self):
        v = {clave: campo.get().strip() for clave, campo in self.campos.items()}
        codigo = v["codigo"].upper()
        nombre = v["nombre"]
        if not codigo or not nombre or not v["categoria"]:
            return messagebox.showwarning("Datos requeridos", "Complete código, nombre y categoría.", parent=self)
        try:
            cantidad = int(v["cantidad"])
            precio = float(v["precio"].replace(",", "."))
            if cantidad < 1 or not math.isfinite(precio) or precio < 0:
                raise ValueError
        except ValueError:
            return messagebox.showwarning(
                "Dato inválido", "Existencias debe ser un entero mayor que cero y el precio un número no negativo.", parent=self
            )
        datos = (codigo, nombre, v["categoria"], v["talla"], v["color"],
                 cantidad, precio, v["descripcion"], v["ubicacion"])
        try:
            self.db.agregar(datos)
        except sqlite3.IntegrityError:
            return messagebox.showerror(
                "Código duplicado", f"Ya existe un producto con el código {codigo}.", parent=self
            )
        self.limpiar()
        self.busqueda.set("")
        self.actualizar_lista()
        self.estado.config(text=f"Producto agregado: {codigo}")

    def limpiar(self):
        for clave, campo in self.campos.items():
            if clave == "categoria":
                campo.set(CATEGORIAS[0])
            else:
                campo.delete(0, "end")
        self.campos["cantidad"].insert(0, "1")
        self.campos["precio"].insert(0, "0")
        self.campos["codigo"].focus_set()

    def eliminar(self):
        seleccion = self.tabla.selection()
        if not seleccion:
            return messagebox.showinfo("Eliminar producto", "Seleccione un producto de la lista.", parent=self)
        codigo = seleccion[0]
        nombre = self.tabla.item(codigo, "values")[1]
        if messagebox.askyesno(
            "Confirmar eliminación", f"¿Eliminar {nombre} ({codigo}) del inventario?", parent=self
        ):
            self.db.eliminar(codigo)
            self.actualizar_lista()
            self.estado.config(text=f"Producto eliminado: {codigo}")

    def cerrar(self):
        self.db.cerrar()
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
