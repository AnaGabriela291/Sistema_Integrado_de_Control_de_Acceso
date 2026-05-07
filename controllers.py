# controllers.py
# Lógica de negocio del SICAA. Funciones puras que reciben una sesión
# SQLAlchemy y devuelven resultados/excepciones tipadas.
#
# Reglas implementadas:
#   - No permitir doble Entrada sin Salida intermedia (y viceversa).
#   - Visitante requiere motivo + departamento.
#   - Vehículo opcional; si se pasa placa, se enlaza al registro.

from __future__ import annotations
from datetime import datetime, date, timedelta
from typing import Optional, Sequence
from sqlalchemy import select, and_, desc
from sqlalchemy.orm import Session

from models import (
    Persona, Vehiculo, RegistroAcceso, Visitante, Dispositivo,
    TipoPersona, TipoMovimiento,
)


# ─── Excepciones de dominio ─────────────────────────────────────
class AccesoError(Exception):
    """Error genérico de la lógica de acceso."""


class DobleEntradaError(AccesoError):
    """La persona ya tiene una Entrada activa sin Salida previa."""


class SinEntradaPreviaError(AccesoError):
    """Se intenta registrar Salida sin haber registrado Entrada antes."""


class PersonaNoRegistradaError(AccesoError):
    """No existe la cédula en el sistema."""


class DatosVisitanteFaltantesError(AccesoError):
    """Visitante sin motivo o departamento."""


# ─── CRUD de personas y vehículos ───────────────────────────────
def listar_personas(session: Session, tipo: Optional[TipoPersona] = None,
                    busqueda: str = "") -> Sequence[Persona]:
    stmt = select(Persona)
    if tipo:
        stmt = stmt.where(Persona.tipo == tipo)
    if busqueda:
        like = f"%{busqueda.lower()}%"
        stmt = stmt.where(
            (Persona.cedula.ilike(like)) |
            (Persona.nombre.ilike(like))  |
            (Persona.apellido.ilike(like))
        )
    return session.scalars(stmt.order_by(Persona.apellido)).all()


def buscar_persona(session: Session, cedula: str) -> Optional[Persona]:
    return session.get(Persona, cedula)


def crear_persona(session: Session, **datos) -> Persona:
    p = Persona(**datos)
    session.add(p); session.commit()
    return p


def actualizar_persona(session: Session, cedula: str, **cambios) -> Persona:
    p = session.get(Persona, cedula)
    if not p:
        raise PersonaNoRegistradaError(cedula)
    for k, v in cambios.items():
        setattr(p, k, v)
    session.commit()
    return p


def eliminar_persona(session: Session, cedula: str) -> None:
    p = session.get(Persona, cedula)
    if p:
        session.delete(p); session.commit()


# ─── Núcleo: registrar entrada/salida ───────────────────────────
def ultimo_movimiento_hoy(session: Session, cedula: str) -> Optional[RegistroAcceso]:
    inicio = datetime.combine(date.today(), datetime.min.time())
    stmt = (select(RegistroAcceso)
            .where(and_(RegistroAcceso.cedula == cedula,
                        RegistroAcceso.fecha_hora >= inicio))
            .order_by(desc(RegistroAcceso.fecha_hora))
            .limit(1))
    return session.scalars(stmt).first()


