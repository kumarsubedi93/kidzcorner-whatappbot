import secrets
from datetime import date, timedelta

import click
from cryptography.fernet import Fernet

from .extensions import db
from .models import FAQ, Holiday, Parent, School, Staff

DEMO_FAQS = [
    ("What are the school timings?", "School runs from 8:00 AM to 2:30 PM, Monday to Friday. Gates open at 7:30 AM.",
     "timing, timings, time, start, hours, open, close, schedule", "timings"),
    ("When are the upcoming holidays?", "The school is closed for Dashain from 10 to 20 October and for Tihar from 30 October to 4 November. The full holiday calendar is in the parent handbook.",
     "holiday, holidays, vacation, leave, closed, dashain, tihar, break", "holidays"),
    ("How do I apply for admission?", "Admissions for the new session are open from 1 to 31 March. Collect the form from the school office or fill it online at the school website, then book an entrance interview.",
     "admission, admissions, apply, enroll, enrolment, join, new student", "admissions"),
    ("When are school fees due?", "Fees are due by the 10th of every month. A late fee of Rs. 200 applies after the 15th.",
     "fee, fees, payment, due, pay, tuition, late fee", "fees"),
    ("What is the school uniform?", "Summer: white shirt, navy blue trousers or skirt and black shoes. Winter: add the navy blue school sweater. Uniforms are sold at the school store.",
     "uniform, dress, clothes, shoes, sweater", "uniform"),
    ("Does the school provide transport?", "Yes. School buses cover most areas of the city. The monthly transport fee depends on the route. Contact the transport desk to register.",
     "bus, transport, van, pickup, drop, route", "transport"),
    ("What documents are needed for admission?", "Birth certificate, two passport-size photos, the previous school's report card and transfer certificate, and a parent's ID copy.",
     "documents, papers, certificate, birth certificate, required, admission documents", "admissions"),
    ("When is the next parent-teacher meeting?", "Parent-teacher meetings are held on the last Saturday of every term from 9:00 AM to 12:00 PM.",
     "ptm, parent teacher meeting, meeting, parents meeting", "events"),
    ("What events are coming up?", "The annual sports day is on 15 December and the science exhibition is on 20 January. Parents are welcome at both.",
     "event, events, sports day, exhibition, function, program, annual day", "events"),
]


def register_cli(app):
    @app.cli.command("init-db")
    def init_db():
        """Create all tables (safe to run more than once)."""
        db.create_all()
        click.echo("Database tables are ready.")

    @app.cli.command("upgrade-db")
    def upgrade_db():
        """Create new tables and add new columns to existing ones (safe to run more than once)."""
        from sqlalchemy import inspect, text

        db.create_all()
        added = []
        insp = inspect(db.engine)
        for table in db.metadata.sorted_tables:
            if not insp.has_table(table.name):
                continue
            have = {c["name"] for c in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name in have:
                    continue
                ddl = col.type.compile(dialect=db.engine.dialect)
                default = ""
                if col.default is not None and getattr(col.default, "is_scalar", False):
                    v = col.default.arg
                    default = f" DEFAULT {'TRUE' if v is True else 'FALSE' if v is False else repr(v)}"
                with db.engine.begin() as conn:
                    conn.execute(text(f'ALTER TABLE {table.name} ADD COLUMN {col.name} {ddl}{default}'))
                added.append(f"{table.name}.{col.name}")
        click.echo("Added columns: " + (", ".join(added) if added else "none"))

    @app.cli.command("gen-keys")
    def gen_keys():
        """Print fresh secrets for .env."""
        click.echo(f"SECRET_KEY={secrets.token_urlsafe(32)}")
        click.echo(f"ENCRYPTION_KEY={Fernet.generate_key().decode()}")
        click.echo(f"ADMIN_API_TOKEN={secrets.token_urlsafe(32)}")
        click.echo(f"ADMIN_KEY_ID=kcweb_{secrets.token_hex(8)}")
        click.echo(f"ADMIN_SECRET_KEY={secrets.token_urlsafe(48)}")
        click.echo(f"KC_TO_ASSISTANT_SECRET={secrets.token_urlsafe(32)}")
        click.echo(f"ASSISTANT_TO_KC_SECRET={secrets.token_urlsafe(32)}")
        click.echo(f"META_VERIFY_TOKEN={secrets.token_urlsafe(16)}")

    @app.cli.command("seed-demo")
    def seed_demo():
        """Create two demo schools with FAQs and staff."""
        db.create_all()
        seed(app)
        click.echo("Demo schools created: Sunrise Primary School, Green Valley Academy")


def seed(app) -> None:
    if School.query.filter_by(name="Sunrise Primary School").first():
        return
    sunrise = School(
        name="Sunrise Primary School",
        whatsapp_display_number="+977 980-0000001",
        phone_number_id="SIM-SUNRISE-001",
        timezone="Asia/Kathmandu",
        greeting="Namaste! 🙏 Welcome to Sunrise Primary School's WhatsApp helpdesk. Ask me about timings, fees, holidays, admissions, uniform, transport or events.",
        tone="friendly",
        languages=["en", "ne", "hi"],
        default_language="en",
    )
    green = School(
        name="Green Valley Academy",
        whatsapp_display_number="+977 980-0000002",
        phone_number_id="SIM-GREENVALLEY-002",
        timezone="Asia/Kathmandu",
        greeting="Good day. This is the official WhatsApp service of Green Valley Academy. How may we assist you?",
        tone="formal",
        languages=["en"],
        default_language="en",
    )
    db.session.add_all([sunrise, green])
    db.session.flush()
    for q, a, k, t in DEMO_FAQS:
        db.session.add(FAQ(school_id=sunrise.id, question=q, answer=a, keywords=k, topic=t))
    db.session.add_all([
        FAQ(school_id=green.id, question="What are the school timings?",
            answer="Classes are held from 9:00 AM to 3:30 PM, Sunday to Friday.",
            keywords="timing, timings, time, hours, schedule", topic="timings"),
        FAQ(school_id=green.id, question="When are fees due?",
            answer="Quarterly fees are due in the first week of each quarter.",
            keywords="fee, fees, payment, due", topic="fees"),
    ])
    db.session.add_all([
        Staff(school_id=sunrise.id, name="Sita Sharma", role="principal", email="principal@sunrise.example",
              phone="9779800000101", can_reply=True, notify_urgent=True),
        Staff(school_id=sunrise.id, name="Ram Thapa", role="staff", email="office@sunrise.example",
              phone="9779800000102", can_reply=True, notify_urgent=True),
        Staff(school_id=sunrise.id, name="Hari Karki", role="staff", email="accounts@sunrise.example",
              can_reply=False, notify_urgent=False),
        Staff(school_id=green.id, name="Dr. Anita Rai", role="principal", email="principal@greenvalley.example",
              can_reply=True, notify_urgent=True),
    ])
    db.session.add(Holiday(school_id=sunrise.id, date=date.today() + timedelta(days=20), name="Founders' Day"))
    db.session.add_all([
        Parent(school_id=sunrise.id, name="Asha Gurung", phone="9779811111111", child_name="Aarav Gurung", child_class="Grade 2"),
        Parent(school_id=green.id, name="Bikash Shrestha", phone="9779822222222", child_name="Sita Shrestha", child_class="Grade 5"),
    ])
    db.session.commit()
