"""
Run once to replace the placeholder plans with the real BP Network plans.
Called automatically by create_app() if the placeholder names still exist.
"""
from .models import Plan, db

REAL_PLANS = [
    {"name": "Plan 999",  "speed": "200 Mbps", "price": 999.00,
     "description": "Blazing 200 Mbps broadband — perfect for streaming, social media and working from home."},
    {"name": "Plan 1399", "speed": "250 Mbps", "price": 1399.00,
     "description": "250 Mbps for households that need more speed for multiple devices and HD video calls."},
    {"name": "Plan 1599", "speed": "300 Mbps", "price": 1599.00,
     "description": "300 Mbps for heavy streamers and online gamers who demand fast, lag-free connectivity."},
    {"name": "Plan 1799", "speed": "350 Mbps", "price": 1799.00,
     "description": "350 Mbps high-speed internet ideal for large families and smart-home setups."},
    {"name": "Plan 1999", "speed": "400 Mbps", "price": 1999.00,
     "description": "400 Mbps fibre-class speeds for power users, 4K streaming on multiple screens simultaneously."},
    {"name": "Plan 2499", "speed": "500 Mbps", "price": 2499.00,
     "description": "Our fastest 500 Mbps plan — business-grade performance for offices, gaming cafés and content creators."},
]

PLACEHOLDER_NAMES = {"Basic", "Standard", "Premium", "Business"}


def migrate_plans_if_needed():
    """Replace placeholder seed plans with real BP Network plans."""
    existing_names = {p.name for p in Plan.query.all()}

    # already migrated or first run via updated seed — nothing to do
    if existing_names.isdisjoint(PLACEHOLDER_NAMES):
        return

    # delete old placeholder plans (only if no customers are on them yet is ideal,
    # but we null-out plan_id to avoid FK errors)
    from .models import Customer
    old_plans = Plan.query.filter(Plan.name.in_(PLACEHOLDER_NAMES)).all()
    for op in old_plans:
        # detach any customers that referenced the old plan
        Customer.query.filter_by(plan_id=op.id).update({"plan_id": None})
        db.session.delete(op)
    db.session.flush()

    # insert real plans (skip any already present by name)
    for pd in REAL_PLANS:
        if not Plan.query.filter_by(name=pd["name"]).first():
            db.session.add(Plan(**pd))

    db.session.commit()
