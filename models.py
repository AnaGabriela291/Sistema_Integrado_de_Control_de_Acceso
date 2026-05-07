# models.py
# SICAA — Sistema Integrado de Control de Acceso · UNEFA Núcleo Caracas
# Modelos de base de datos (SQLAlchemy ORM)
#
# Estructura:
#   Persona ───< Vehiculo
#         └────< RegistroAcceso >──── Vehiculo (opcional)
#         └────< Visitante (datos extra de visitas)
#         └────< Dispositivo (laptops/tablets que entran)

from __future__ import annotations
from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, DateTime, Boolean, ForeignKey, Enum, Text,
    create_engine,
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker
import enum

Base = declarative_base()


class TipoPersona(enum.Enum):
    ADMINISTRATIVO = "Administrativo"
    DOCENTE        = "Docente"
    ESTUDIANTE     = "Estudiante"
    MILITAR        = "Militar"
    VISITANTE      = "Visitante"


class TipoMovimiento(enum.Enum):
    ENTRADA = "Entrada"
    SALIDA  = "Salida"


# ─────────────────────────────────────────────────────────────────
class Persona(Base):
    __tablename__ = "personas"

    cedula      = Column(String(20), primary_key=True)   # ej. "V-12.345.678"
    nombre      = Column(String(80), nullable=False)
    apellido    = Column(String(80), nullable=False)
    tipo        = Column(Enum(TipoPersona), nullable=False)

    # Campos opcionales según tipo
    departamento = Column(String(120))   # Administrativo / Docente
    carrera      = Column(String(120))   # Estudiante
    semestre     = Column(String(8))     # Estudiante
    rango        = Column(String(40))    # Militar
    unidad       = Column(String(120))   # Militar
    telefono     = Column(String(40))
    activo       = Column(Boolean, default=True)
    creado       = Column(DateTime, default=datetime.utcnow)

    vehiculos = relationship("Vehiculo", back_populates="propietario",
                             cascade="all, delete-orphan")
    accesos   = relationship("RegistroAcceso", back_populates="persona",
                             cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Persona {self.cedula} {self.nombre} {self.apellido}>"


class Vehiculo(Base):
    __tablename__ = "vehiculos"

    placa         = Column(String(10), primary_key=True)
    marca         = Column(String(60), nullable=False)
    modelo        = Column(String(60), nullable=False)
    color         = Column(String(30))
    anio          = Column(Integer)
    propietario_id = Column(String(20),
                            ForeignKey("personas.cedula", ondelete="SET NULL"))
    creado        = Column(DateTime, default=datetime.utcnow)

    propietario = relationship("Persona", back_populates="vehiculos")
    accesos     = relationship("RegistroAcceso", back_populates="vehiculo")

    def __repr__(self):
        return f"<Vehiculo {self.placa} {self.marca} {self.modelo}>"


class RegistroAcceso(Base):
    __tablename__ = "registros_acceso"

    id          = Column(Integer, primary_key=True, autoincrement=True)
    cedula      = Column(String(20), ForeignKey("personas.cedula"), nullable=False)
    placa       = Column(String(10), ForeignKey("vehiculos.placa"), nullable=True)
    tipo        = Column(Enum(TipoMovimiento), nullable=False)
    fecha_hora  = Column(DateTime, default=datetime.utcnow, nullable=False)
    operador    = Column(String(80))                # nombre del operador del lobby
    observacion = Column(Text)

    persona  = relationship("Persona",  back_populates="accesos")
    vehiculo = relationship("Vehiculo", back_populates="accesos")

    def __repr__(self):
        return (f"<Registro #{self.id} {self.cedula} {self.tipo.value}"
                f" @ {self.fecha_hora:%Y-%m-%d %H:%M}>")


class Visitante(Base):
    """Datos adicionales que sólo aplican a una visita puntual."""
    __tablename__ = "visitantes"

    id            = Column(Integer, primary_key=True, autoincrement=True)
    cedula        = Column(String(20), ForeignKey("personas.cedula"), nullable=False)
    motivo        = Column(String(255), nullable=False)
    departamento  = Column(String(120), nullable=False)
    contacto      = Column(String(60))
    fecha_visita  = Column(DateTime, default=datetime.utcnow)


class Dispositivo(Base):
    """Equipos electrónicos asociados a un acceso (laptops, etc.)."""
    __tablename__ = "dispositivos"

    id              = Column(Integer, primary_key=True, autoincrement=True)
    registro_id     = Column(Integer, ForeignKey("registros_acceso.id"))
    tipo            = Column(String(40))   # Laptop, Tablet, Cámara…
    marca           = Column(String(80))
    modelo          = Column(String(80))
    serial          = Column(String(80))


class Operador(Base):
    """Usuarios autorizados a operar el sistema."""
    __tablename__ = "operadores"

    usuario      = Column(String(40), primary_key=True)
    nombre       = Column(String(120), nullable=False)
    rol          = Column(String(40), default="operador")  # operador / supervisor / admin
    password_hash = Column(String(120), nullable=False)
    activo       = Column(Boolean, default=True)


# ─────────────────────────────────────────────────────────────────
# Conexión / fábrica de sesiones
def make_engine(db_path: str = "sicaa.db"):
    engine = create_engine(f"sqlite:///{db_path}", echo=False, future=True)
    Base.metadata.create_all(engine)
    return engine


def make_session(engine):
    return sessionmaker(bind=engine, expire_on_commit=False, future=True)