def registrar_acceso(
    session: Session,
    cedula: str,
    tipo: TipoMovimiento,
    *,
    placa: Optional[str] = None,
    operador: Optional[str] = None,
    observacion: Optional[str] = None,
    motivo_visita: Optional[str] = None,      # solo Visitante
    departamento_visita: Optional[str] = None,
    dispositivos: Optional[list[dict]] = None,
) -> RegistroAcceso:
    """Crea un nuevo registro aplicando todas las reglas de negocio."""

    persona = session.get(Persona, cedula)
    if not persona:
        raise PersonaNoRegistradaError(
            f"La cédula {cedula} no está registrada en el sistema."
        )

    # Visitante necesita motivo + departamento
    if persona.tipo == TipoPersona.VISITANTE and tipo == TipoMovimiento.ENTRADA:
        if not (motivo_visita and departamento_visita):
            raise DatosVisitanteFaltantesError(
                "Los visitantes requieren motivo y departamento de la visita."
            )
        session.add(Visitante(
            cedula=cedula,
            motivo=motivo_visita,
            departamento=departamento_visita,
        ))

    # Validar coherencia con el último movimiento del día
    ultimo = ultimo_movimiento_hoy(session, cedula)
    if ultimo:
        if ultimo.tipo == TipoMovimiento.ENTRADA and tipo == TipoMovimiento.ENTRADA:
            raise DobleEntradaError(
                f"{persona.nombre} {persona.apellido} ya tiene una Entrada "
                f"activa hoy (#{ultimo.id} a las {ultimo.fecha_hora:%H:%M})."
            )
        if ultimo.tipo == TipoMovimiento.SALIDA and tipo == TipoMovimiento.SALIDA:
            raise SinEntradaPreviaError(
                "No puede registrarse Salida sin una Entrada previa."
            )
    else:
        # Sin movimiento previo en el día
        if tipo == TipoMovimiento.SALIDA:
            raise SinEntradaPreviaError(
                "No hay registro de Entrada hoy; no puede salir."
            )

    # Validar / asegurar vehículo
    if placa:
        veh = session.get(Vehiculo, placa)
        if not veh:
            # Auto-crear un registro mínimo si la placa no existe
            veh = Vehiculo(placa=placa, marca="—", modelo="—",
                           propietario_id=cedula)
            session.add(veh)

    registro = RegistroAcceso(
        cedula=cedula,
        placa=placa,
        tipo=tipo,
        operador=operador,
        observacion=observacion,
        fecha_hora=datetime.now(),
    )
    session.add(registro)
    session.flush()  # obtener id

    # Dispositivos electrónicos asociados
    if dispositivos:
        for d in dispositivos:
            session.add(Dispositivo(registro_id=registro.id, **d))

    session.commit()
    return registro


# ─── Reportes ───────────────────────────────────────────────────
def reporte_accesos(
    session: Session,
    desde: Optional[datetime] = None,
    hasta: Optional[datetime] = None,
    tipo_persona: Optional[TipoPersona] = None,
    movimiento: Optional[TipoMovimiento] = None,
    con_vehiculo: Optional[bool] = None,
) -> Sequence[RegistroAcceso]:
    stmt = select(RegistroAcceso).join(Persona)
    conds = []
    if desde:        conds.append(RegistroAcceso.fecha_hora >= desde)
    if hasta:        conds.append(RegistroAcceso.fecha_hora <= hasta)
    if tipo_persona: conds.append(Persona.tipo == tipo_persona)
    if movimiento:   conds.append(RegistroAcceso.tipo == movimiento)
    if con_vehiculo is True:  conds.append(RegistroAcceso.placa.isnot(None))
    if con_vehiculo is False: conds.append(RegistroAcceso.placa.is_(None))

    if conds:
        stmt = stmt.where(and_(*conds))
    stmt = stmt.order_by(desc(RegistroAcceso.fecha_hora))
    return session.scalars(stmt).all()


def exportar_csv(registros: Sequence[RegistroAcceso], ruta: str) -> int:
    """Exporta a CSV (UTF-8 BOM para Excel-friendly). Retorna nro. filas."""
    import csv
    with open(ruta, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["ID", "Fecha", "Hora", "Cédula", "Nombre", "Tipo Persona",
                    "Movimiento", "Placa", "Operador", "Observación"])
        for r in registros:
            p = r.persona
            w.writerow([
                r.id,
                r.fecha_hora.strftime("%Y-%m-%d"),
                r.fecha_hora.strftime("%H:%M:%S"),
                r.cedula,
                f"{p.nombre} {p.apellido}",
                p.tipo.value,
                r.tipo.value,
                r.placa or "",
                r.operador or "",
                r.observacion or "",
            ])
    return len(registros)
