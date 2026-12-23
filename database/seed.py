import secrets
from datetime import timedelta
from .models import Customer, Plan, Ticket, User, db, utcnow


def make_ref():
    return "BP-" + secrets.token_hex(4).upper()


def seed_if_empty():
    if User.query.first() is not None:
        return

    # ── staff accounts ──────────────────────────────────────────────────
    users = [
        User(name="Super Admin", email="super@bpnetwork.com",  role="super_admin"),
        User(name="Admin User",  email="admin@bpnetwork.com",  role="admin"),
        User(name="Staff User",  email="staff@bpnetwork.com",  role="staff"),
    ]
    users[0].set_password("SuperAdmin123!")
    users[1].set_password("Admin123!")
    users[2].set_password("Staff123!")
    db.session.add_all(users)

    # ── actual BP Network plans (Bongabon-Palayan City Branch) ──────────
    plans = [
        Plan(name="Plan 999",   speed="200 Mbps", price=999.00,
             description="Blazing 200 Mbps broadband — perfect for streaming, "
                         "social media and working from home."),
        Plan(name="Plan 1399",  speed="250 Mbps", price=1399.00,
             description="250 Mbps for households that need more speed for "
                         "multiple devices and HD video calls."),
        Plan(name="Plan 1599",  speed="300 Mbps", price=1599.00,
             description="300 Mbps for heavy streamers and online gamers who "
                         "demand fast, lag-free connectivity."),
        Plan(name="Plan 1799",  speed="350 Mbps", price=1799.00,
             description="350 Mbps high-speed internet ideal for large families "
                         "and smart-home setups."),
        Plan(name="Plan 1999",  speed="400 Mbps", price=1999.00,
             description="400 Mbps fibre-class speeds for power users, 4K "
                         "streaming on multiple screens simultaneously."),
        Plan(name="Plan 2499",  speed="500 Mbps", price=2499.00,
             description="Our fastest 500 Mbps plan — business-grade performance "
                         "for offices, gaming cafés and content creators."),
    ]
    db.session.add_all(plans)
    db.session.flush()

    # ── sample customers ────────────────────────────────────────────────
    customers = [
        Customer(name="Juan dela Cruz",    email="juan.delacruz@example.com",
                 phone="+63 912 345 6789", address="123 Maharlika Highway, Bongabon, Nueva Ecija",
                 plan_id=plans[0].id),
        Customer(name="Maria Santos",      email="maria.santos@example.com",
                 phone="+63 917 654 3210", address="45 Rizal Street, Palayan City, Nueva Ecija",
                 plan_id=plans[2].id),
        Customer(name="Pedro Reyes",       email="pedro.reyes@example.com",
                 phone="+63 920 111 2233", address="8 Quezon Avenue, Cabanatuan City, Nueva Ecija",
                 plan_id=plans[4].id),
    ]
    db.session.add_all(customers)
    db.session.flush()

    # ── sample tickets ──────────────────────────────────────────────────
    base = utcnow()
    tickets = [
        Ticket(ref=make_ref(), customer_id=customers[0].id,
               name=customers[0].name, email=customers[0].email,
               phone=customers[0].phone, address=customers[0].address,
               category="inquiry", subject="Coverage in my barangay",
               message="Do you have coverage in Brgy. Pesa, Bongabon? I would like to subscribe to Plan 999.",
               status="open", created_at=base - timedelta(days=1)),
        Ticket(ref=make_ref(), customer_id=customers[1].id,
               name=customers[1].name, email=customers[1].email,
               phone=customers[1].phone, address=customers[1].address,
               category="repair", subject="Connection keeps dropping at night",
               message="My internet drops every night between 8 PM and 10 PM. Please send a technician.",
               status="in progress", created_at=base - timedelta(days=3)),
        Ticket(ref=make_ref(), customer_id=customers[2].id,
               name=customers[2].name, email=customers[2].email,
               phone=customers[2].phone, address=customers[2].address,
               category="complaint", subject="Speed much lower than plan",
               message="I am subscribed to Plan 1999 (400 Mbps) but I am only getting around 50 Mbps. "
                       "This has been happening for a week now.",
               status="resolved", created_at=base - timedelta(days=6)),
        Ticket(ref=make_ref(), name="Ana Gonzales", email="ana.gonzales@example.com",
               phone="+63 915 999 8888", address="22 Luna Street, Palayan City",
               category="question", subject="How to upgrade my plan?",
               message="I am currently on Plan 1399 and want to upgrade to Plan 1999. What is the process?",
               status="open", created_at=base - timedelta(hours=5)),
    ]
    db.session.add_all(tickets)
    db.session.commit()
