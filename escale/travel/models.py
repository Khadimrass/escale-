"""Schémas d'entrée/sortie de l'API."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field, field_validator

from ..langue import t

DOCUMENT_TAGS = {
    "schengen_visa": "Visa Schengen valide",
    "schengen_residence": "Titre de séjour d'un pays Schengen",
    "eu_residence": "Titre de séjour d'un pays UE/EEE",
    "eu_family": "Membre de famille d'un citoyen UE/EEE/suisse",
    "us_visa": "Visa américain valide",
    "us_residence": "Carte verte (résidence États-Unis)",
    "ca_visa": "Visa canadien valide",
    "ca_residence": "Résidence permanente au Canada",
    "jp_visa": "Visa japonais valide",
    "jp_residence": "Titre de séjour japonais",
    "uk_visa": "Visa britannique valide",
    "uk_residence": "Titre de séjour britannique (BRP / eVisa)",
    "au_visa": "Visa australien valide",
    "nz_visa": "Visa néo-zélandais valide",
}

DOCUMENT_TAGS_EN = {
    "schengen_visa": "Valid Schengen visa",
    "schengen_residence": "Residence permit from a Schengen country",
    "eu_residence": "Residence permit from an EU/EEA country",
    "eu_family": "Family member of an EU/EEA/Swiss citizen",
    "us_visa": "Valid US visa",
    "us_residence": "Green card (US residence)",
    "ca_visa": "Valid Canadian visa",
    "ca_residence": "Permanent residence in Canada",
    "jp_visa": "Valid Japanese visa",
    "jp_residence": "Japanese residence permit",
    "uk_visa": "Valid UK visa",
    "uk_residence": "UK residence permit (BRP / eVisa)",
    "au_visa": "Valid Australian visa",
    "nz_visa": "Valid New Zealand visa",
}


class Status(StrEnum):
    ok = "ok"
    info = "info"
    action = "action"
    check = "check"
    likely = "likely"
    required = "required"
    blocked = "blocked"


STATUS_RANK = {s: i for i, s in enumerate(Status)}

STATUS_LABEL = {
    Status.ok: "OK",
    Status.info: "Info",
    Status.action: "À faire avant le départ",
    Status.check: "À vérifier",
    Status.likely: "Probablement requis",
    Status.required: "Visa requis",
    Status.blocked: "Bloquant",
}

STATUS_LABEL_EN = {
    Status.ok: "OK",
    Status.info: "Info",
    Status.action: "To do before you leave",
    Status.check: "To check",
    Status.likely: "Probably required",
    Status.required: "Visa required",
    Status.blocked: "Blocking",
}


def status_label(status: Status) -> str:
    return t(STATUS_LABEL, STATUS_LABEL_EN)[status]


def worst(statuses) -> Status:
    statuses = list(statuses)
    return max(statuses, key=lambda s: STATUS_RANK[s]) if statuses else Status.ok


class Profile(BaseModel):
    passport: str = Field(..., min_length=2, max_length=2, description="Code ISO2 du passeport, ex. SN")
    residence: str | None = Field(None, min_length=2, max_length=2, description="Pays de résidence (ISO2), ex. TR")
    documents: list[str] = Field(default_factory=list)

    @field_validator("passport", "residence")
    @classmethod
    def _upper(cls, v):
        return v.upper() if v else v

    @field_validator("documents")
    @classmethod
    def _known_docs(cls, v):
        unknown = [d for d in v if d not in DOCUMENT_TAGS]
        if unknown:
            raise ValueError(t(f"Documents inconnus : {unknown}", f"Unknown documents: {unknown}"))
        return v


class Segment(BaseModel):
    origin: str = Field(..., min_length=3, max_length=3)
    destination: str = Field(..., min_length=3, max_length=3)
    departure: datetime | None = Field(None, description="Heure locale de départ (sans fuseau)")
    arrival: datetime | None = Field(None, description="Heure locale d'arrivée (sans fuseau)")
    carrier: str | None = None
    flight_number: str | None = None
    date: str | None = Field(None, description="Date seule (AAAA-MM-JJ) quand l'heure est inconnue")

    @field_validator("origin", "destination")
    @classmethod
    def _iata(cls, v):
        return v.upper()


class Journey(BaseModel):
    segments: list[Segment] = Field(..., min_length=1)
    single_ticket: bool = Field(True, description="Faux si les vols sont sur des billets séparés (self-transfer)")


class Itinerary(BaseModel):
    journeys: list[Journey] = Field(..., min_length=1, max_length=6)
    price: float | None = None
    currency: str | None = None
    source: str | None = None
    note: str | None = None


class AnalyzeRequest(BaseModel):
    profile: Profile
    itinerary: Itinerary


class GoogleFlightsRequest(BaseModel):
    profile: Profile
    url: str = Field(..., max_length=4000)


class Check(BaseModel):
    status: Status
    status_label: str
    title: str
    detail: str
    where: str | None = None
    sources: list[str] = Field(default_factory=list)


class SegmentView(BaseModel):
    origin: str
    origin_label: str
    destination: str
    destination_label: str
    departure: datetime | None
    arrival: datetime | None
    date: str | None
    carrier: str | None
    carrier_name: str | None
    flight_number: str | None
    duration_minutes: int | None


class TransitView(BaseModel):
    airport: str
    airport_label: str
    country: str | None
    country_label: str
    layover_minutes: int | None
    change_airport: bool
    status: Status
    checks: list[Check]


class JourneyView(BaseModel):
    label: str
    segments: list[SegmentView]
    transits: list[TransitView]
    status: Status


class Analysis(BaseModel):
    status: Status
    status_label: str
    verdict: str
    journeys: list[JourneyView]
    destination: Check | None
    destination_country: str | None = None
    checks: list[Check]
    price: float | None = None
    currency: str | None = None
    source: str | None = None
    note: str | None = None
    rules_as_of: str
    disclaimer: str


class SearchRequest(BaseModel):
    profile: Profile
    origin: str = Field(..., min_length=3, max_length=3)
    destination: str = Field(..., min_length=3, max_length=3)
    departure_date: str
    return_date: str | None = None
    currency: str = "TRY"
    provider: str = "auto"


class BudgetRequest(BaseModel):
    destination: str | None = Field(None, min_length=2, max_length=2)
    nights: int = Field(7, ge=1, le=120)
    flight_price: float = Field(0, ge=0)
    flight_currency: str = "EUR"
    visa_fee: float | None = Field(None, ge=0)
    visa_currency: str = "EUR"
    daily_budget: float | None = Field(None, ge=0, description="Budget quotidien sur place (en EUR) si pas de préréglage")
    style: str = Field("petit_budget", pattern="^(petit_budget|confort)$")
    extras: float = Field(0, ge=0, description="Santé, assurance, activités… (EUR)")
    safety_margin_pct: float = Field(10, ge=0, le=100)
    target_currency: str = "TRY"
    months_to_save: int | None = Field(None, ge=1, le=60)


class WatchCreate(BaseModel):
    profile: Profile
    origin: str = Field(..., min_length=3, max_length=3)
    destination: str = Field(..., min_length=3, max_length=3)
    outbound_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    return_date: str | None = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    currency: str = Field("TRY", min_length=3, max_length=3)
    target_price: float | None = Field(None, gt=0)
    only_safe: bool = True

    @field_validator("origin", "destination", "currency")
    @classmethod
    def _upper(cls, v):
        return v.upper()


class WatchUpdate(BaseModel):
    target_price: float | None = Field(None, gt=0)
    active: bool | None = None
    only_safe: bool | None = None
