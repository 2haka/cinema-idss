"""About page metadata router."""

from fastapi import APIRouter

from cinema_idss import __version__

router = APIRouter(tags=["about"])

_ABOUT = {
    "title_en": "An Intelligent Decision Support System for Dynamic Cinema Ticket Pricing and Revenue Optimization",
    "title_ar": "نظام ذكي لدعم القرار في التسعير الديناميكي لتذاكر السينما وتعظيم الإيرادات",
    "version": __version__,
    "team": "ICS 487 · Team 5 · KFUPM · Term 261",
    "members": ["Abdullah Albalwi", "Omar Slik", "Khaled Aljohani", "Omar Altuwayjiri"],
    "data_sources": [
        {
            "name": "Saudi Film Commission annual box office report 2025",
            "url": "https://www.argaam.com",
            "note": "Revenue SAR 920.8M, 18.8M tickets, SAR 49 average price, 603 screens."
        },
        {
            "name": "Saudi Film Commission weekly releases 2026",
            "url": "https://www.arabnews.com",
            "note": "7 sampled weeks used to calibrate weekly demand swing."
        },
        {
            "name": "TMDB (The Movie Database)",
            "url": "https://www.themoviedb.org",
            "note": "Film metadata and posters. This product uses the TMDB API but is not endorsed or certified by TMDB."
        },
    ],
    "architecture": {
        "components": [
            {"name": "Data management", "description": "Real calibration data, booking simulator, generated datasets, SQLite decision log."},
            {"name": "Model management", "description": "LightGBM demand forecaster, Poisson GLM elasticity estimator, price optimizer."},
            {"name": "Knowledge base", "description": "Business and fairness rules in YAML, validated with Pydantic, editable from the UI."},
            {"name": "User interface", "description": "React + FastAPI web app for the revenue manager."},
        ],
    },
    "assumptions": [
        "Hall configuration (6 Standard, 2 Premium, 1 IMAX, 1 VIP) is fictional.",
        "Price elasticities are assumed: weekday_day 1.8, weekday_night 1.3, weekend_night 0.9, opening_week 0.7.",
        "Showtime bookings, demand model parameters, and film appeal scores are simulated.",
        "Q4 2025 monthly revenue split assumed even (official monthly breakdown not published).",
        "Hijri calendar dates are approximate; moon sighting may differ by 1-2 days.",
        "All bookings, prices and elasticities shown in the app are simulated.",
    ],
    "tmdb_attribution": "This product uses the TMDB API but is not endorsed or certified by TMDB.",
    "simulated_disclaimer": "Bookings, prices and elasticities are simulated. Film metadata from TMDB.",
}


@router.get("/about")
async def get_about():
    return _ABOUT
