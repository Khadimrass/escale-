"""Coût total d'un voyage et plan d'épargne."""

from __future__ import annotations

import math

from . import datastore as ds
from .models import BudgetRequest
from .rates import convert


def compute_budget(req: BudgetRequest, rates: dict) -> dict:
    preset = ds.budget_presets()["destinations"].get((req.destination or "").upper())
    notes: list[str] = []
    sources: list[str] = list(preset.get("sources", [])) if preset else []

    daily = req.daily_budget
    if daily is None and preset:
        daily = preset["daily"][req.style]
        notes.append(
            f"Budget quotidien « {req.style.replace('_', ' ')} » pour {ds.country_name(req.destination)} : {daily} € par jour (estimation sourcée)."
        )
    if daily is None:
        raise ValueError("Pas d'estimation pour cette destination : indique un budget quotidien (en EUR).")

    visa = req.visa_fee
    visa_cur = req.visa_currency
    if visa is None:
        if preset and preset.get("visa"):
            visa, visa_cur = preset["visa"][0]["amount"], "EUR"
            notes.append(f"Visa : {preset['visa'][0]['label']} ({visa} €).")
        else:
            visa = 0.0

    lines_eur = [
        ("Vol aller-retour", convert(req.flight_price, req.flight_currency, "EUR", rates)),
        ("Visa", convert(visa, visa_cur, "EUR", rates)),
        (f"Sur place ({req.nights} jours × {daily:g} €)", daily * req.nights),
        ("Santé, assurance, activités", req.extras),
    ]
    subtotal = sum(v for _, v in lines_eur)
    margin = subtotal * req.safety_margin_pct / 100
    lines_eur.append((f"Marge imprévus ({req.safety_margin_pct:g} %)", margin))
    total_eur = subtotal + margin

    target = req.target_currency.upper()
    lines = [{"label": label, "eur": round(v, 2), "target": round(convert(v, "EUR", target, rates), 2)} for label, v in lines_eur]
    result = {
        "currency": target,
        "lines": lines,
        "total_eur": round(total_eur, 2),
        "total_target": round(convert(total_eur, "EUR", target, rates), 2),
        "rates_date": rates["date"],
        "rates_live": rates["live"],
        "notes": notes,
        "sources": sources,
    }
    if preset and preset.get("health_note"):
        notes.append(preset["health_note"])
    if req.months_to_save:
        result["monthly_saving_target"] = math.ceil(result["total_target"] / req.months_to_save)
        result["months_to_save"] = req.months_to_save
    if not rates["live"]:
        notes.append("Taux de change hors ligne (valeurs approximatives).")
    return result
