# main_window.py
# Vista principal del lobby — CustomTkinter
# Diseño operativo oscuro/alto-contraste para uso en lobby principal.
# Para correr:
#     pip install customtkinter sqlalchemy
#     python main_window.py
#
# Esta ventana implementa el módulo de Registro Rápido.
# Las pantallas secundarias (CRUD personas, CRUD vehículos, reportes,
# dashboard, visitantes) se invocan desde el menú lateral; este archivo
# muestra la integración mínima funcional del lobby como ejemplo.

from __future__ import annotations
import customtkinter as ctk
from datetime import datetime
from tkinter import messagebox

from models import make_engine, make_session, TipoMovimiento, TipoPersona
import controllers as ctrl

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")

ACCENT = "#d4b96a"
OK     = "#4ade80"
ERR    = "#f87171"
MIL    = "#6b8e5a"
BG_1   = "#10141b"
BG_2   = "#161b24"


class LobbyApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("SICAA · Lobby — UNEFA Núcleo Caracas")
        self.geometry("1280x780")
        self.configure(fg_color="#0a0d12")

        # DB
        self.engine = make_engine("sicaa.db")
        SessionFactory = make_session(self.engine)
        self.session = SessionFactory()
        self.operador = "Sgto. 1ro. Caraballo"

        self._build_layout()
        self._tick_clock()
        self.bind("<Return>", lambda e: self.on_registrar_sugerido())
        self.bind("<Escape>", lambda e: self._reset_form())

    # ── Layout ────────────────────────────────────────────────
    def _build_layout(self):
        # Sidebar
        side = ctk.CTkFrame(self, width=240, fg_color=BG_1, corner_radius=0)
        side.grid(row=0, column=0, rowspan=2, sticky="ns")
        side.grid_propagate(False)

        ctk.CTkLabel(side, text="SICAA",
                     font=("Helvetica", 22, "bold"),
                     text_color=ACCENT).pack(pady=(20, 0))
        ctk.CTkLabel(side, text="Control de Acceso · UNEFA",
                     font=("Helvetica", 10),
                     text_color="#8b95a3").pack(pady=(0, 20))

        for label in ["▶  Lobby", "◉  Personas", "◇  Vehículos",
                      "◈  Visitantes", "≡  Reportes", "▦  Dashboard"]:
            btn = ctk.CTkButton(side, text=label, anchor="w",
                                fg_color="transparent",
                                hover_color=BG_2,
                                text_color="#c5ccd6",
                                font=("Helvetica", 13))
            btn.pack(fill="x", padx=12, pady=2)

        # Top bar
        top = ctk.CTkFrame(self, height=60, fg_color=BG_1, corner_radius=0)
        top.grid(row=0, column=1, sticky="ew")
        top.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(top, text="Lobby — Registro de Acceso",
                     font=("Helvetica", 18, "bold")).grid(row=0, column=0,
                                                          padx=20, pady=12,
                                                          sticky="w")
        self.clock_lbl = ctk.CTkLabel(top, text="--:--:--",
                                       font=("JetBrains Mono", 18, "bold"),
                                       text_color=ACCENT)
        self.clock_lbl.grid(row=0, column=1, padx=20)

        # Main content
        main = ctk.CTkFrame(self, fg_color="transparent")
        main.grid(row=1, column=1, sticky="nsew")
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(0, weight=1)

        # Card de identificación
        card = ctk.CTkFrame(main, fg_color=BG_1, corner_radius=14)
        card.grid(row=0, column=0, padx=24, pady=24, sticky="nsew")
        card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(card, text="Identificación",
                     font=("Helvetica", 16, "bold")).grid(row=0, column=0,
                                                          pady=(20, 0), padx=24,
                                                          sticky="w")
        ctk.CTkLabel(card, text="Ingrese la cédula del personal o visitante",
                     text_color="#8b95a3").grid(row=1, column=0, padx=24,
                                                 sticky="w")

        # Cedula input
        self.cedula_var = ctk.StringVar()
        self.cedula_entry = ctk.CTkEntry(
            card, textvariable=self.cedula_var,
            placeholder_text="V-00.000.000",
            font=("JetBrains Mono", 22), height=64,
            fg_color="#0a0d12", border_color="#1c2330",
        )
        self.cedula_entry.grid(row=2, column=0, padx=24, pady=20, sticky="ew")
        self.cedula_var.trace_add("write", lambda *_: self._on_cedula_change())
        self.cedula_entry.focus_set()

        # Persona panel
        self.persona_frame = ctk.CTkFrame(card, fg_color=BG_2, height=140)
        self.persona_frame.grid(row=3, column=0, padx=24, pady=10, sticky="ew")
        self.persona_frame.grid_propagate(False)
        self.persona_lbl = ctk.CTkLabel(
            self.persona_frame, text="Esperando identificación…",
            text_color="#5a6473", font=("Helvetica", 14))
        self.persona_lbl.pack(expand=True)

        # Vehiculo / dispositivo
        opts = ctk.CTkFrame(card, fg_color="transparent")
        opts.grid(row=4, column=0, padx=24, pady=8, sticky="ew")
        opts.grid_columnconfigure((0, 1), weight=1)

        self.veh_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(opts, text="Ingresa con vehículo",
                        variable=self.veh_var,
                        command=self._toggle_placa).grid(row=0, column=0,
                                                         sticky="w")
        self.placa_entry = ctk.CTkEntry(opts, placeholder_text="Placa",
                                        font=("JetBrains Mono", 13))
        # not gridded yet — appears on toggle

        self.dev_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(opts, text="Ingresa con dispositivo",
                        variable=self.dev_var).grid(row=1, column=0,
                                                    sticky="w", pady=(8, 0))

        # Botones de acción
        actions = ctk.CTkFrame(card, fg_color="transparent")
        actions.grid(row=5, column=0, padx=24, pady=20, sticky="ew")
        actions.grid_columnconfigure((0, 1), weight=1)

        self.btn_entrada = ctk.CTkButton(
            actions, text="↓ ENTRADA", height=72,
            font=("Helvetica", 18, "bold"),
            fg_color=OK, hover_color="#3aa566", text_color="#062a13",
            command=lambda: self._registrar(TipoMovimiento.ENTRADA))
        self.btn_entrada.grid(row=0, column=0, padx=(0, 8), sticky="ew")

        self.btn_salida = ctk.CTkButton(
            actions, text="↑ SALIDA", height=72,
            font=("Helvetica", 18, "bold"),
            fg_color=ERR, hover_color="#d04545", text_color="#fff",
            command=lambda: self._registrar(TipoMovimiento.SALIDA))
        self.btn_salida.grid(row=0, column=1, padx=(8, 0), sticky="ew")

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._set_buttons_enabled(False)

    # ── Reloj ─────────────────────────────────────────────────
    def _tick_clock(self):
        self.clock_lbl.configure(text=datetime.now().strftime("%H:%M:%S"))
        self.after(1000, self._tick_clock)

    # ── Acciones ──────────────────────────────────────────────
    def _toggle_placa(self):
        if self.veh_var.get():
            self.placa_entry.grid(row=0, column=1, sticky="ew", padx=(8, 0))
        else:
            self.placa_entry.grid_forget()

    def _on_cedula_change(self):
        ced = self.cedula_var.get().strip()
        persona = ctrl.buscar_persona(self.session, ced) if ced else None

        if persona:
            self._render_persona(persona)
            self._set_buttons_enabled(True)
            self._sugerir(persona)
        else:
            self.persona_lbl.configure(
                text="Sin coincidencias" if ced else "Esperando identificación…",
                text_color="#5a6473")
            self._set_buttons_enabled(False)

    def _render_persona(self, p):
        line1 = f"{p.nombre} {p.apellido}"
        if p.tipo == TipoPersona.MILITAR and p.rango:
            line1 = f"{p.rango}  {line1}"
        line2 = (p.unidad or p.departamento or p.carrera or "")
        last = ctrl.ultimo_movimiento_hoy(self.session, p.cedula)
        line3 = (f"Último: {last.tipo.value} a las "
                 f"{last.fecha_hora:%H:%M}" if last else "Sin movimientos hoy")

        self.persona_lbl.configure(
            text=f"{line1}\n{line2}\n\n{line3}",
            text_color="#e9edf2",
            font=("Helvetica", 14, "bold"),
            justify="left",
        )

    def _sugerir(self, p):
        last = ctrl.ultimo_movimiento_hoy(self.session, p.cedula)
        # destaca el botón sugerido con un borde
        if not last or last.tipo == TipoMovimiento.SALIDA:
            self.btn_entrada.configure(border_width=3, border_color=ACCENT)
            self.btn_salida.configure(border_width=0)
        else:
            self.btn_salida.configure(border_width=3, border_color=ACCENT)
            self.btn_entrada.configure(border_width=0)

    def _set_buttons_enabled(self, enabled: bool):
        state = "normal" if enabled else "disabled"
        self.btn_entrada.configure(state=state)
        self.btn_salida.configure(state=state)

    def on_registrar_sugerido(self):
        ced = self.cedula_var.get().strip()
        if not ced: return
        persona = ctrl.buscar_persona(self.session, ced)
        if not persona: return
        last = ctrl.ultimo_movimiento_hoy(self.session, ced)
        tipo = TipoMovimiento.ENTRADA if (not last or last.tipo == TipoMovimiento.SALIDA) \
               else TipoMovimiento.SALIDA
        self._registrar(tipo)

    def _registrar(self, tipo: TipoMovimiento):
        ced = self.cedula_var.get().strip()
        placa = self.placa_entry.get().strip().upper() if self.veh_var.get() else None
        try:
            r = ctrl.registrar_acceso(
                self.session, ced, tipo,
                placa=placa, operador=self.operador,
            )
            messagebox.showinfo(
                "Registro confirmado",
                f"{tipo.value} registrada para {r.persona.nombre} "
                f"{r.persona.apellido} a las {r.fecha_hora:%H:%M:%S}"
                + (f"\nVehículo: {placa}" if placa else "")
            )
            self._reset_form()
        except ctrl.AccesoError as e:
            messagebox.showerror("No se pudo registrar", str(e))

    def _reset_form(self):
        self.cedula_var.set("")
        self.veh_var.set(False)
        self.placa_entry.grid_forget()
        self.placa_entry.delete(0, "end")
        self.dev_var.set(False)
        self.cedula_entry.focus_set()


if __name__ == "__main__":
    app = LobbyApp()
    app.mainloop()
