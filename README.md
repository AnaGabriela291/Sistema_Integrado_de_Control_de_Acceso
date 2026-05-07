# SICAA — Sistema Integrado de Control de Acceso
**UNEFA · Núcleo Caracas · Lobby Principal**

Aplicación de escritorio para registro de entrada/salida en el lobby
principal de una institución universitaria con componente cívico-militar.

## Estructura recomendada

```
sicaa/
├── main_window.py        # Vista principal — lobby (CustomTkinter)
├── models.py             # Entidades SQLAlchemy
├── controllers.py        # Lógica de negocio + reglas
├── seed.py               # (opcional) datos de prueba
├── views/
│   ├── personas.py       # CRUD personal
│   ├── vehiculos.py      # CRUD vehicular
│   ├── visitantes.py     # Registro de visitantes
│   ├── reportes.py       # Filtros + export CSV
│   └── dashboard.py      # KPIs + heatmap
├── utils/
│   ├── auth.py           # Hash/verify con bcrypt o passlib
│   └── exports.py        # CSV / xlsx
├── assets/
│   └── icon.ico
└── sicaa.db              # Base de datos SQLite (gitignored)
```

## Dependencias

```
pip install customtkinter sqlalchemy passlib[bcrypt] openpyxl
```

## Arranque

```
python main_window.py
```

## Reglas de negocio implementadas

- **Doble entrada bloqueada** — `controllers.registrar_acceso()`
  consulta el último movimiento del día y rechaza dos *Entradas*
  consecutivas o una *Salida* sin *Entrada* previa.
- **Visitante con motivo + departamento** — al registrar la entrada
  de un `TipoPersona.VISITANTE` se exige `motivo_visita` y
  `departamento_visita`, y se persiste en la tabla `visitantes`.
- **Vehículo opcional** — si se pasa una `placa` que no existe se
  crea un registro mínimo enlazado al propietario.
- **Dispositivos electrónicos** — se enlazan al `RegistroAcceso` por
  `registro_id` (un registro puede traer N dispositivos).

## Modelado

| Entidad           | Clave        | Notas                                    |
|-------------------|--------------|------------------------------------------|
| `Persona`         | `cedula`     | Tipo enum: Adm/Doc/Est/Mil/Vis           |
| `Vehiculo`        | `placa`      | FK opcional → Persona                    |
| `RegistroAcceso`  | `id` autoinc | FK Persona + FK opcional Vehiculo        |
| `Visitante`       | `id` autoinc | Datos extra puntuales por visita         |
| `Dispositivo`     | `id` autoinc | FK Registro · electrónicos del visitante |
| `Operador`        | `usuario`    | Login del lobby (hash con passlib)       |

## Exportación

`controllers.exportar_csv(registros, "auditoria.csv")` produce
UTF-8 con BOM (Excel-friendly).
